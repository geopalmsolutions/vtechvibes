"""Exercise the actual reference touch configuration and held-movement producer.

Sensor reads, queue flushing and timer services are simulated. This proves the
descriptor ABI and firmware path, not the owner's sensor or firmware version.
"""
import json,struct
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_ARM,UC_HOOK_CODE,UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_LR,UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_PC
from decode_freedraw import ROOT,digest
from build_probe import FIRMWARE_SHA256

DESCRIPTOR=struct.pack('<BB7hII',0,0,0,0,128,128,0,0,0,0,0)
def verify(folder=None):
    fw=(ROOT/'research/firmware-reference/APP_DATA.BIN').read_bytes()
    assert digest(fw)==FIRMWARE_SHA256
    uc=Uc(UC_ARCH_ARM,UC_MODE_ARM);uc.mem_map(0,0xa00000)
    uc.mem_write(0,fw[0x80000:0x340000]);uc.mem_write(0x900000,DESCRIPTOR)
    sample=[0];services=[]
    def service(machine,address,size,user):
        services.append(address)
        result=sample[0] if address==0x1b6504 else 1 if address==0x1b574c else 0
        machine.reg_write(UC_ARM_REG_R0,result);machine.reg_write(UC_ARM_REG_PC,machine.reg_read(UC_ARM_REG_LR))
    for address in (0x1b574c,0x1b5ef0,0xedc30,0x1b6504,0x1b5688):
        uc.hook_add(UC_HOOK_CODE,service,begin=address,end=address)
    def guard(machine,access,address,size,value,user):
        assert (0x48eb00<=address<address+size<=0x48ec40 or
                0x970000<=address<address+size<=0x980000 or
                0x900100<=address<address+size<=0x900104),hex(address)
    uc.hook_add(UC_HOOK_MEM_WRITE,guard)
    def call(address,*args):
        uc.reg_write(UC_ARM_REG_SP,0x980000);uc.reg_write(UC_ARM_REG_LR,0x990000)
        for reg,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1),args):uc.reg_write(reg,value)
        uc.emu_start(address,0x990000,count=100000)
        assert uc.reg_read(UC_ARM_REG_PC)==0x990000
        return uc.reg_read(UC_ARM_REG_R0)
    def word(address):return struct.unpack('<I',uc.mem_read(address,4))[0]
    def sensor(x,y):
        sample[0]=0x20000000|y<<12|x
        return call(0x1b89f8,0x20000000)
    # Existing empty region table: down/up work but movements are filtered out.
    assert sensor(28,70)==0x3104601c
    assert sensor(44,70)==0
    assert call(0x1b89f8,0x10000000)==0x3004602c
    # Use the exported API table, not hard-coded app calls into the classifier.
    getter,setter=[struct.unpack_from('<I',fw,0x806b0+slot)[0] for slot in (0x2ca0,0x2c90)]
    assert getter==0x1b6bcc and setter==0x1b6c7c
    assert call(getter,0x900100)==0 and word(0x900100)==0
    call(setter,0x900000,1)
    assert word(0x48ebbc)==0x900000 and word(0x48ebd0)==1 and word(0x48ebd4)==1
    assert call(getter,0x900100)==0x900000 and word(0x900100)==1
    samples=[]
    for index,(x,y) in enumerate(((28,70),(44,70),(12,70),(36,70),(36,71),(36,71))):
        event=sensor(x,y);expected=0 if index==5 else (0x31 if index==0 else 0x33)<<24|y<<12|x
        assert event==expected,(index,hex(event),hex(expected))
        samples.append(dict(x=x,y=y,event=event))
    release=call(0x1b89f8,0x10000000);assert release==0x30047024
    call(setter,0,0)
    assert word(0x48ebbc)==word(0x48ebd0)==word(0x48ebd4)==0
    assert sensor(28,70)==0x3104601c and sensor(44,70)==0
    assert call(0x1b89f8,0x10000000)==0x3004602c
    report=dict(firmware_sha256=FIRMWARE_SHA256,descriptor_hex=DESCRIPTOR.hex(),samples=samples,release=release,
        checks=['empty configuration reproduces endpoint-only behavior','exported getter/setter preserve descriptor pointer and count',
                'actual firmware emits held moves and reversals with zero threshold','stationary contact does not flood events',
                'exact original configuration restored; writes bounded to touch state/stack'],
        scope='Actual reference ARM touch processor; simulated sensor, timer and queue services; physical acceptance pending')
    if folder:(folder/'continuous-touch-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':print(json.dumps(verify(),indent=2))
