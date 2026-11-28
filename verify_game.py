"""Exercise the actual ARM game with simulated watch APIs and capture its pixels.

This verifies software behavior. Display format, physical touch, and timing still
require an owner test; the hardware itself is not emulated.
"""
import argparse
import json
from pathlib import Path
import struct
import zlib
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7, UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11, UC_ARM_REG_R12, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC
from decode_freedraw import ROOT, DEFAULT_PACKAGE, PACKAGE_NAME, digest, decode, transform

STOP, STACK, TOP, FRAME = 0xF00000, 0x1000000, 0x1010000, 0x600000
FIELDS = "x y vx vy paddle score lives level state remaining".split()
SAVED_REGS = [UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
              UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11]


def png(path, pixels, scale=4):
    colors = [((v >> 10 & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v & 31) * 255 // 31)
              for (v,) in struct.iter_unpack("<H", pixels)]
    raw = bytearray()
    for y in range(128):
        row = b"\0" + b"".join(bytes(colors[y * 128 + x]) * scale for x in range(128))
        raw.extend(row * scale)
    def chunk(kind, data):
        return struct.pack(">I",len(data)) + kind + data + struct.pack(">I",zlib.crc32(kind + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">2I5B",128*scale,128*scale,8,2,0,0,0))
                     + chunk(b"IDAT",zlib.compress(raw)) + chunk(b"IEND",b""))


class Watch:
    def __init__(self, folder, bad_signature=None, bad_buffer=False, exit_event=0x5000010E):
        self.report = json.loads((folder / "build.json").read_text())
        self.symbols = json.loads((folder / "symbols.json").read_text())
        self.code = (folder / "program.bin").read_bytes()
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.uc.mem_map(0, 0x800000)
        self.uc.mem_map(STOP, 0x1000)
        self.uc.mem_map(STACK, TOP - STACK)
        self.uc.mem_write(0x500000, self.code)
        self.game_address = self.symbols["game"]["address"]
        self.mutable_ranges = [(self.game_address,self.game_address+64)]
        for name in ('vibes','game2048','bitfall','input_trace','trace_state'):
            if name in self.symbols:
                symbol=self.symbols[name]
                self.mutable_ranges.append((symbol['address'],symbol['address']+symbol['size']))
        self.calls, self.frames = [], []
        self.frame_count, self.event_used = 0, False
        self.bad_buffer, self.exit_event = bad_buffer, exit_event
        self.max_frames = 45
        self.capture_at = {0, 20, 40}
        self.bad_signature = bad_signature
        self.touch_config_pointer=0;self.touch_config_count=0;self.touch_config_calls=[]
        for signature in self.report["api_signatures"]:
            address = signature["reference_target"]
            prefix = bytes.fromhex(signature["prefix_hex"])
            if signature["name"] == bad_signature: prefix = bytes([prefix[0]^1]) + prefix[1:]
            self.uc.mem_write(address, prefix)
            self.uc.mem_write(0x6b0+signature["slot"],struct.pack("<I",address))
            self.uc.hook_add(UC_HOOK_CODE,self.api,user_data=signature["name"],begin=address,end=address)
        self.uc.hook_add(UC_HOOK_MEM_WRITE,self.memory_write)

    def memory_write(self, uc, access, address, size, value, user):
        allowed = ((STACK <= address < address+size <= TOP) or
                   any(start <= address < address+size <= end for start,end in self.mutable_ranges) or
                   (FRAME <= address < address+size <= FRAME+0x20000))
        if not allowed: raise AssertionError(f"Write outside game state/stack/buffers at {address:#x}")

    def api(self, uc, address, size, name):
        a,b,c = [uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2)]
        assert uc.reg_read(UC_ARM_REG_SP)%8 == 0
        self.calls.append(name)
        result = 0
        if name == "memory_init":
            assert struct.unpack("<8I",uc.mem_read(a,32)) == (0x8000,0x8000,0x8000,0x8000,0,0x96000,0x96000,0x258000)
        elif name == "get_buffer":
            assert a < 4
            result = 0 if self.bad_buffer else FRAME + a * 0x8000
        elif name == "layer_init":
            assert a < 4
            assert struct.unpack("<4hI",uc.mem_read(b,12)) == (128,128,4,0,FRAME+a*0x8000)
        elif name == "layer_clear":
            assert a < 4
            uc.mem_write(FRAME+a*0x8000,b"\0\x80"*16384)
        elif name == "graphics_init": assert a == 5
        elif name == "graphics_mode": assert a == 1
        elif name == "graphics_context": result = 0x480000
        elif name == "graphics_flag": assert a == 0x480000 and b == 1
        elif name == "app_services_init": assert a == 255 and b == 255
        elif name == "activity": assert a in (0,1)
        elif name == "event_translate": result = a
        elif name == "touch_config_get":
            uc.mem_write(a,struct.pack('<I',self.touch_config_count));result=self.touch_config_pointer
        elif name == "touch_config_set":
            self.touch_config_calls.append((a,b))
            assert (a,b)==(self.touch_config_pointer,self.touch_config_count) or (a==self.symbols['drag_region']['address'] and b==1)
            if a==self.symbols['drag_region']['address']:
                assert bytes(uc.mem_read(a,24))==struct.pack('<BB7hII',0,0,0,0,128,128,0,0,0,0,0)
        elif name == "trace_open": result = 0xffffffff  # No prepared file in ordinary game tests.
        elif name == "event_poll":
            result = self.poll_event()
        elif name == "present":
            if self.frame_count in self.capture_at:
                self.frames.append((self.frame_count,bytes(uc.mem_read(FRAME,0x8000))))
        elif name == "delay":
            assert a == 16
            self.frame_count += 1
            self.event_used = False
        elif name not in ("event_flush","cleanup","app_services_exit"):
            raise AssertionError("Unexpected API: " + name)
        for register in (UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_R12):
            uc.reg_write(register,0xBADCA11)
        uc.reg_write(UC_ARM_REG_R0,result)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))

    def poll_event(self):
        if self.frame_count >= self.max_frames: return self.exit_event
        if not self.event_used and self.frame_count > 1:
            self.event_used = True
            state = self.state()
            kind = 0x31000000 if state["state"] == 0 else 0x33000000
            return kind | (115 << 12) | max(0,min(127,state["x"] >> 8))
        return 0

    def call(self, name, *args):
        preserved = {r:0xCA000+i*16 for i,r in enumerate(SAVED_REGS)}
        for r,value in preserved.items(): self.uc.reg_write(r,value)
        for r,value in zip((UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3),args):
            self.uc.reg_write(r,value & 0xFFFFFFFF)
        self.uc.reg_write(UC_ARM_REG_SP,TOP)
        self.uc.reg_write(UC_ARM_REG_LR,STOP)
        self.uc.emu_start(self.symbols[name]["address"],STOP,timeout=15000000,count=15000000)
        assert self.uc.reg_read(UC_ARM_REG_PC) == STOP, "Function failed to return within bounds: " + name
        assert self.uc.reg_read(UC_ARM_REG_SP) == TOP
        assert all(self.uc.reg_read(r)==value for r,value in preserved.items())
        return self.uc.reg_read(UC_ARM_REG_R0)

    def state(self):
        data = bytes(self.uc.mem_read(self.game_address,64))
        return dict(zip(FIELDS,struct.unpack_from("<10i",data))) | {"bricks":list(data[40:])}

    def set_state(self, **changes):
        state = self.state() | changes
        self.uc.mem_write(self.game_address,struct.pack("<10i",*(state[k] for k in FIELDS)) + bytes(state["bricks"]))


def verify_core(watch, folder):
    passed = []
    watch.call("game_reset")
    assert watch.state()["lives"] == 3 and watch.state()["remaining"] == 24 and watch.state()["state"] == 0
    passed.append("initial lives and bricks")
    watch.call("game_touch",0,0); assert watch.state()["paddle"] == 16
    watch.call("game_touch",127,0); assert watch.state()["paddle"] == 111
    watch.call("game_touch",64,1); assert watch.state()["state"] == 1
    passed.append("paddle clamping and tap launch")
    watch.set_state(x=4*256,y=70*256,vx=-256,vy=-340)
    watch.call("game_step"); assert watch.state()["vx"] == 256 and watch.state()["x"] == 4*256
    passed.append("side wall rebound")
    watch.set_state(x=64*256,y=17*256,vx=100,vy=-340)
    watch.call("game_step"); assert watch.state()["vy"] > 0
    passed.append("ceiling rebound")
    watch.set_state(x=64*256,y=108*256,vx=0,vy=512,paddle=64)
    watch.call("game_step"); assert watch.state()["vy"] < 0 and watch.state()["vx"] != 0
    passed.append("paddle rebound and nonvertical trajectory")
    watch.set_state(x=14*256,y=33*256,vx=0,vy=-512,bricks=[1]+[0]*23,remaining=1,score=0)
    watch.call("game_step")
    assert watch.state()["remaining"] == 0 and watch.state()["score"] == 10 and watch.state()["state"] == 2
    passed.append("brick collision score and cleared level")
    watch.call("game_touch",64,1)
    assert watch.state()["level"] == 2 and watch.state()["remaining"] == 24 and watch.state()["state"] == 0
    passed.append("next level resets bricks")
    watch.set_state(state=1,y=129*256,x=20*256,vy=256)
    watch.call("game_step"); assert watch.state()["lives"] == 2 and watch.state()["state"] == 0
    watch.set_state(state=1,lives=1,y=129*256,vy=256)
    watch.call("game_step"); assert watch.state()["lives"] == 0 and watch.state()["state"] == 3
    watch.call("game_touch",64,1); assert watch.state()["lives"] == 3 and watch.state()["score"] == 0
    passed.append("life loss game over and retry")
    for tick in range(2000):
        state = watch.state()
        watch.call("game_touch",state["x"]>>8, int(state["state"] != 1))
        watch.call("game_step")
        state = watch.state()
        assert state["remaining"] == sum(state["bricks"]) and 0 <= state["remaining"] <= 24
        assert 0 <= state["lives"] <= 3 and 16 <= state["paddle"] <= 111
    assert watch.state()["score"] > 0
    passed.append("2000 physics steps preserve state invariants")
    for state in range(4):
        watch.set_state(state=state,x=64*256,y=82*256)
        watch.call("game_render",FRAME)
        pixels=bytes(watch.uc.mem_read(FRAME,0x8000))
        assert all(value < 0x8000 for (value,) in struct.iter_unpack("<H",pixels))
        png(folder/f"state-{state}.png",pixels)
    passed.append("all four screens render within framebuffer")
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("build",type=Path)
    folder = parser.parse_args().build.resolve()
    if not folder.is_relative_to(ROOT/"research"): raise ValueError("Expected local research build")
    watch = Watch(folder)
    package = (folder/PACKAGE_NAME).read_bytes()
    baseline = DEFAULT_PACKAGE.read_bytes()
    plain,mask,_ = decode(baseline)
    assert digest(package) == watch.report["package_sha256"]
    assert digest(watch.code) == watch.report["program_sha256"]
    assert transform(package[0xa00:],mask,0xa00)[:0x7ea8] == watch.code
    assert package[:0xa10] == baseline[:0xa10] and package[0xa00+0x7ea8:] == baseline[0xa00+0x7ea8:]
    passed = verify_core(watch, folder)
    for name,event,expected in (("home",0x5000010E,0xF0A10000),("camera",0x50000104,0xF0A00002),("system",0xF0500302,0xF0500302)):
        full = Watch(folder,exit_event=event)
        full.max_frames = 45 if name == "home" else 2
        result = full.call("app_entry",0)
        assert result == expected and full.calls[-3:] == ["activity","cleanup","app_services_exit"]
        if name == "home":
            assert full.state()["paddle"] != 64
            for frame,pixels in full.frames: png(folder/f"frame-{frame:03}.png",pixels)
        passed.append(name + " exit from complete app loop")
    for signature in watch.report["api_signatures"]:
        guarded = Watch(folder,bad_signature=signature["name"])
        assert guarded.call("app_entry",0) == 0 and not guarded.calls
    passed.append("all 17 API mismatch guards fail before calls")
    invalid = Watch(folder,bad_buffer=True)
    assert invalid.call("app_entry",0) == 0 and "layer_init" not in invalid.calls
    passed.append("invalid framebuffer rejected")
    result = {"package_sha256":digest(package),"program_sha256":digest(watch.code),
              "passed":passed,"scope":"Actual ARM game and lifecycle with simulated firmware APIs; hardware acceptance pending"}
    (folder/"verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__ == "__main__": main()
