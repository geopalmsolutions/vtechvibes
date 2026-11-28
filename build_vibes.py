"""Build Vibes and brand the existing owner's package slot. Local output only."""
import json
import argparse
import secrets
import struct
from PIL import Image
from build_game import build
from decode_freedraw import ROOT, DEFAULT_PACKAGE, PACKAGE_NAME, decode, transform, digest
from brand_game import TEXT_SLOTS, strings
from build_launcher_icons import BANK_START, SLOTS, RANGES, checked_bank, pack_image, unpack_image

PARENT_SHA256 = 'cc79e1338f28e8906becdecfeede1d87aa9e72b2e8aae3f4232064a7e7eaec2b'
PARENT_BUILD = ROOT/'research/vibes-20261128T160949Z'
APPROVED_PARENTS = {PARENT_SHA256, '409eead8ea336222e36ba5c76ff3713b631ba8a2961d65cdef6e00191d6bc070',
                    '2316a1baee4f2d0ba8876107c08e75191ca740e4a3703a01b48e0fedea095e19',
                    '692e2f3f8e8955f6902f27e6d43aecfd4483190e01f179f6dd21c95a45514fc2',
                    '82aa6d568261499aa2d917787cd4845d623cc996ffa0904b32f894b8edc0bd78',
                    'a71565be5675cc7fa377af71a64e5955353806b8f22784b9355489b8ecfd5d2a',
                    '42cfb0d3033000148fee97a2e164a20244403c3fd09db8dcebb1c5632c79e043',
                    '57c3c15a6f92afc850a40c6ae3dd3c1b20c30ea6772fcdfd8a9b6dcfe2bb7a3a'}
SOURCES = ('watch.c','game.c','game2048.c','bitfall.c','ui.c','apps.c','vibes.c')
TOOLS = ('build_game.py','build_vibes.py','verify_game.py','verify_vibes.py',
         'verify_launcher_icons.py','verify_2048.py','verify_touch_firmware.py','device_vibes.py','assets/vibes-icon.json',
         'decode_freedraw.py','brand_game.py','build_launcher_icons.py','device_probe.py','build_probe.py',
         'input_trace.py','verify_input_trace.py','verify_release_input.py','fixtures/2048-touch-20261127.json',
         'verify_bitfall.py','verify_continuous_touch.py')


def icons():
    spec=json.loads((ROOT/'assets/vibes-icon.json').read_text())
    rows=spec['pixels']
    if len(rows)!=16 or any(len(row)!=16 for row in rows): raise ValueError('Expected 16x16 icon')
    image=Image.new('RGBA',(16,16))
    image.putdata([tuple(spec['palette'][pixel]) for row in rows for pixel in row])
    small=image.resize((32,32),Image.Resampling.NEAREST)
    large=Image.new('RGBA',(128,128),(255,255,255,0))
    large.paste(image.resize((76,76),Image.Resampling.NEAREST),(5,5))
    return small,large


def title(block):
    values=strings(block)
    if values[0] not in (b'Brick Breaker',b'Vibes'): raise ValueError('Unexpected predecessor title')
    values[0]=b'Vibes'
    body=b''; offsets=[]
    for value in values:
        offsets.append(28+len(body)); body+=value+b'\0'
    result=struct.pack('<14H',*offsets)+body
    if len(result)>512: raise ValueError('Title bank overflow')
    return result.ljust(512,b'\xff')


def validate(folder, check_sources=True):
    manifest=json.loads((folder/'build.json').read_text())
    package=(folder/PACKAGE_NAME).read_bytes()
    parent=(folder/'parent.kpa').read_bytes()
    code=(folder/'program.bin').read_bytes()
    if (manifest['kind']!='vibes' or digest(parent) not in APPROVED_PARENTS
            or manifest['parent_sha256']!=digest(parent)): raise ValueError('Unexpected Vibes predecessor')
    if digest(package)!=manifest['package_sha256'] or digest(code)!=manifest['program_sha256']:
        raise ValueError('Build hash mismatch')
    if manifest.get('input_trace'):
        from input_trace import ready_bytes
        if (folder/'trace-ready.bin').read_bytes()!=ready_bytes(manifest): raise ValueError('Trace preparation mismatch')
    if len(package)!=len(parent) or package[:0xa10]!=parent[:0xa10]: raise ValueError('Package header or size changed')
    _,mask,_=decode(DEFAULT_PACKAGE.read_bytes())
    before=transform(parent[0xa00:],mask,0xa00)
    after=transform(package[0xa00:],mask,0xa00)
    if after[:0x7ea8]!=code: raise ValueError('Program and package differ')
    allowed=[(16,0x7ea8), *RANGES, *((s,s+512) for s in TEXT_SLOTS)]
    if any(a!=b and not any(start<=i<end for start,end in allowed)
           for i,(a,b) in enumerate(zip(before,after))): raise ValueError('Unexpected resource change')
    for start in TEXT_SLOTS:
        if after[start:start+512]!=title(before[start:start+512]): raise ValueError('Title mismatch')
    checked_bank(before); bank=checked_bank(after)
    for expected,(w,h,offset,length) in zip(icons(),SLOTS):
        raw=bank[offset:offset+length]
        if raw!=pack_image(expected) or pack_image(unpack_image(raw,w,h))!=raw:
            raise ValueError('Icon mismatch')
    if check_sources:
        for name,expected in manifest['sources'].items():
            if digest((ROOT/name).read_bytes())!=expected: raise ValueError('Source changed: '+name)
    return dict(package_sha256=digest(package),program_sha256=digest(code),
                parent_sha256=digest(parent),title='Vibes',icons=2,unrelated_resources_preserved=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-trace',action='store_true',help='Temporary one-use 2048 input recorder')
    args=parser.parse_args()
    parent=(PARENT_BUILD/PACKAGE_NAME).read_bytes()
    if digest(parent)!=PARENT_SHA256: raise ValueError('Predecessor mismatch')
    trace=None; extra_apis={'touch_config_get':0x2ca0,'touch_config_set':0x2c90}
    headers={}; defines=('VIBES',); sources=SOURCES
    if args.input_trace:
        from input_trace import TRACE_APIS, TRACE_PATH, ready_bytes
        token=b'VIBES INPUT TRACE PENDING V1'.ljust(32,b'\0')+secrets.token_hex(16).encode('ascii')
        trace=dict(token_hex=token.hex(),path=TRACE_PATH,bytes=8192,capacity=505)
        extra_apis.update(TRACE_APIS); sources+=('input_trace.c',); defines+=('INPUT_TRACE',)
        headers['trace_token.h']='static const uint8_t trace_token[64]={'+','.join(str(v) for v in token)+'};\n'
    output=build('vibes',sources,defines,extra_apis,headers)
    _,mask,_=decode(DEFAULT_PACKAGE.read_bytes())
    plain=bytearray(transform(parent[0xa00:],mask,0xa00))
    plain[:0x7ea8]=(output/'program.bin').read_bytes()
    for start in TEXT_SLOTS: plain[start:start+512]=title(plain[start:start+512])
    checked_bank(plain)
    for index,(icon,(_,_,offset,length)) in enumerate(zip(icons(),SLOTS)):
        plain[BANK_START+offset:BANK_START+offset+length]=pack_image(icon)
        icon.save(output/f'vibes-icon-{index}.png')
    package=parent[:0xa00]+transform(plain,mask,0xa00)
    (output/PACKAGE_NAME).write_bytes(package)
    (output/'parent.kpa').write_bytes(parent)
    manifest=json.loads((output/'build.json').read_text())
    manifest.update(package_sha256=digest(package),parent_sha256=digest(parent),
                    apps=['brick-breaker','2048','bitfall'],limits='Bundled app launcher in FreeDraw identity; BITFALL physical acceptance pending')
    if trace:
        manifest['input_trace']=trace
        (output/'trace-ready.bin').write_bytes(ready_bytes(manifest))
    manifest['sources'].update({name:digest((ROOT/name).read_bytes()) for name in TOOLS})
    (output/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')
    report=validate(output)
    (output/'package-verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(output=str(output),program_used_bytes=manifest['program_used_bytes'],**report),indent=2))


if __name__=='__main__': main()
