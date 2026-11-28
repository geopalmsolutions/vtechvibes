"""Stage/check/restore the bounded marker probe on the owner's DX3 USB volume.

Stage replaces only the backed-up FreeDraw package and adds one 64-byte marker.
It neither flashes firmware nor edits save files. Check records evidence only.
Restore accepts only the known probe or original package; unrelated changes stop it.
"""
import argparse
import ctypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from decode_freedraw import ROOT, PACKAGE_NAME, BASELINE_SHA256, digest


def checked_volume(drive):
    drive = drive.resolve()
    if drive != Path(drive.anchor) or len(drive.anchor) != 3:
        raise ValueError("Supply a local volume root, for example D:/")
    label = ctypes.create_unicode_buffer(261)
    serial = ctypes.c_ulong()
    if not ctypes.windll.kernel32.GetVolumeInformationW(str(drive), label, len(label),
            ctypes.byref(serial), None, None, None, 0):
        raise OSError("Cannot read volume identity; reconnect the watch")
    if label.value != "VTech 5490" or ctypes.windll.kernel32.GetDriveTypeW(str(drive)) != 2:
        raise ValueError("Expected the removable VTech 5490 volume")
    return drive, serial.value


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise OSError(f"Read-back mismatch: {path}")


def replace_file(path, data):
    temporary = path.with_name(path.name + ".dx3-probe-tmp")
    write_new(temporary, data)
    os.replace(temporary, path)
    if path.read_bytes() != data:
        raise OSError(f"Package read-back mismatch: {path}")


def record(folder, name, value):
    value["observed_at_utc"] = datetime.now(timezone.utc).isoformat()
    destination = folder / name
    destination.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(value, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("stage", "check", "restore"))
    parser.add_argument("build", type=Path)
    parser.add_argument("--drive", type=Path, default=Path("D:/"))
    args = parser.parse_args()
    folder = args.build.resolve()
    if not folder.is_relative_to(ROOT / "research"):
        raise ValueError("Use a probe build inside this project's research directory")
    report = json.loads((folder / "build.json").read_text(encoding="utf-8"))
    package = (folder / PACKAGE_NAME).read_bytes()
    if digest(package) != report["package_sha256"] or report["baseline_sha256"] != BASELINE_SHA256:
        raise ValueError("Probe build hash mismatch")
    pending = bytes.fromhex(report["pending_marker_hex"])
    executed = bytes.fromhex(report["executed_marker_hex"])
    if len(pending) != 64 or len(executed) != 64 or pending[32:] != executed[32:]:
        raise ValueError("Invalid marker manifest")
    drive, serial = checked_volume(args.drive)
    target = drive / "VTE_DATA" / "LL" / "APPS" / PACKAGE_NAME
    marker = drive / "DOWNLOAD" / "DX3PROBE.TXT"
    if not target.is_file() or not marker.parent.is_dir():
        raise ValueError("Expected FreeDraw and DOWNLOAD directories are absent")
    current = target.read_bytes()
    current_hash = digest(current)
    backup = folder / "original.kpa"
    if args.action == "stage":
        verified = json.loads((folder / "verification.json").read_text(encoding="utf-8"))
        if (verified["package_sha256"] != digest(package) or len(verified["cases"]) != 19
                or not all(case["passed"] for case in verified["cases"])):
            raise ValueError("Probe verification is absent or does not match")
        if current_hash != BASELINE_SHA256:
            raise ValueError("Watch FreeDraw differs from the known original; do not overwrite")
        if marker.exists():
            raise ValueError("Test marker already exists; preserve it and inspect before staging")
        if backup.exists():
            if digest(backup.read_bytes()) != BASELINE_SHA256:
                raise ValueError("Existing original backup differs")
        else:
            write_new(backup, current)
        record(folder, "staging-plan.json", {"volume_serial": serial,
               "package_target": str(target), "marker_target": str(marker),
               "original_sha256": current_hash, "probe_sha256": digest(package)})
        write_new(marker, pending)
        replace_file(target, package)
        record(folder, "staged.json", {"volume_serial": serial,
               "package_sha256": digest(target.read_bytes()), "marker_matches_pending": marker.read_bytes() == pending,
               "device_execution_confirmed": False})
    elif args.action == "check":
        actual = marker.read_bytes() if marker.exists() else None
        outcome = "executed" if actual == executed else "pending" if actual == pending else "absent" if actual is None else "unexpected"
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        record(folder, "observation-" + stamp + ".json", {"volume_serial": serial,
               "package_sha256": current_hash, "probe_still_installed": current_hash == digest(package),
               "marker_state": outcome, "marker_hex": actual.hex() if actual is not None else None,
               "native_execution_marker_confirmed": outcome == "executed",
               "limit": "Marker is filesystem evidence; physical launch/menu behavior requires owner observation"})
    else:
        original = backup.read_bytes()
        if digest(original) != BASELINE_SHA256:
            raise ValueError("Original backup hash mismatch")
        if current_hash not in (BASELINE_SHA256, digest(package)):
            raise ValueError("Watch package changed since staging; preserve and inspect before restoring")
        plan = json.loads((folder / "staging-plan.json").read_text(encoding="utf-8"))
        if plan["volume_serial"] != serial:
            raise ValueError("Volume serial changed; review before restoring")
        if current_hash != BASELINE_SHA256:
            replace_file(target, original)
        removed = False
        if marker.exists():
            actual = marker.read_bytes()
            if len(actual) == 64 and actual[32:] == pending[32:]:
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                record(folder, "marker-before-restore-" + stamp + ".json", {"marker_hex": actual.hex(),
                       "native_execution_marker_confirmed": actual == executed})
                marker.unlink()
                removed = True
        record(folder, "restored.json", {"volume_serial": serial,
               "package_sha256": digest(target.read_bytes()), "marker_removed": removed,
               "official_package_restored": target.read_bytes() == original})


if __name__ == "__main__":
    main()
