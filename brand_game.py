"""Brand the owner-accepted Brick Breaker package, changing only four resources.

Vendor-derived output remains in ignored research/. Native code is byte-identical.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
from PIL import Image
from decode_freedraw import ROOT, PACKAGE_NAME, DEFAULT_PACKAGE, digest, decode, transform

PARENT_SHA256 = '5116d7ef2a6e28ccf1bf11244c8dc96df803189ed46af8b051650a1323bc34c1'
TITLE = b'Brick Breaker'
ICON_SLOTS = ((0x18c44, 0x191f8, 32), (0x191f8, 0x1a6f8, 86))
TEXT_SLOTS = (0x1c600, 0x1c800)
ALLOWED = [(start, end) for start, end, _ in ICON_SLOTS] + [(start, start+512) for start in TEXT_SLOTS]


def decode_icon(data):
    width, height = struct.unpack_from('<HH', data)
    if not 0 < width <= 128 or not 0 < height <= 128:
        raise ValueError('Unexpected image dimensions')
    pixels = []
    pos = 4
    while len(pixels) < width*height:
        if pos+2 > len(data): raise ValueError('Truncated pixel')
        value = int.from_bytes(data[pos:pos+2], 'big')
        pos += 2
        count = 1
        if value & 0x8000:
            if pos >= len(data): raise ValueError('Truncated run')
            count = data[pos]
            pos += 1
            if not count: raise ValueError('Empty run')
        pixels.extend([value & 0x7fff]*count)
        if len(pixels) > width*height: raise ValueError('Run exceeds image')
    return width, height, pixels, pos


def encode_icon(width, height, pixels):
    data = bytearray(struct.pack('<HH', width, height))
    # Keep each run within its row, matching the original resources.
    for row in range(height):
        pos = row*width
        end = pos+width
        while pos < end:
            value = pixels[pos]
            count = 1
            while pos+count < end and count < 255 and pixels[pos+count] == value:
                count += 1
            if count == 1: data.extend(value.to_bytes(2, 'big'))
            else: data.extend((value | 0x8000).to_bytes(2, 'big') + bytes([count]))
            pos += count
    return bytes(data)


def strings(block):
    offsets = struct.unpack_from('<14H', block)
    if offsets[0] != 28 or list(offsets) != sorted(set(offsets)):
        raise ValueError('Unexpected text offset table')
    result = []
    for offset in offsets:
        end = block.index(0, offset)
        result.append(block[offset:end])
    return result


def renamed_block(block):
    values = strings(block)
    if values[0] != b'Free Draw': raise ValueError('Unexpected original title')
    values[0] = TITLE
    offsets = []
    body = b''
    for value in values:
        offsets.append(28+len(body))
        body += value+b'\0'
    result = struct.pack('<14H', *offsets)+body
    if len(result) > 512: raise ValueError('Title does not fit resource')
    result = result.ljust(512, b'\xff')
    assert strings(result) == values
    return result


def validate(parent, package):
    if digest(parent) != PARENT_SHA256: raise ValueError('Expected owner-accepted game')
    _, mask, _ = decode(DEFAULT_PACKAGE.read_bytes())
    before = transform(parent[0xa00:], mask, 0xa00)
    after = transform(package[0xa00:], mask, 0xa00)
    if len(parent) != len(package) or parent[:0xa00] != package[:0xa00]:
        raise ValueError('Package size or outer header changed')
    changes = [i for i, (a, b) in enumerate(zip(before, after)) if a != b]
    if not changes or any(not any(start <= i < end for start, end in ALLOWED) for i in changes):
        raise ValueError('Unexpected change outside branding resources')
    if before[:0x7ea8] != after[:0x7ea8]: raise ValueError('Native program changed')
    for start in TEXT_SLOTS:
        old = strings(before[start:start+512])
        new = strings(after[start:start+512])
        if new != [TITLE]+old[1:]: raise ValueError('Text resource mismatch')
    for start, end, size in ICON_SLOTS:
        w, h, pixels, used = decode_icon(after[start:end])
        if (w, h) != (size, size) or used > end-start: raise ValueError('Bad icon')
        if 0x03e0 in pixels: raise ValueError('Icon accidentally uses transparency key')
    if parent[:0xa00]+transform(before, mask, 0xa00) != parent:
        raise ValueError('Parent encoding roundtrip failed')
    return dict(package_sha256=digest(package), parent_sha256=digest(parent),
                program_sha256=digest(after[:0x7ea8]), native_program_unchanged=True,
                outer_header_unchanged=True, size_unchanged=True,
                only_four_branding_resources_changed=True, changed_plaintext_bytes=len(changes),
                english_titles=2, icons=[32,86])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent_build', type=Path)
    args = parser.parse_args()
    parent_folder = args.parent_build.resolve()
    if not parent_folder.is_relative_to(ROOT/'research'): raise ValueError('Use local research build')
    parent = (parent_folder/PACKAGE_NAME).read_bytes()
    if digest(parent) != PARENT_SHA256: raise ValueError('Unexpected parent game')
    verified = json.loads((parent_folder/'verification.json').read_text())
    if verified['package_sha256'] != PARENT_SHA256 or len(verified['passed']) != 15:
        raise ValueError('Expected verified parent build')
    _, mask, _ = decode(DEFAULT_PACKAGE.read_bytes())
    plain = bytearray(transform(parent[0xa00:], mask, 0xa00))
    output = ROOT/'research'/('brick-breaker-branding-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    output.mkdir()
    source = ROOT/'assets/brick-breaker-source.png'
    palette = Image.new('P', (1, 1))
    colors = [(0,0,24),(0,240,255),(255,64,80),(255,216,0),(112,240,32),(255,255,255)]
    palette.putpalette([component for color in colors+[colors[0]]*(256-len(colors)) for component in color])
    art = Image.open(source).convert('RGB').quantize(palette=palette, dither=Image.Dither.NONE).convert('RGB')
    icon_reports = []
    for start, end, size in ICON_SLOTS:
        w, h, _, _ = decode_icon(plain[start:end])
        if (w,h) != (size,size): raise ValueError('Original icon size changed')
        icon = art.resize((size,size), Image.Resampling.NEAREST)
        pixels = [(r>>3)<<10 | (g>>3)<<5 | (b>>3) for r,g,b in icon.getdata()]
        encoded = encode_icon(size,size,pixels)
        if len(encoded) > end-start: raise ValueError('New icon exceeds existing slot')
        if decode_icon(encoded)[:3] != (size,size,pixels): raise ValueError('Icon roundtrip failed')
        plain[start:end] = encoded.ljust(end-start,b'\0')
        # Preview the exact 15-bit pixels decoded from the watch asset.
        preview = Image.new('RGB',(size,size))
        preview.putdata([((v>>10&31)*255//31,(v>>5&31)*255//31,(v&31)*255//31) for v in pixels])
        preview.save(output/f'icon-{size}.png')
        preview.resize((size*4,size*4),Image.Resampling.NEAREST).save(output/f'icon-{size}-preview.png')
        icon_reports.append(dict(size=size,encoded_length=len(encoded),slot_length=end-start))
    for start in TEXT_SLOTS: plain[start:start+512] = renamed_block(plain[start:start+512])
    package = parent[:0xa00]+transform(plain,mask,0xa00)
    verification = validate(parent, package)
    (output/PACKAGE_NAME).write_bytes(package)
    (output/'parent.kpa').write_bytes(parent)
    build = dict(kind='brick-breaker-branding',title=TITLE.decode(),parent_build=str(parent_folder),
                 parent_sha256=PARENT_SHA256,package_sha256=digest(package),
                 artwork_sha256=digest(source.read_bytes()),icons=icon_reports,
                 changed_payload_ranges=ALLOWED,physical_launcher_acceptance=False)
    for name, obj in (('build.json',build),('verification.json',verification)):
        (output/name).write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(output=str(output),**verification,icon_encoding=icon_reports),indent=2))


if __name__ == '__main__': main()
