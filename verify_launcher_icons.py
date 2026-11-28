"""Exercise the reference firmware's icon reader against the generated package.

The ARM reader is real; bank resolution, seek, and read are simulated. This checks
resource selection and byte counts, not the physical menu or final GPU drawing.
"""
import argparse,json,struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_LR, UC_ARM_REG_SP
from decode_freedraw import ROOT,PACKAGE_NAME,DEFAULT_PACKAGE,decode,digest,transform
from build_launcher_icons import validate,BANK_START,SLOTS

FIRMWARE_SHA256='d0fe892b6b63a896c799c6f1ce1b97cad7d0e1348d7545255c8de5c081ad1f9a'


def verify_reader(folder):
    package=(folder/PACKAGE_NAME).read_bytes()
    firmware=(ROOT/'research/firmware-reference/APP_DATA.BIN').read_bytes()
    if digest(firmware)!=FIRMWARE_SHA256: raise ValueError('Reference firmware mismatch')
    _,mask,_=decode(DEFAULT_PACKAGE.read_bytes())
    plain=transform(package[0xa00:],mask,0xa00)
    logical=bytes(0x400)+plain
    bank_offset=0x400+BANK_START
    cases=[]
    for index,descriptor in enumerate(SLOTS):
        uc=Uc(UC_ARCH_ARM,UC_MODE_ARM)
        uc.mem_map(0,0x1000000)
        uc.mem_write(0,firmware[0x80000:0x340000])
        uc.reg_write(UC_ARM_REG_SP,0xf00000)
        uc.reg_write(UC_ARM_REG_LR,0xeff000)
        for reg,value in ((UC_ARM_REG_R0,index),(UC_ARM_REG_R1,0x800000),
                          (UC_ARM_REG_R2,0x900000),(UC_ARM_REG_R3,0x800020)):
            uc.reg_write(reg,value)
        cursor=0
        events=[]
        def hook(u,address,size,_):
            nonlocal cursor
            a=u.reg_read(UC_ARM_REG_R0); b=u.reg_read(UC_ARM_REG_R1); c=u.reg_read(UC_ARM_REG_R2)
            if address==0x19ce80-0x80000:
                if a!=0x801a: raise AssertionError('Wrong resource bank')
                u.mem_write(b,struct.pack('<I',bank_offset))
                u.mem_write(c,struct.pack('<I',0x11200))
                u.reg_write(UC_ARM_REG_R0,7)
                events.append(dict(operation='resolve',bank=hex(a)))
            elif address==0x19b3a4-0x80000:
                if a!=7 or c!=0 or not bank_offset<=b<bank_offset+0x11200:
                    raise AssertionError('Unexpected seek')
                cursor=b
                u.reg_write(UC_ARM_REG_R0,b)
                events.append(dict(operation='seek',bank_relative_offset=hex(b-bank_offset)))
            elif address==0x19b5b0-0x80000:
                if a!=7 or c not in (12,descriptor[3]) or cursor+c>bank_offset+0x11200:
                    raise AssertionError('Unexpected read')
                if not (0x800000<=b<0x800010 or 0x900000<=b and b+c<=0x910000):
                    raise AssertionError('Unexpected output buffer')
                u.mem_write(b,logical[cursor:cursor+c])
                cursor+=c
                u.reg_write(UC_ARM_REG_R0,c)
                events.append(dict(operation='read',bytes=c))
            else: return
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        uc.hook_add(UC_HOOK_CODE,hook)
        uc.emu_start(0x197a00-0x80000,0xeff000,count=10000)
        assert uc.reg_read(UC_ARM_REG_PC)==0xeff000 and uc.reg_read(UC_ARM_REG_R0)==1
        assert struct.unpack('<HHII',uc.mem_read(0x800000,12))==descriptor
        length=struct.unpack('<I',uc.mem_read(0x800020,4))[0]
        assert length==descriptor[3]
        expected=logical[bank_offset+descriptor[2]:bank_offset+descriptor[2]+length]
        assert bytes(uc.mem_read(0x900000,length))==expected
        cases.append(dict(index=index,width=descriptor[0],height=descriptor[1],
                          bytes=length,passed=True,events=events))
    report=dict(package_sha256=digest(package),firmware_sha256=FIRMWARE_SHA256,
                reader_file_offset='0x197A00',cases=cases,
                limits='Actual ARM icon reader with simulated I/O; physical launcher and GPU appearance not verified')
    (folder/'firmware-reader-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path)
    folder=parser.parse_args().build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use research build')
    validate((folder/'parent.kpa').read_bytes(),(folder/PACKAGE_NAME).read_bytes())
    report=verify_reader(folder)
    print(json.dumps(report,indent=2))


if __name__=='__main__': main()
