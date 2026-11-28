"""Static PE inspection only; never loads or executes the inspected DLL."""
import argparse
import json
from pathlib import Path
import re
import struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--find")
    p.add_argument("--start", type=lambda s: int(s, 0))
    p.add_argument("--size", type=lambda s: int(s, 0), default=0x300)
    p.add_argument("--imports", action="store_true")
    args = p.parse_args()
    data = args.file.read_bytes()
    pe = pefile.PE(data=data)
    base = pe.OPTIONAL_HEADER.ImageBase
    if pe.FILE_HEADER.Machine != 0x14C:
        raise ValueError("This helper currently handles x86 PE32 only")
    imports = {}
    for dll in getattr(pe, "DIRECTORY_ENTRY_IMPORT", []):
        for item in dll.imports:
            imports[item.address] = dll.dll.decode() + "!" + (item.name.decode() if item.name else str(item.ordinal))
    exports = [{"name": s.name.decode() if s.name else str(s.ordinal), "address": hex(base + s.address)}
               for s in getattr(getattr(pe, "DIRECTORY_ENTRY_EXPORT", None), "symbols", [])]
    print(json.dumps({"file": args.file.name, "image_base": hex(base), "exports": exports,
                      "sections": [{"name": s.Name.rstrip(b'\0').decode(),
                                    "va": hex(base + s.VirtualAddress), "size": s.SizeOfRawData}
                                   for s in pe.sections]}, indent=2))
    if args.imports:
        print(json.dumps({hex(k): v for k, v in imports.items()}, indent=2))
    windows = []
    if args.find:
        for m in re.finditer(re.escape(args.find.encode()), data):
            va = base + pe.get_rva_from_offset(m.start())
            pointer = struct.pack("<I", va)
            refs = []
            for section in pe.sections:
                if not section.Characteristics & 0x20000000:
                    continue
                code = section.get_data()
                for ref in re.finditer(re.escape(pointer), code):
                    address = base + section.VirtualAddress + ref.start()
                    refs.append(hex(address))
                    windows.append((max(base + section.VirtualAddress, address - 0x100), args.size))
            print(json.dumps({"string_offset": hex(m.start()), "string_va": hex(va), "refs": refs}))
    if args.start is not None:
        windows.append((args.start, args.size))
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    decoder.skipdata = True
    for start, size in windows:
        print(f"Disassembly {start:#x}, {size:#x} bytes (start may be mid-instruction)")
        chunk = pe.get_data(start - base, size)
        for ins in decoder.disasm(chunk, start):
            comment = ""
            for pointer in re.findall(r"0x[0-9a-f]+", ins.op_str):
                if int(pointer, 16) in imports:
                    comment = " ; " + imports[int(pointer, 16)]
            print(f"{ins.address:08x}: {ins.mnemonic:8s} {ins.op_str}{comment}")


if __name__ == "__main__":
    main()
