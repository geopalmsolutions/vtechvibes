"""Read the watch's app state and inspect local copies; never write to the watch."""
import argparse
from collections import Counter
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parent
PRODUCT = Path(r"C:\ProgramData\VTech\DA\Kidizoom\5490_CA_eng")
PROGRAM = Path(r"C:\Program Files (x86)\VTech\DownloadManager\Applications\Kidizoom5490_CA_eng")
PACKAGE = "58-549000-200-707.kpa"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def strings(data, minimum=8):
    return [{"offset": m.start(), "text": m.group().decode("ascii")}
            for m in re.finditer(rb"[ -~]{%d,}" % minimum, data)]


def entropy(data):
    return round(-sum((n / len(data)) * math.log2(n / len(data))
                      for n in Counter(data).values()), 4) if data else 0


def describe(data):
    magic = {"zip": b"PK\x03\x04", "gzip": b"\x1f\x8b\x08", "elf": b"\x7fELF",
             "png": b"\x89PNG\r\n\x1a\n", "jpeg": b"\xff\xd8\xff", "riff": b"RIFF"}
    return {
        "size": len(data), "sha256": sha256(data), "magic_ascii": repr(data[:16]),
        "first_64_hex": data[:64].hex(" "), "last_64_hex": data[-64:].hex(" "),
        "strings": strings(data),
        "signatures": {name: [m.start() for m in re.finditer(re.escape(sig), data)]
                       for name, sig in magic.items()},
        "blocks_4k": [{"offset": i, "entropy": entropy(data[i:i + 4096]),
                       "zero_bytes": data[i:i + 4096].count(0)}
                      for i in range(0, len(data), 4096)],
        "first_256_le32": [hex(v[0]) for v in struct.iter_unpack("<I", data[:256])],
    }


def capture(drive):
    drive = drive.resolve()
    label = ctypes.create_unicode_buffer(261)
    if not ctypes.windll.kernel32.GetVolumeInformationW(str(drive), label, len(label),
                                                       None, None, None, None, 0):
        raise OSError("Cannot read device volume label")
    if label.value != "VTech 5490":
        raise ValueError(f"Expected VTech 5490, found {label.value!r}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = ROOT / "backups" / ("freedraw-app-state-" + stamp)
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for folder in ("VTE_DATA", "DOWNLOAD"):
        for source in sorted((drive / folder).rglob("*")):
            relative = source.relative_to(drive)
            destination = target / relative
            if source.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            before = source.read_bytes()
            destination.write_bytes(before)
            after = source.read_bytes()
            if sha256(before) != sha256(after) or sha256(destination.read_bytes()) != sha256(after):
                raise ValueError(f"Snapshot verification failed: {relative}")
            records.append({"Path": str(relative), "Length": len(before), "SHA256": sha256(before)})
    (target / "manifest.json").write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
    return target, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--drive", type=Path, default=Path("D:/"))
    parser.add_argument("--owner-confirmed", action="store_true",
                        help="Record an explicit owner report that this capture opens and draws")
    args = parser.parse_args()
    snapshot, records = capture(args.drive)
    original_manifest = ROOT / "backups" / "usb-files-20261126-205421" / "manifest.json"
    before = {x["Path"].lower(): x for x in json.loads(original_manifest.read_text(encoding="utf-8-sig"))}
    changes = [{"path": x["Path"], "kind": "added" if x["Path"].lower() not in before else "modified"}
               for x in records if x["Path"].lower() not in before
               or x["SHA256"].lower() != before[x["Path"].lower()]["SHA256"].lower()]
    data = (snapshot / "VTE_DATA" / "LL" / "APPS" / PACKAGE).read_bytes()
    cache = PRODUCT / "APPS" / PACKAGE.removesuffix(".kpa") / PACKAGE
    out = ROOT / "research" / "freedraw"
    out.mkdir(parents=True, exist_ok=True)
    local = out / PACKAGE
    if local.exists() and sha256(local.read_bytes()) != sha256(data):
        raise ValueError("Research baseline differs; preserve and review before replacing")
    if not local.exists():
        local.write_bytes(data)
    report = {"captured_at_utc": datetime.now(timezone.utc).isoformat(),
              "snapshot": str(snapshot.relative_to(ROOT)), "snapshot_file_count": len(records),
              "scope": "VTE_DATA and DOWNLOAD only; original media backup retained separately",
              "changes_from_initial": changes, "package": describe(data),
              "cache_matches_device": cache.exists() and cache.read_bytes() == data,
              "owner_confirmed_opens_and_draws": args.owner_confirmed}
    (out / "analysis.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    symbols = {}
    pattern = re.compile(r"kpa|encrypt|decrypt|checksum|signature|firmware|app_data|package|cipher|compress|inflate|deflate|Get.*Version", re.I)
    for name in ("KidiDiskAccessLib.dll", "smartWatch.dll"):
        dll = PROGRAM / name
        body = dll.read_bytes()
        symbols[name] = {"sha256": sha256(body), "size": len(body),
                         "matching_strings": [s for s in strings(body) if pattern.search(s["text"])]}
    (out / "vendor-symbols.json").write_text(json.dumps(symbols, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "package"}, indent=2))
    print(json.dumps({k: v for k, v in report["package"].items()
                      if k not in ("strings", "blocks_4k", "first_256_le32")}, indent=2))
    print("First package strings:", json.dumps(report["package"]["strings"][:35]))
    print("DLL symbols:", json.dumps(symbols, indent=2))


if __name__ == "__main__":
    main()
