"""Build a local ARM execution probe using the preserved FreeDraw package.

No device access. A separate, bounded staging command is needed to run it.
The vendor header/resources remain unchanged and must not be redistributed.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import struct

from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM
from decode_freedraw import ROOT, DEFAULT_PACKAGE, PACKAGE_NAME, decode, digest, transform

FIRMWARE_SHA256 = "d0fe892b6b63a896c799c6f1ce1b97cad7d0e1348d7545255c8de5c081ad1f9a"
SLOTS = {"open": 0xC18, "close": 0xC1C, "read": 0xC20, "write": 0xC24, "seek": 0xC2C}
PATHS = [b"A:\\DOWNLOAD\\DX3PROBE.TXT\0", b"F:\\DOWNLOAD\\DX3PROBE.TXT\0"]


def byte_directive(label, data):
    return f"\n.balign 4\n{label}:\n.byte " + ",".join(str(b) for b in data) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument("--firmware", type=Path, default=ROOT / "research/firmware-reference/APP_DATA.BIN")
    args = parser.parse_args()
    package = args.package.read_bytes()
    plain, mask, decode_report = decode(package)
    firmware = args.firmware.read_bytes()
    if digest(firmware) != FIRMWARE_SHA256:
        raise ValueError("Unrecognized reference firmware; no device firmware changes are needed")
    signatures = []
    for name, slot in SLOTS.items():
        target, = struct.unpack_from("<I", firmware, 0x806B0 + slot)
        prefix = firmware[0x80000 + target:0x80000 + target + 16]
        signatures.append({"name": name, "slot": slot, "reference_target": target, "prefix_hex": prefix.hex()})
    nonce = secrets.token_hex(16).encode("ascii")
    pending = b"DX3-PROBE-PENDING".ljust(32) + nonce
    executed = b"DX3-PROBE-EXECUTED".ljust(32) + nonce
    source = (ROOT / "probes/marker.s").read_text(encoding="utf-8")
    source += byte_directive("signatures", b"".join(
        struct.pack("<I", x["slot"]) + bytes.fromhex(x["prefix_hex"]) for x in signatures))
    source += byte_directive("path_a", PATHS[0])
    source += byte_directive("path_f", PATHS[1])
    source += byte_directive("pending_marker", pending)
    source += byte_directive("executed_marker", executed)
    encoded, _ = Ks(KS_ARCH_ARM, KS_MODE_ARM).asm(source, addr=0x500010)
    code = bytes(encoded)
    if len(code) > 0x1000 or len(code) % 4:
        raise ValueError("Unexpected code size")
    modified = bytearray(plain)
    modified[16:16 + len(code)] = code
    offset = decode_report["payload_offset"]
    result = package[:offset] + transform(modified, mask, offset)
    if result[:offset] != package[:offset] or len(result) != len(package):
        raise ValueError("Package header/size changed")
    if transform(result[offset:], mask, offset) != modified:
        raise ValueError("Modified package failed decode check")
    if result[offset + 16 + len(code):] != package[offset + 16 + len(code):]:
        raise ValueError("Bytes outside the native entry replacement changed")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = ROOT / "research" / ("marker-probe-" + stamp)
    output.mkdir(parents=True, exist_ok=False)
    (output / PACKAGE_NAME).write_bytes(result)
    (output / "entry.bin").write_bytes(code)
    (output / "entry-expanded.s").write_text(source, encoding="utf-8")
    (output / "DX3PROBE.TXT").write_bytes(pending)
    (output / "expected-executed.txt").write_bytes(executed)
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_sha256": digest(package), "package_sha256": digest(result),
        "entry_sha256": digest(code), "entry_length": len(code),
        "replaced_payload_start": 16, "replaced_payload_end": 16 + len(code),
        "package_header_unchanged": True, "package_size_unchanged": True,
        "reference_firmware_sha256": digest(firmware), "api_signatures": signatures,
        "pending_marker_hex": pending.hex(), "executed_marker_hex": executed.hex(),
        "device_verified": False,
        "limits": "API prefix guards fail closed; reference firmware version match and loader acceptance unproven",
    }
    (output / "build.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), **report}, indent=2))


if __name__ == "__main__":
    main()
