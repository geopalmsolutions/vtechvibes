"""Inspect reference KPA files locally. Never opens or writes the watch drive."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent / "research" / "kidicfw"
BASE = "https://raw.githubusercontent.com/awesomecfw/KidiCFW/main/"
SAMPLES = {
    "reference.kpa": ("KPA/58-193802-200-317.KPA", "dc70414e7f76351638bbbf7280139222e4f590e3"),
    "experimental.kpa": ("Experimental%20Exploits/APPS/58-193802-200-317.KPA", "4bc50b1b24c0050cb0af7efc0dfda0ddb0dd317b"),
}


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    data = {}
    summaries = {}
    for name, (remote_path, expected_blob) in SAMPLES.items():
        local_path = ROOT / name
        if local_path.exists():
            payload = local_path.read_bytes()
        else:
            with urlopen(BASE + remote_path, timeout=30) as response:
                payload = response.read(2_000_001)
        if len(payload) > 2_000_000:
            raise ValueError("Unexpected file size")
        actual_blob = hashlib.sha1(b"blob " + str(len(payload)).encode() + b"\0" + payload).hexdigest()
        if actual_blob != expected_blob:
            raise ValueError(f"Unexpected Git blob for {name}: {actual_blob}")
        if not local_path.exists():
            local_path.write_bytes(payload)
        data[name] = payload
        summaries[name] = {
            "url": BASE + remote_path,
            "git_blob_sha1": actual_blob,
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
            "header_hex": payload[:64].hex(" "),
        }
    original, modified = data["reference.kpa"], data["experimental.kpa"]
    if len(original) != len(modified):
        raise ValueError("Cannot compare samples of unequal size")
    offsets = [i for i, (a, b) in enumerate(zip(original, modified)) if a != b]
    ranges = []
    for offset in offsets:
        if ranges and offset == ranges[-1][1]:
            ranges[-1][1] += 1
        else:
            ranges.append([offset, offset + 1])
    differences = []
    for start, end in ranges[:30]:
        differences.append({
            "start": start, "end_exclusive": end, "length": end - start,
            "reference_hex": original[start:min(end, start + 64)].hex(" "),
            "experimental_hex": modified[start:min(end, start + 64)].hex(" "),
        })
    report = {"samples": summaries, "changed_bytes": len(offsets),
              "changed_ranges_count": len(ranges), "changed_ranges_first_30": differences,
              "device_execution_tested": False}
    (ROOT / "comparison.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
