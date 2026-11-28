"""Exercise the actual ARM input recorder with bounded simulated file APIs."""
import argparse
import json
from pathlib import Path
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,
                               UC_ARM_REG_R12,UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_SP)
from verify_vibes import LauncherWatch, HOME, touch
from input_trace import ready_bytes, parse
from decode_freedraw import ROOT

EXPECTED_CASES=16
A=b'A:\\DOWNLOAD\\VIBESTRC.BIN'
F=b'F:\\DOWNLOAD\\VIBESTRC.BIN'


class TraceWatch(LauncherWatch):
    def __init__(self,folder,files=None,mode=None,**kwargs):
        super().__init__(folder,**kwargs)
        self.files={path:bytearray(data) for path,data in (files or {}).items()}
        self.mode=mode; self.handles={}; self.writes=[]; self.opens=[]

    def api(self,uc,address,size,name):
        if not name.startswith('trace_'): return super().api(uc,address,size,name)
        a,b,c=[uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        assert uc.reg_read(UC_ARM_REG_SP)%8==0
        self.calls.append(name); result=0
        if name=='trace_open':
            path=bytes(uc.mem_read(a,64)).split(b'\0',1)[0]
            assert path in (A,F) and b==2
            self.opens.append(path)
            if path not in self.files: result=0xffffffff
            else:
                result=7; assert result not in self.handles
                self.handles[result]=[path,0]
        else:
            assert a in self.handles
            path,pos=self.handles[a]; data=self.files[path]
            if name=='trace_read':
                assert c in (1,512)
                amount=min(c,max(0,len(data)-pos))
                if self.mode=='read-fail': result=0xffffffff
                else:
                    if self.mode=='short-read': amount=max(0,amount-1)
                    if amount: uc.mem_write(b,bytes(data[pos:pos+amount]))
                    self.handles[a][1]+=amount; result=amount
            elif name=='trace_seek':
                assert b==c==0
                if self.mode=='seek-fail': result=0xffffffff
                else: self.handles[a][1]=0
            elif name=='trace_write':
                assert pos==0 and c==8192 and len(data)==8192
                assert bytes(data)==ready_bytes(self.report), 'Must validate entire prepared file before write'
                self.writes.append(path)
                amount=0 if self.mode=='write-fail' else 4096 if self.mode=='short-write' else c
                data[:amount]=uc.mem_read(b,amount) if amount else b''
                self.handles[a][1]=amount; result=amount if amount else 0xffffffff
            elif name=='trace_close':
                del self.handles[a]
            else: raise AssertionError(name)
        for register in (UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R12):
            uc.reg_write(register,0xbadca11)
        uc.reg_write(UC_ARM_REG_R0,result)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))


def verify(folder):
    manifest=json.loads((folder/'build.json').read_text())
    ready=ready_bytes(manifest); passed=[]
    # Preserve the actual untranslated value as well as the dispatch value.
    unknown=0x22001001
    class TranslatedWatch(TraceWatch):
        def api(self,uc,address,size,name):
            if name=='event_translate' and uc.reg_read(UC_ARM_REG_R0)==unknown:
                uc.reg_write(UC_ARM_REG_R0,touch(20,70,False))
            return super().api(uc,address,size,name)
    events={1:[touch(90,105)],2:[touch(64,60)],3:[touch(100,70)],
            4:[unknown],5:[0x30000000],6:[HOME],7:[HOME]}
    watch=TranslatedWatch(folder,files={A:ready},events=events)
    assert watch.call('app_entry',0)==0xf0a10000
    captured=bytes(watch.files[A]); report=parse(captured,manifest)
    assert report['status']=='captured' and report['count']==4 and report['dropped']==0
    assert [e['frame'] for e in report['events']]==[3,4,5,6]
    assert [e['tracking'] for e in report['events']]==[False,True,True,False]
    assert [e['handled'] for e in report['events']]==[False,False,True,False]
    assert report['events'][1]['raw']==f'{unknown:08x}'
    assert report['events'][1]['translated']==f'{touch(20,70,False):08x}'
    assert watch.writes==[A] and not watch.handles
    passed.append('full app loop records raw/translated events, frames and pre-dispatch state; Home saves once')

    def attempt(files,mode=None,repeats=1):
        watch=TraceWatch(folder,files=files,mode=mode)
        watch.call('vibes_reset'); watch.call('vibes_touch',90,105,1); watch.call('vibes_touch',64,60,1)
        watch.call('input_trace_init')
        for _ in range(repeats): watch.call('input_trace_event',0x31000001,0x31000001)
        watch.call('input_trace_tick'); watch.call('input_trace_save',HOME)
        watch.call('input_trace_save',HOME)
        assert not watch.handles
        return watch

    wrong=bytes([ready[0]^1])+ready[1:]
    dirty=ready[:-1]+b'X'
    for label,files,mode in (
        ('missing',{},None),('wrong-token',{A:wrong},None),('nonzero-tail',{A:dirty},None),
        ('short-file',{A:ready[:-1]},None),('long-file',{A:ready+b'X'},None),
        ('already-captured',{A:captured},None),('read-fail',{A:ready},'read-fail'),
        ('short-read',{A:ready},'short-read'),('seek-fail',{A:ready},'seek-fail')):
        watch=attempt(files,mode)
        assert not watch.writes and {k:bytes(v) for k,v in watch.files.items()}==files
        passed.append(label+' is preserved without writes or handle leaks')
    watch=attempt({A:wrong,F:ready})
    assert watch.writes==[F] and bytes(watch.files[A])==wrong and parse(bytes(watch.files[F]),manifest)['count']==1
    passed.append('fallback F path works only after its exact prepared file is validated')
    for mode in ('write-fail','short-write'):
        watch=attempt({A:ready,F:ready},mode)
        assert watch.writes==[A] and bytes(watch.files[F])==ready
        if mode=='short-write':
            try: parse(bytes(watch.files[A]),manifest)
            except ValueError: pass
            else: raise AssertionError('Partial write accepted')
        passed.append(mode+' closes handle and never retries or writes another file')
    watch=attempt({A:ready},repeats=530)
    report=parse(bytes(watch.files[A]),manifest)
    assert report['count']==505 and report['dropped']==25 and len(watch.files[A])==8192
    passed.append('overflow keeps first 505 records and counts drops within fixed memory/file bounds')
    watch=TraceWatch(folder,files={A:ready},events={1:[HOME]})
    assert watch.call('app_entry',0)==0xf0a10000 and not watch.opens
    passed.append('no 2048 input means no filesystem access')
    altered=bytearray(captured); altered[100]^=1
    for invalid in (bytes(altered),captured[:8000]):
        try: parse(invalid,manifest)
        except ValueError: pass
        else: raise AssertionError('Corrupt trace accepted')
    assert parse(ready,manifest)['status']=='pending'
    passed.append('parser distinguishes pending, captured, corrupt and truncated data')
    assert len(passed)==EXPECTED_CASES
    result=dict(package_sha256=manifest['package_sha256'],passed=passed,
                scope='Actual ARM recorder with simulated file/touch APIs; physical trace not yet captured')
    (folder/'input-trace-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('build',type=Path)
    folder=parser.parse_args().build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use research build')
    print(json.dumps(verify(folder),indent=2))
