"""Compile the owner's Brick Breaker and wrap it in the preserved local KPA.

This writes only ignored local artifacts. Package identity/resources still belong
to the owner's FreeDraw installation; no vendor bytes are redistributed.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
from elftools.elf.elffile import ELFFile
from decode_freedraw import ROOT, DEFAULT_PACKAGE, PACKAGE_NAME, decode, digest, transform
from build_probe import FIRMWARE_SHA256

GAME_APIS = {
    "delay":0x1250, "memory_init":0x12c0, "get_buffer":0x12b4,
    "graphics_init":0x235c, "layer_init":0x2398, "layer_clear":0x23bc,
    "graphics_mode":0x2360, "graphics_context":0x2384, "graphics_flag":0xf10,
    "app_services_init":0x19fc, "event_flush":0x172c, "activity":0x2c18,
    "event_poll":0x1724, "event_translate":0x17d0, "present":0x2368,
    "cleanup":0x1f1c, "app_services_exit":0x1a20,
}


def build(kind="brick-breaker", sources=("watch.c", "game.c"), defines=(), extra_apis=None, headers=None):
    baseline = DEFAULT_PACKAGE.read_bytes()
    plain, mask, decoded = decode(baseline)
    firmware = (ROOT / "research/firmware-reference/APP_DATA.BIN").read_bytes()
    if digest(firmware) != FIRMWARE_SHA256:
        raise ValueError("Reference firmware hash mismatch")
    output = ROOT / "research" / (kind + "-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    output.mkdir(parents=True, exist_ok=False)
    signatures = []
    header = "#include <stdint.h>\nstatic const struct { uint32_t slot, words[4]; } api_signatures[] = {\n"
    for name, slot in (GAME_APIS | (extra_apis or {})).items():
        target, = struct.unpack_from("<I", firmware, 0x806b0 + slot)
        prefix = firmware[0x80000 + target:0x80000 + target + 16]
        signatures.append({"name":name,"slot":slot,"reference_target":target,"prefix_hex":prefix.hex()})
        header += "{0x%x,{%s}},\n" % (slot, ",".join("0x%x"%w for w in struct.unpack("<4I",prefix)))
    (output / "api_signatures.h").write_text(header + "};\n",encoding="utf-8")
    for name, content in (headers or {}).items():
        if Path(name).name!=name or not name.endswith('.h'): raise ValueError('Expected generated header name')
        (output/name).write_text(content,encoding='utf-8')
    environment = dict(os.environ)
    environment["ZIG_GLOBAL_CACHE_DIR"] = str(ROOT / "research/zig-cache")
    environment["ZIG_LOCAL_CACHE_DIR"] = str(output / "zig-cache")
    command = [sys.executable,"-m","ziglang","cc","-target","arm-freestanding-eabi",
               "-mcpu=arm926ej_s","-marm","-mfloat-abi=soft","-Os","-g","-ffreestanding",
               "-fno-builtin","-fno-stack-protector","-fno-unwind-tables","-fno-asynchronous-unwind-tables",
               "-nostdlib","-Wall","-Wextra","-Werror","-I",str(output),
               *["-D"+define for define in defines], *[str(ROOT/"game"/source) for source in sources],
               "-Wl,-T,"+str(ROOT/"game/linker.ld"),"-Wl,-e,app_entry","-Wl,--build-id=none","-o",str(output/"game.elf")]
    subprocess.run(command,check=True,cwd=ROOT,env=environment)
    program = bytearray(plain)
    program[16:0x7ea8] = bytes(0x7ea8 - 16)
    symbols = {}
    with (output / "game.elf").open("rb") as stream:
        elf = ELFFile(stream)
        if elf["e_machine"] != "EM_ARM" or elf["e_entry"] != 0x500010:
            raise ValueError("Unexpected ELF target/entry")
        last_address = 0x500010
        for section in elf.iter_sections():
            if not section["sh_flags"] & 2 or not section["sh_size"]:
                continue
            start, size = section["sh_addr"], section["sh_size"]
            if not 0x500010 <= start < start + size <= 0x507ea8:
                raise ValueError("Allocated section outside bounded app region: " + section.name)
            if section["sh_type"] != "SHT_NOBITS":
                program[start - 0x500000:start - 0x500000 + size] = section.data()
            last_address = max(last_address, start + size)
        for symbol in elf.get_section_by_name(".symtab").iter_symbols():
            if symbol.name and symbol["st_value"]:
                symbols[symbol.name] = {"address":symbol["st_value"],"size":symbol["st_size"]}
    package = baseline[:0xa00] + transform(program,mask,0xa00)
    if (len(package) != len(baseline) or package[:0xa10] != baseline[:0xa10]
            or package[0xa00 + 0x7ea8:] != baseline[0xa00 + 0x7ea8:]
            or transform(package[0xa00:],mask,0xa00) != program):
        raise ValueError("Package preservation/roundtrip failure")
    (output / PACKAGE_NAME).write_bytes(package)
    (output / "program.bin").write_bytes(program[:0x7ea8])
    (output / "symbols.json").write_text(json.dumps(symbols,indent=2)+"\n",encoding="utf-8")
    report = {"kind":kind, "baseline_sha256":digest(baseline),
              "package_sha256":digest(package),"program_sha256":digest(program[:0x7ea8]),
              "program_used_bytes":last_address-0x500000,"api_signatures":signatures,
              "sources":{str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in sorted((ROOT/"game").glob("*"))},
              "compiler":"ziglang 0.13.0 / ARM926EJ-S freestanding C", "device_verified":False,
              "limits":"Uses FreeDraw package slot; graphics/input/timing still need owner acceptance"}
    (output / "build.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return output


def main():
    output = build()
    report = json.loads((output/"build.json").read_text())
    print(json.dumps({"output":str(output),"package_sha256":report["package_sha256"],
                      "program_used_bytes":report["program_used_bytes"]},indent=2))


if __name__ == "__main__":
    main()
