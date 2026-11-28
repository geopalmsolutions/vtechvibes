"""Replace the dedicated 0x801A launcher icon bank of the named Brick Breaker app.

The predecessor has owner-confirmed naming. Only the two BGRA image bodies change;
program, names, resource descriptors and package identity remain byte-identical.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
from PIL import Image
from decode_freedraw import ROOT, PACKAGE_NAME, DEFAULT_PACKAGE, decode, digest, transform
from brand_game import decode_icon

PARENT_SHA256 = '71668133364773a0498259f6c5caa6ca87af06c749b7a693ca41b79ff1d6a1f9'
BANK_START = 0x1d200
BANK_END = 0x2e400
SLOTS = ((32,32,0x200,0x1000),(128,128,0x1200,0x10000))
RANGES = [(BANK_START+offset,BANK_START+offset+length) for _,_,offset,length in SLOTS]


def unpack_image(data, width, height):
    if (width,height) not in ((32,32),(128,128)) or len(data) != width*height*4:
        raise ValueError('Unexpected BGRA icon dimensions or length')
    tile = min(width,64)
    image = Image.new('RGBA',(width,height))
    pos = 0
    for y in range(0,height,tile):
        for x in range(0,width,tile):
            size = tile*tile*4
            image.paste(Image.frombytes('RGBA',(tile,tile),data[pos:pos+size],'raw','BGRA'),(x,y))
            pos += size
    return image


def pack_image(image):
    width,height = image.size
    if image.mode != 'RGBA' or (width,height) not in ((32,32),(128,128)):
        raise ValueError('Expected a 32 or 128 square RGBA icon')
    tile = min(width,64)
    return b''.join(image.crop((x,y,x+tile,y+tile)).tobytes('raw','BGRA')
                    for y in range(0,height,tile) for x in range(0,width,tile))


def checked_bank(plain):
    bank = plain[BANK_START:BANK_END]
    if len(bank) != 0x11200: raise ValueError('Truncated icon bank')
    for i,expected in enumerate(SLOTS):
        if struct.unpack_from('<HHII',bank,i*12) != expected:
            raise ValueError('Icon resource descriptor changed')
    return bank


def validate(parent, package):
    if digest(parent) != PARENT_SHA256: raise ValueError('Expected named Brick Breaker predecessor')
    original,mask,_ = decode(DEFAULT_PACKAGE.read_bytes())
    if len(parent) != len(package) or parent[:0xa00] != package[:0xa00]:
        raise ValueError('Package size or outer header changed')
    before = transform(parent[0xa00:],mask,0xa00)
    after = transform(package[0xa00:],mask,0xa00)
    original_bank = checked_bank(original)
    before_bank = checked_bank(before)
    after_bank = checked_bank(after)
    if before_bank != original_bank: raise ValueError('Unexpected predecessor icon bank')
    changed = [i for i,(a,b) in enumerate(zip(before,after)) if a != b]
    if not changed or any(not any(start <= i < end for start,end in RANGES) for i in changed):
        raise ValueError('Unexpected changes outside the two icon bodies')
    for i,(width,height,offset,length) in enumerate(SLOTS):
        old = before_bank[offset:offset+length]
        new = after_bank[offset:offset+length]
        for raw in (old,new):
            if pack_image(unpack_image(raw,width,height)) != raw:
                raise ValueError('BGRA tiling roundtrip failed')
        image = unpack_image(new,width,height)
        if image.getchannel('A').getextrema() != ((255,255) if i == 0 else (0,255)):
            raise ValueError('Unexpected alpha values')
        if i == 1 and image.getbbox() != (5,5,81,81):
            raise ValueError('Large icon must preserve original visible bounds')
    return dict(package_sha256=digest(package),parent_sha256=digest(parent),
                program_sha256=digest(after[:0x7ea8]),native_program_unchanged=True,
                english_titles_unchanged=True,outer_header_unchanged=True,
                resource_descriptors_unchanged=True,size_unchanged=True,
                only_two_launcher_icon_bodies_changed=True,changed_plaintext_bytes=len(changed),
                icon_bank='0x801A',encoding='BGRA8888, 64x64 tiles for 128x128 texture')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent_build',type=Path)
    args = parser.parse_args()
    folder = args.parent_build.resolve()
    if not folder.is_relative_to(ROOT/'research'): raise ValueError('Use local research build')
    parent = (folder/PACKAGE_NAME).read_bytes()
    if digest(parent) != PARENT_SHA256: raise ValueError('Wrong predecessor')
    original,mask,_ = decode(DEFAULT_PACKAGE.read_bytes())
    plain = bytearray(transform(parent[0xa00:],mask,0xa00))
    bank = checked_bank(plain)
    original_images=[]
    # Independently relate the reconstructed BGRA artwork to the old RLE images:
    # every visible pixel must match after conversion to the app's RGB555 format.
    for i,(width,height,offset,length) in enumerate(SLOTS):
        image = unpack_image(bank[offset:offset+length],width,height)
        original_images.append(image)
        start,end = ((0x18c44,0x191f8),(0x191f8,0x1a6f8))[i]
        rw,rh,pixels,_ = decode_icon(original[start:end])
        for y in range(rh):
            for x in range(rw):
                r,g,b,a = image.getpixel((x,y))
                if a and ((r>>3)<<10 | (g>>3)<<5 | b>>3) != pixels[y*rw+x]:
                    raise ValueError('Original artwork does not match inferred BGRA tile layout')
    output=ROOT/'research'/('brick-breaker-icons-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    output.mkdir()
    sources={}
    for i,(width,height,offset,length) in enumerate(SLOTS):
        source=ROOT/'assets'/('icon-32.png' if i==0 else 'icon-86.png')
        sources[str(source.relative_to(ROOT))]=digest(source.read_bytes())
        art=Image.open(source).convert('RGBA')
        art.putalpha(255)
        if i==0:
            if art.size != (32,32): raise ValueError('Unexpected small artwork size')
            image=art
        else:
            if art.size != (86,86): raise ValueError('Unexpected large artwork size')
            image=Image.new('RGBA',(128,128),(255,255,255,0))
            image.paste(art.resize((76,76),Image.Resampling.NEAREST),(5,5))
        encoded=pack_image(image)
        if len(encoded) != length: raise ValueError('Icon changed slot length')
        plain[BANK_START+offset:BANK_START+offset+length]=encoded
        decoded=unpack_image(encoded,width,height)
        if decoded.tobytes() != image.tobytes(): raise ValueError('Pixel mismatch')
        decoded.save(output/f'launcher-{width}.png')
        preview=Image.new('RGBA',decoded.size,(48,48,48,255))
        preview.alpha_composite(decoded)
        preview.convert('RGB').resize((width*3,height*3),Image.Resampling.NEAREST).save(output/f'launcher-{width}-preview.png')
    package=parent[:0xa00]+transform(plain,mask,0xa00)
    report=validate(parent,package)
    (output/PACKAGE_NAME).write_bytes(package)
    (output/'parent.kpa').write_bytes(parent)
    build=dict(kind='brick-breaker-launcher-icons',title='Brick Breaker',
               parent_build=str(folder),parent_sha256=PARENT_SHA256,package_sha256=digest(package),
               sources=sources,changed_payload_ranges=RANGES,physical_icon_acceptance=False)
    for name,value in (('build.json',build),('verification.json',report)):
        (output/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(output=str(output),**report),indent=2))


if __name__=='__main__': main()
