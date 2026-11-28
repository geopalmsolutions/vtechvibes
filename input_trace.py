"""Validate and collect the temporary, one-use Vibes touch trace. No device writes."""
import json
import struct
from decode_freedraw import digest

TRACE_PATH='DOWNLOAD/VIBESTRC.BIN'
TRACE_APIS={'trace_open':0xc18,'trace_close':0xc1c,'trace_read':0xc20,
            'trace_write':0xc24,'trace_seek':0xc2c}


def ready_bytes(manifest):
    spec=manifest['input_trace']
    token=bytes.fromhex(spec['token_hex'])
    if (spec['path']!=TRACE_PATH or spec['bytes']!=8192 or spec['capacity']!=505
            or len(token)!=64 or token[:32]!=b'VIBES INPUT TRACE PENDING V1'.ljust(32,b'\0')
            or any(c not in b'0123456789abcdef' for c in token[32:])):
        raise ValueError('Unexpected input trace specification')
    return token+bytes(8128)


def decode_flags(value):
    return dict(active=(value&255)-1,tile_state=(value>>8)&255,
                tracking=bool(value&(1<<16)),handled=bool(value&(1<<17)))


def parse(data,manifest):
    ready=ready_bytes(manifest)
    if data==ready: return dict(status='pending',events=[])
    if len(data)!=8192 or data[:64]!=ready[:64]: raise ValueError('Trace size/token mismatch')
    magic,count,dropped,frames,exit_event,score,flags,expected=struct.unpack_from('<8I',data,64)
    if magic!=0x31525456 or not 1<=count<=505: raise ValueError('Trace format/count mismatch')
    if struct.unpack_from('<4I',data,8176)!=(0,0,0,0xa55aa55a): raise ValueError('Trace write incomplete')
    checksum=2166136261
    for value in data[64:92]+data[96:]: checksum=((checksum^value)*16777619)&0xffffffff
    if checksum!=expected: raise ValueError('Trace incomplete or checksum mismatch')
    if any(data[96+count*16:8176]): raise ValueError('Nonzero unused trace records')
    events=[]
    for index in range(count):
        frame,raw,event,state=struct.unpack_from('<4I',data,96+index*16)
        item=dict(frame=frame,raw=f'{raw:08x}',translated=f'{event:08x}',
                  kind=f'{event>>24:02x}',**decode_flags(state))
        if event>>24 in (0x30,0x31,0x33): item.update(x=event&4095,y=(event>>12)&4095)
        events.append(item)
    return dict(status='captured',count=count,dropped=dropped,frames=frames,
                exit_event=f'{exit_event:08x}',score=score,final_state=decode_flags(flags),events=events)


def collect(folder,drive,manifest):
    path=drive/TRACE_PATH
    if not path.exists(): return dict(status='absent')
    data=path.read_bytes()
    # Preserve every observation locally, including an invalid/partial write.
    name='input-capture-'+digest(data)
    destination=folder/(name+'.bin')
    if destination.exists():
        if destination.read_bytes()!=data: raise ValueError('Local capture differs')
    else:
        with destination.open('xb') as stream: stream.write(data)
    try: report=parse(data,manifest)
    except ValueError as error: report=dict(status='invalid',error=str(error))
    report.update(sha256=digest(data),binary=str(destination))
    (folder/(name+'.json')).write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return {key:value for key,value in report.items() if key!='events'}
