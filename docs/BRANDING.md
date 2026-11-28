# Brick Breaker launcher branding

Vibes now reuses the name and true-icon formats documented here. See [VIBES.md](VIBES.md)
for the latest package and acceptance state.

## Pre-Vibes state: name accepted, corrected icon bank installed

The owner clarified that the first patch changed the displayed name to Brick Breaker
while the icon stayed Free Draw. That disproves the earlier suggestion that the
system's built-in labels necessarily override the package's name.

Corrected build: `research/brick-breaker-icons-20261127T041258Z/`.
SHA-256: `57c3c15a6f92afc850a40c6ae3dd3c1b20c30ea6772fcdfd8a9b6dcfe2bb7a3a`.
Installed and read-back verified on 2026-11-26. Owner visual acceptance is pending.
Its predecessor is the first branding package below, backed up as both `parent.kpa`
and the device's actual `device-before.kpa`. The name and native code are unchanged.

The dedicated icon bank 0x801A starts at decoded payload 0x1D200 and is 0x11200 bytes.
It has two twelve-byte `<HHII>` descriptors (width, height, relative offset, length):

| Index | Dimensions | Bank-relative data offset | Byte length |
| --- | --- | --- | --- |
| 0 | 32x32 | 0x200 | 0x1000 |
| 1 | 128x128 | 0x1200 | 0x10000 |

Pixels are BGRA8888. The large texture uses four 64x64 tiles in row-major order.
Its visible artwork occupies (5,5) through (81,81), exclusive, inside the padded
texture; the replacement preserves those bounds and the transparent padding.
The small icon uses all 32x32 pixels. Reconstructed original opaque pixels match
the old app RLE artwork exactly after RGB555 conversion (5,744 pixels in the large
image). Both original and replacement BGRA textures round-trip byte-identically.

`build_launcher_icons.py` enforces the predecessor hash and permits changes only
at payload [0x1D400,0x1E400) and [0x1E400,0x2E400). Resource descriptors, all other
resources, code, package identity and file length remain identical. It also checks
alpha, visible bounds and exact pixel packing, and produces decoded previews.

Reference firmware reader at file 0x197950 selects 0x801A and reads a twelve-byte
descriptor; reader at 0x197A00 seeks to its data and reads its declared size. The
rendering wrapper at 0x196CEC calls these readers. `verify_launcher_icons.py` executes
the actual ARM descriptor/data-reader functions with simulated bank resolution and
file I/O. Both indices return the exact generated image bodies. This establishes
format/read compatibility in the reference, not final on-watch GPU/menu appearance.

```powershell
.\.venv\Scripts\python.exe build_launcher_icons.py research\brick-breaker-branding-20261127T033757Z
.\.venv\Scripts\python.exe verify_launcher_icons.py research\brick-breaker-icons-20261127T041258Z
.\.venv\Scripts\python.exe device_branding.py check research\brick-breaker-icons-20261127T041258Z --drive D:/
```

Rollback chain (only when requested):

```powershell
# Return to the accepted name with the old visible icon.
.\.venv\Scripts\python.exe device_branding.py revert research\brick-breaker-icons-20261127T041258Z --drive D:/
# Return to the initial Brick Breaker package using Free Draw branding.
.\.venv\Scripts\python.exe device_branding.py revert research\brick-breaker-branding-20261127T033757Z --drive D:/
# Restore official FreeDraw.
.\.venv\Scripts\python.exe device_game.py restore research\brick-breaker-20261127T030748Z --drive D:/
```

## First branding patch and its limitation

The owner accepted gameplay on 2026-11-26 and requested replacing the Free Draw
name and icon. Candidate: `research/brick-breaker-branding-20261127T033757Z/`.
Package SHA-256:
`71668133364773a0498259f6c5caa6ca87af06c749b7a693ca41b79ff1d6a1f9`.
Installed and read-back verified on 2026-11-26 after the watch reappeared as D:,
volume serial 537137172. The exact predecessor was preserved as `device-before.kpa`.
`staged.json` records the write. The owner subsequently reported the icon did not
seem to change. A fresh device read still matches the installed candidate hash.
The owner subsequently confirmed the label did change. This first patch achieved
the name change only. See the corrected icon-bank implementation above.

The images below were identified visually inside the app, but their use by the
system launcher was never established. Calling them launcher icons was an
unverified inference. The separate BGRA icon bank explains why these particular
RLE edits did not change the visible menu icon. The fixed-ID catalog is separate
from the editable package name and icon resources.

`brand_game.py` accepts only the exact owner-accepted game package (SHA-256
`5116d7ef2a6e28ccf1bf11244c8dc96df803189ed46af8b051650a1323bc34c1`).
It changes four decoded payload ranges:

| Resource | Payload range | Change |
| --- | --- | --- |
| Small icon, image 18 | 0x18C44 to 0x191F8, exclusive | 32x32 brick/paddle artwork |
| Large icon, image 19 | 0x191F8 to 0x1A6F8, exclusive | 86x86 brick/paddle artwork |
| First English bank | 0x1C600 to 0x1C800, exclusive | First string becomes Brick Breaker |
| Second English bank | 0x1C800 to 0x1CA00, exclusive | First string becomes Brick Breaker |

Text banks retain all other strings, rebuilding their fourteen 16-bit offsets.
Other languages retain their original labels. Image dimensions are little-endian
16-bit words; pixels are big-endian RGB555, with bit 15 signaling a following
one-byte repetition count. The encoder keeps runs within rows and checks decoding
returns every intended pixel. The source image uses a fixed six-color conversion
without dithering, avoiding the observed green transparency color 0x03E0.

The new images use 498/1,840 bytes within 1,460/5,376-byte slots. Decoded previews
were inspected at both sizes. The package retains its 192,000-byte size, original
header/ID, resource addresses, and exact 32,424-byte initialized program region
(SHA-256 `424d2d9b878c953e63a005b3fc9e1076a545ead1bdd1c4d8598f9a5fca2151fa`).
The parent passed 15 ARM check groups; those game tests were not rerun for the
unchanged program. The branding validator independently enforces its four ranges,
text integrity, image bounds, and parent hash, and runs again before device writes.

```powershell
.\.venv\Scripts\python.exe brand_game.py research\brick-breaker-20261127T030748Z
.\.venv\Scripts\python.exe device_branding.py check research\brick-breaker-branding-20261127T033757Z --drive D:/
.\.venv\Scripts\python.exe device_branding.py stage research\brick-breaker-branding-20261127T033757Z --drive D:/
```

Rediscover the drive. Stage requires volume label/type, serial 537137172, and the
exact working predecessor. It backs up the actual device file as `device-before.kpa`,
replaces only the app package, and verifies read-back. Device writes need sandbox
escalation. Eject/unplug, inspect the launcher name/icon, and open the game; owner
confirmation establishes launcher acceptance. Do not infer it from file checks.

To undo branding, run `device_branding.py revert` with this candidate folder.
That restores the accepted game under the original Free Draw branding. Then
`device_game.py restore research\brick-breaker-20261127T030748Z` can restore the
official FreeDraw app if requested. Both refuse unrelated changed app bytes.

Artwork source, exact-size previews, and generation prompt are in `assets/`.
Packages, decoded vendor assets, and device backups remain private and ignored.
