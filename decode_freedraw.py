"""Decode the exact owner-installed FreeDraw sample to local files only.

The mask is recovered under a zero-padding hypothesis, supported by coherent
ARM instructions and an independently inspected firmware sector decoder.
Round-trip equality checks our transform, not authenticity or device acceptance.
This is deliberately not a general KPA decryptor.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parent
PACKAGE_NAME = "58-549000-200-707.kpa"
BASELINE_SHA256 = "254c0b5f6a290d0d9233c685bcd66d17b284a8d8177b86e822760df19d6f0b44"
DEFAULT_PACKAGE = ROOT / "research" / "freedraw" / PACKAGE_NAME
SECTOR_SIZE = 512


def digest(data):
    return hashlib.sha256(data).hexdigest()


def transform(payload, mask, file_offset):
    if len(mask) != SECTOR_SIZE or len(payload) % SECTOR_SIZE or file_offset % SECTOR_SIZE:
        raise ValueError("Transform requires aligned whole sectors and a 512-byte mask")
    key = struct.unpack("<128I", mask)
    words = struct.unpack(f"<{len(payload) // 4}I", payload)
    return struct.pack(f"<{len(words)}I", *(
        word ^ key[index % 128] ^ ((file_offset + index * 4) // SECTOR_SIZE)
        for index, word in enumerate(words)))


def decode(data):
    if len(data) != 192000 or digest(data) != BASELINE_SHA256:
        raise ValueError("Expected the exact preserved FreeDraw package; refusing an unknown sample")
    if data[:6] != b"VTKiDi":
        raise ValueError("Bad KPA magic")
    offset, = struct.unpack_from("<I", data, 13)
    if offset != 0xA00 or offset >= len(data):
        raise ValueError("Unexpected payload offset")
    payload = data[offset:]
    normalized = transform(payload, bytes(SECTOR_SIZE), offset)
    blocks = [normalized[i:i + SECTOR_SIZE] for i in range(0, len(normalized), SECTOR_SIZE)]
    candidates = Counter(blocks).most_common(2)
    mask, repeats = candidates[0]
    if repeats != 42 or repeats <= candidates[1][1]:
        raise ValueError("Unexpected zero-padding evidence")
    plain = transform(payload, mask, offset)
    header = struct.unpack_from("<4I", plain)
    if header != (0x500000, 0x500010, 0x7EA8, 0x8150):
        raise ValueError("Recovered program header does not match the inspected sample")
    if plain[16:32].hex() != "00482de904b08de218d04de218000be5":
        raise ValueError("Recovered ARM entry instructions differ")
    if b"VTAppDL\\KA2707\\FreeDraw.c" not in plain[:header[2]]:
        raise ValueError("Missing expected program diagnostic string")
    roundtrip = data[:offset] + transform(plain, mask, offset)
    if roundtrip != data:
        raise ValueError("Package transform failed round-trip verification")
    report = {
        "baseline_sha256": digest(data), "payload_offset": offset,
        "payload_size": len(plain), "payload_sha256": digest(plain),
        "mask_sha256": digest(mask), "repeated_normalized_sectors": repeats,
        "first_mask_source_payload_sector": blocks.index(mask),
        "program_header": dict(zip(("load_address", "entry_address",
                                    "initialized_length_observed", "memory_length_inferred"), header)),
        "roundtrip_byte_identical": True,
        "key_recovery_basis": "Most frequent normalized sector assumed to be zero-filled plaintext",
        "limits": "Static sample-specific decoding; not a signature check or watch execution test",
    }
    return plain, mask, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument("--output", type=Path, default=ROOT / "research" / "decoded-freedraw")
    args = parser.parse_args()
    plain, mask, report = decode(args.package.read_bytes())
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "research"):
        raise ValueError("Decoded vendor bytes must stay in the ignored local research directory")
    output.mkdir(parents=True, exist_ok=True)
    (output / "payload.bin").write_bytes(plain)
    (output / "mask.bin").write_bytes(mask)
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
