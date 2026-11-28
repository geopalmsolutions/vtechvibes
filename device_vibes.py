"""Bounded install/check/revert for the owner's Vibes build in the existing app slot."""
import argparse
import json
from pathlib import Path
from build_vibes import validate
from decode_freedraw import ROOT, PACKAGE_NAME, digest
from device_probe import checked_volume, write_new, replace_file, record

EXPECTED_SERIAL=537137172


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','stage','revert'))
    parser.add_argument('build',type=Path)
    parser.add_argument('--drive',type=Path,default=Path('D:/'))
    args=parser.parse_args(); folder=args.build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use research build')
    verified=validate(folder,check_sources=args.action=='stage')
    manifest=json.loads((folder/'build.json').read_text())
    trace=manifest.get('input_trace')
    package=(folder/PACKAGE_NAME).read_bytes(); parent=(folder/'parent.kpa').read_bytes()
    drive,serial=checked_volume(args.drive)
    if serial!=EXPECTED_SERIAL: raise ValueError('Different watch volume')
    target=drive/'VTE_DATA/LL/APPS'/PACKAGE_NAME
    current=target.read_bytes()
    if args.action=='check':
        diagnostic={}
        if trace:
            from input_trace import collect
            diagnostic['input_trace']=collect(folder,drive,manifest)
        record(folder,'observation.json',dict(volume_serial=serial,package_sha256=digest(current),
                vibes_installed=current==package,predecessor_installed=current==parent,**diagnostic))
        return
    if args.action=='stage':
        if digest(current)!=verified['parent_sha256']: raise ValueError('Expected exact working predecessor; preserve changes')
        report=json.loads((folder/'verification.json').read_text())
        from verify_vibes import EXPECTED_GROUPS
        if any(report[key]!=value for key,value in verified.items()) or len(report['passed'])!=EXPECTED_GROUPS:
            raise ValueError('Matching complete ARM/package verification required')
        reader=json.loads((folder/'firmware-reader-verification.json').read_text())
        if reader['package_sha256']!=digest(package) or len(reader['cases'])!=2 or not all(c['passed'] for c in reader['cases']):
            raise ValueError('Matching icon-reader verification required')
        if trace:
            from input_trace import ready_bytes, TRACE_PATH
            from verify_input_trace import EXPECTED_CASES
            diagnostic=json.loads((folder/'input-trace-verification.json').read_text())
            if diagnostic['package_sha256']!=digest(package) or len(diagnostic['passed'])!=EXPECTED_CASES:
                raise ValueError('Matching input recorder verification required')
            trace_target=drive/TRACE_PATH; prepared=ready_bytes(manifest)
            if not trace_target.parent.is_dir(): raise ValueError('Trace directory absent')
            if trace_target.exists() and trace_target.read_bytes()!=prepared:
                raise ValueError('Existing trace file differs; preserve and inspect it')
        backup=folder/'device-before.kpa'
        if backup.exists():
            if backup.read_bytes()!=current: raise ValueError('Backup differs')
        else: write_new(backup,current)
        record(folder,'staging-plan.json',dict(volume_serial=serial,target=str(target),
               before_sha256=digest(current),after_sha256=digest(package),input_trace=trace))
        if trace and not trace_target.exists(): write_new(trace_target,prepared)
        replace_file(target,package)
        record(folder,'staged.json',dict(volume_serial=serial,package_sha256=digest(target.read_bytes()),
               physical_acceptance=False,installed_apps=json.loads((folder/'build.json').read_text())['apps']))
    else:
        plan=json.loads((folder/'staging-plan.json').read_text())
        if plan['volume_serial']!=serial or current not in (parent,package): raise ValueError('Unexpected volume/package')
        if current!=parent: replace_file(target,parent)
        record(folder,'reverted.json',dict(volume_serial=serial,package_sha256=digest(target.read_bytes())))


if __name__=='__main__': main()
