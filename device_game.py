"""Stage/check/restore the verified Brick Breaker package in FreeDraw's slot.

Only the exact package path is changed. Drawings, saves, firmware and other apps
are untouched. Physical display/input acceptance is recorded separately.
"""
import argparse
import json
from pathlib import Path
from decode_freedraw import ROOT, PACKAGE_NAME, BASELINE_SHA256, digest
from device_probe import checked_volume, write_new, replace_file, record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("stage","check","restore"))
    parser.add_argument("build",type=Path)
    parser.add_argument("--drive",type=Path,default=Path("D:/"))
    args=parser.parse_args()
    folder=args.build.resolve()
    if not folder.is_relative_to(ROOT/"research"): raise ValueError("Use a local research build")
    build=json.loads((folder/"build.json").read_text())
    package=(folder/PACKAGE_NAME).read_bytes()
    if build["kind"] != "brick-breaker" or digest(package) != build["package_sha256"]:
        raise ValueError("Game build mismatch")
    if build["baseline_sha256"] != BASELINE_SHA256: raise ValueError("Unexpected baseline")
    drive,serial=checked_volume(args.drive)
    target=drive/"VTE_DATA/LL/APPS"/PACKAGE_NAME
    current=target.read_bytes()
    backup=folder/"original.kpa"
    if args.action == "stage":
        verified=json.loads((folder/"verification.json").read_text())
        if verified["package_sha256"] != digest(package) or len(verified["passed"]) != 15:
            raise ValueError("Matching ARM verification required")
        for name,expected in build["sources"].items():
            source=(ROOT/name).resolve()
            if not source.is_relative_to(ROOT/"game") or digest(source.read_bytes()) != expected:
                raise ValueError("Source changed after build; rebuild and verify")
        if digest(current) != BASELINE_SHA256: raise ValueError("Expected original FreeDraw; preserve current changes")
        if backup.exists():
            if digest(backup.read_bytes()) != BASELINE_SHA256: raise ValueError("Original backup differs")
        else: write_new(backup,current)
        record(folder,"staging-plan.json",{"volume_serial":serial,"target":str(target),
               "original_sha256":BASELINE_SHA256,"game_sha256":digest(package)})
        replace_file(target,package)
        record(folder,"staged.json",{"volume_serial":serial,"package_sha256":digest(target.read_bytes()),
               "installed_in_freedraw_slot":True,"physical_game_acceptance":False})
    elif args.action == "restore":
        plan=json.loads((folder/"staging-plan.json").read_text())
        if serial != plan["volume_serial"]: raise ValueError("Different volume; review before restore")
        original=backup.read_bytes()
        if digest(original) != BASELINE_SHA256: raise ValueError("Original backup hash mismatch")
        if digest(current) not in (BASELINE_SHA256,digest(package)):
            raise ValueError("App changed since staging; preserve and review")
        if current != original: replace_file(target,original)
        record(folder,"restored.json",{"volume_serial":serial,"package_sha256":digest(target.read_bytes()),
               "official_package_restored":target.read_bytes()==original})
    else:
        print(json.dumps({"volume_serial":serial,"package_sha256":digest(current),
              "game_installed":current==package,"original_installed":digest(current)==BASELINE_SHA256,
              "limit":"USB file observation only; physical game behavior requires owner report"},indent=2))


if __name__ == "__main__": main()
