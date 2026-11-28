"""Run the reference ARM swipe classifier with bounded, synthetic touchscreen state.

The event codes come from real firmware code, not a guessed input fixture. This
does not emulate the physical touch sensor or establish the watch firmware version.
"""
import json
import struct
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_PC
from decode_freedraw import ROOT,digest
from build_probe import FIRMWARE_SHA256


def verify(folder=None):
    firmware=(ROOT/'research/firmware-reference/APP_DATA.BIN').read_bytes()
    if digest(firmware)!=FIRMWARE_SHA256: raise ValueError('Reference firmware mismatch')
    globals_=[struct.unpack_from('<I',firmware,offset)[0] for offset in range(0x2381ec,0x238210,4)]
    mask,continuing,origin,gesture,now,started,configuration,counter,count=globals_
    cases=[]
    for name,direction,axis,first,last,kind in (
        ('left',0,4,(100,64),(20,64),0x35),('right',1,4,(20,64),(100,64),0x34),
        ('up',2,5,(64,100),(64,20),0x37),('down',3,5,(64,20),(64,100),0x36)):
        uc=Uc(UC_ARCH_ARM,UC_MODE_ARM); uc.mem_map(0,0xa00000)
        uc.mem_write(0,firmware[0x80000:0x340000])
        def word(address,value): uc.mem_write(address,struct.pack('<I',value))
        word(mask,0x30); word(now,1000); word(started,0)
        word(configuration,0x900000); word(count,2); word(counter,0); word(gesture,0)
        uc.mem_write(continuing,b'\0'); uc.mem_write(origin,struct.pack('<hh',*first))
        for index,selector in enumerate((4,5)):
            entry=bytearray(24); entry[0]=selector
            struct.pack_into('<4h',entry,2,0,0,128,128)
            struct.pack_into('<I',entry,16,18)
            uc.mem_write(0x900000+24*index,bytes(entry))
        uc.reg_write(UC_ARM_REG_SP,0x980000); uc.reg_write(UC_ARM_REG_LR,0x990000)
        uc.reg_write(UC_ARM_REG_R0,axis); uc.reg_write(UC_ARM_REG_R1,last[0]|last[1]<<16)
        uc.emu_start(0x237d44-0x80000,0x990000,count=10000)
        event=uc.reg_read(UC_ARM_REG_R0)
        assert uc.reg_read(UC_ARM_REG_PC)==0x990000
        assert event==kind<<24|0x1000|80, (name,hex(event))
        cases.append(dict(name=name,direction=direction,start=first,end=last,event=event,event_hex=hex(event)))
    report=dict(firmware_sha256=FIRMWARE_SHA256,classifier_file_offset='0x237D44',cases=cases,
                scope='Actual reference ARM classifier with synthetic state; physical touch acceptance pending')
    if folder is not None:
        (folder/'firmware-touch-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__': print(json.dumps(verify(),indent=2))
