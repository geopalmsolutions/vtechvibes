"""Run the actual ARM probe in Unicorn with bounded, simulated file APIs.

This tests probe logic and register/memory discipline. It does not emulate
the watch's loader, firmware, flash storage, or physical device behavior.
"""
import argparse
import json
from pathlib import Path
import struct

from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2,
    UC_ARM_REG_R3, UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
    UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11,
    UC_ARM_REG_R12, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)
from decode_freedraw import ROOT, DEFAULT_PACKAGE, PACKAGE_NAME, digest, decode, transform
from build_probe import PATHS

PRESERVED = [UC_ARM_REG_R4, UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R7,
             UC_ARM_REG_R8, UC_ARM_REG_R9, UC_ARM_REG_R10, UC_ARM_REG_R11]
STOP = 0x700000
STACK_START = 0x800000
STACK_TOP = 0x810000


def run_case(code, report, case):
    machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    machine.mem_map(0, 0x600000)
    machine.mem_map(STOP, 0x1000)
    machine.mem_map(STACK_START, STACK_TOP - STACK_START)
    machine.mem_write(0x500010, code)
    signatures = report["api_signatures"]
    by_address = {}
    for item in signatures:
        target = item["reference_target"]
        machine.mem_write(0x6B0 + item["slot"], struct.pack("<I", target))
        prefix = bytes.fromhex(item["prefix_hex"])
        if case.get("bad_signature") == item["name"]:
            prefix = bytes([prefix[0] ^ 1]) + prefix[1:]
        machine.mem_write(target, prefix)
        by_address[target] = item["name"]
    if "bad_pointer" in case:
        machine.mem_write(0x6B0 + signatures[0]["slot"], struct.pack("<I", case["bad_pointer"]))
    original_regs = {r: 0xA000 + i * 0x100 for i, r in enumerate(PRESERVED)}
    for r, value in original_regs.items():
        machine.reg_write(r, value)
    machine.reg_write(UC_ARM_REG_SP, STACK_TOP)
    machine.reg_write(UC_ARM_REG_LR, STOP)
    machine.reg_write(UC_ARM_REG_R0, 0x12345678)
    pending = bytes.fromhex(report["pending_marker_hex"])
    executed = bytes.fromhex(report["executed_marker_hex"])
    path_names = [p[:-1].decode("ascii") for p in PATHS]
    files = {}
    if case.get("drive"):
        initial = b"unrelated file".ljust(64) if case.get("wrong_marker") else pending
        files[path_names[case["drive"] == "F"]] = bytearray(initial)
    descriptors = {}
    calls, writes = [], []

    def memory_write(uc, access, address, size, value, user):
        if not STACK_START <= address < address + size <= STACK_TOP:
            raise AssertionError(f"Probe wrote outside its stack: {address:#x}")

    def callback(uc, address, size, user):
        if address not in by_address:
            if not 0x500010 <= address < 0x500010 + len(code):
                raise AssertionError(f"Unexpected code execution: {address:#x}")
            return
        name = by_address[address]
        a, b, c = [uc.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)]
        assert uc.reg_read(UC_ARM_REG_SP) % 8 == 0, "Unaligned API call stack"
        calls.append(name)
        result = 0
        if name == "open":
            path = bytes(uc.mem_read(a, 128)).split(b"\0", 1)[0].decode("ascii")
            assert path in path_names and b == 2, (path, b)
            if path not in files or case.get("open_error"):
                result = -1
            else:
                result = 7
                descriptors[result] = [path, 0]
        elif name == "close":
            assert a in descriptors
            del descriptors[a]
        else:
            assert a in descriptors, "Operation on unopened file"
            path, position = descriptors[a]
            if name == "read":
                assert c == 64 and STACK_START <= b <= STACK_TOP - c
                if case.get("read_error"):
                    result = -1
                else:
                    result = 20 if case.get("short_read") else 64
                    uc.mem_write(b, bytes(files[path][position:position + result]))
                    descriptors[a][1] += result
            elif name == "seek":
                assert b == 0 and c == 0
                result = -1 if case.get("seek_error") else 0
                if result == 0:
                    descriptors[a][1] = 0
            elif name == "write":
                data = bytes(uc.mem_read(b, c))
                assert c == 64 and position == 0 and data == executed
                assert bytes(files[path]) == pending, "Attempt to overwrite unrelated content"
                result = -1 if case.get("write_error") else 12 if case.get("short_write") else c
                if result > 0:
                    files[path][position:position + result] = data[:result]
                writes.append({"path": path, "result": result})
        for register in (UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R12):
            uc.reg_write(register, 0xBADCA11)
        uc.reg_write(UC_ARM_REG_R0, result & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    machine.hook_add(UC_HOOK_MEM_WRITE, memory_write)
    machine.hook_add(UC_HOOK_CODE, callback)
    machine.emu_start(0x500010, STOP, timeout=1000000, count=10000)
    assert machine.reg_read(UC_ARM_REG_PC) == STOP, "Probe did not return within instruction budget"
    assert machine.reg_read(UC_ARM_REG_SP) == STACK_TOP
    assert machine.reg_read(UC_ARM_REG_R0) == 0
    assert all(machine.reg_read(r) == value for r, value in original_regs.items())
    assert not descriptors, "Leaked open file"
    if case.get("success"):
        assert len(writes) == 1 and any(bytes(content) == executed for content in files.values())
    elif not case.get("short_write") and not case.get("write_error"):
        assert not writes, "Unexpected file-write attempt"
    if case.get("bad_signature") or "bad_pointer" in case:
        assert not calls, "API guard did not fail closed"
    return {"case": case["name"], "passed": True, "api_calls": calls, "writes": writes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    folder = args.build.resolve()
    if not folder.is_relative_to(ROOT / "research"):
        raise ValueError("Use a build under the ignored research directory")
    report = json.loads((folder / "build.json").read_text(encoding="utf-8"))
    code = (folder / "entry.bin").read_bytes()
    package = (folder / PACKAGE_NAME).read_bytes()
    assert digest(code) == report["entry_sha256"]
    assert digest(package) == report["package_sha256"]
    baseline = DEFAULT_PACKAGE.read_bytes()
    plain, mask, decoded = decode(baseline)
    payload = transform(package[0xA00:], mask, 0xA00)
    assert package[:0xA00] == baseline[:0xA00]
    assert payload[:16] == plain[:16]
    assert payload[16:16 + len(code)] == code
    assert payload[16 + len(code):] == plain[16 + len(code):]
    cases = [
        {"name": "A drive success", "drive": "A", "success": True},
        {"name": "F drive success after A absent", "drive": "F", "success": True},
        {"name": "No test file"},
        *[{"name": flag, "drive": "A", flag: True} for flag in
          ("wrong_marker", "open_error", "read_error", "short_read", "seek_error", "write_error", "short_write")],
        *[{"name": "Mismatched " + x["name"], "drive": "A", "bad_signature": x["name"]}
          for x in report["api_signatures"]],
        *[{"name": f"Invalid API pointer {p:#x}", "drive": "A", "bad_pointer": p}
          for p in (0, 0x400000, 0xFFFFFFFF, 0x1D53C1)],
    ]
    result = {"package_sha256": digest(package), "entry_sha256": digest(code),
              "scope": "ARM instruction emulation with simulated filesystem APIs; no watch loader/firmware emulation",
              "cases": [run_case(code, report, case) for case in cases]}
    (folder / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": len(result["cases"]), "scope": result["scope"],
                      "package_sha256": result["package_sha256"]}, indent=2))


if __name__ == "__main__":
    main()
