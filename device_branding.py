"""Stage/check/revert only the branding of the owner-accepted Brick Breaker app."""
import argparse
import json
from pathlib import Path
from brand_game import validate, PARENT_SHA256
from build_launcher_icons import validate as validate_icons, PARENT_SHA256 as ICON_PARENT_SHA256
from decode_freedraw import ROOT, PACKAGE_NAME, digest
from device_probe import checked_volume, replace_file, record, write_new

EXPECTED_SERIAL = 537137172


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','check','revert'))
    parser.add_argument('build',type=Path)
    parser.add_argument('--drive',type=Path,default=Path('D:/'))
    args = parser.parse_args()
    folder = args.build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use local research build')
    build = json.loads((folder/'build.json').read_text())
    parent = (folder/'parent.kpa').read_bytes()
    package = (folder/PACKAGE_NAME).read_bytes()
    if build['kind'] == 'brick-breaker-branding':
        verified = validate(parent,package)
        expected_parent = PARENT_SHA256
    elif build['kind'] == 'brick-breaker-launcher-icons':
        verified = validate_icons(parent,package)
        expected_parent = ICON_PARENT_SHA256
    else:
        raise ValueError('Unknown branding build kind')
    if build['package_sha256'] != digest(package):
        raise ValueError('Wrong branding build')
    if json.loads((folder/'verification.json').read_text()) != verified:
        raise ValueError('Verification mismatch')
    drive,serial = checked_volume(args.drive)
    if serial != EXPECTED_SERIAL: raise ValueError('Different watch volume')
    target = drive/'VTE_DATA/LL/APPS'/PACKAGE_NAME
    current = target.read_bytes()
    if args.action == 'check':
        print(json.dumps(dict(volume_serial=serial,package_sha256=digest(current),
                              branded_package_installed=current==package,
                              parent_installed=current==parent),indent=2))
        return
    if args.action == 'stage':
        if digest(current) != expected_parent: raise ValueError('Expected working predecessor; preserve unexpected changes')
        if build['kind'] == 'brick-breaker-launcher-icons':
            reader = json.loads((folder/'firmware-reader-verification.json').read_text())
            if reader['package_sha256'] != digest(package) or len(reader['cases']) != 2 or not all(case['passed'] for case in reader['cases']):
                raise ValueError('Matching firmware icon-reader verification required')
        backup = folder/'device-before.kpa'
        if backup.exists():
            if backup.read_bytes() != current: raise ValueError('Backup differs')
        else: write_new(backup,current)
        record(folder,'staging-plan.json',dict(volume_serial=serial,target=str(target),
                before_sha256=digest(current),after_sha256=digest(package),native_program_unchanged=True))
        replace_file(target,package)
        record(folder,'staged.json',dict(volume_serial=serial,package_sha256=digest(target.read_bytes()),
                physical_launcher_acceptance=False,native_program_unchanged=True))
    else:
        plan = json.loads((folder/'staging-plan.json').read_text())
        if plan['volume_serial'] != serial: raise ValueError('Different staging volume')
        if current not in (parent,package): raise ValueError('Unexpected app; preserve changes')
        if current != parent: replace_file(target,parent)
        record(folder,'reverted.json',dict(volume_serial=serial,package_sha256=digest(target.read_bytes()),
                                           working_predecessor_restored=True))


if __name__ == '__main__': main()
