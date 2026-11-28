# VTech DX3 development context

Repository identity: `geopalmsolutions/vtechvibes`. The development checkout and
Git root remain `C:\dev\vtech-dx3`; do not create a second copy of private inputs.
The public repository includes source, original artwork and text fixtures only.
See `docs/BUILDING.md` for fresh-clone source checks and private full-build inputs.

This project investigates running owner-written apps and games on a VTech
KidiZoom Smartwatch DX3 (USB label `VTech 5490`). It currently owns local analysis
tools and the native Vibes launcher, with Brick Breaker, 2048 and BITFALL as bundled apps.
A marker probe has confirmed native code
execution on the owner's watch. The owner confirmed Brick Breaker works well on
2026-11-26. The owner confirmed the first branding patch changed the name, but not
the icon. The corrected icon patch was superseded by Vibes, installed on 2026-11-26.
The owner confirms Vibes menu taps and Brick Breaker paddle sliding work. The
physical recorder in `research/vibes-20261127T061226Z/` captured why 2048 swiping
failed: press/release endpoints arrive without intermediate moves/native swipes,
and release coordinates were discarded. Capture SHA starts `97d03713`; eight
events, no drops. `fixtures/2048-touch-20261127.json` preserves those event words.
The accepted two-app predecessor is `research/vibes-20261127T063352Z/`;
all 34 verification groups and device read-back passed. It completes a
gesture on release, deduplicates earlier moves, and omits the recorder. Check its
`staged.json` and latest observation before relying on installation. The captured
sequence fails on the old ARM binary and succeeds on the correction. On 2026-11-27,
the owner confirmed: "Yes, swipes move the tiles now". Physical swipe movement is
accepted; this does not establish every game rule or icon appearance. See the
build's `physical-acceptance.json`. The recorder is no longer the intended build.
See `docs/VIBES.md` for evidence. Vibes has a compiled app registry, menu, and Home-to-menu
pause/resume behavior. See `docs/VIBES.md` for its build and installation evidence.
Do not call file read-back successful visual acceptance.
See `docs/LAUNCHER.md` for the reference firmware's fixed catalog and current limits.
`docs/BITFALL.md` owns the native simple watch port installed on 2026-11-28:
one geometric falling-block game without Binary/Math/Words modes. The owner requires
continuous horizontal finger following each frame. The host temporarily enables
raw movement through signature-guarded touch-region APIs and restores the previous
configuration on Home/exit. The owner confirmed continuous dragging on the first
BITFALL build (`research/vibes-20261128T155110Z/`). The centered full-height 6x12
board and left score have owner acceptance on `research/vibes-20261128T160949Z/`.
That build's absolute positioning incorrectly moved pieces during vertical
swipes. The correction anchors each touch at the current column, slides
relatively each frame, and locks each contact to one axis. Up/down gestures
rotate/drop without using their horizontal screen position; lift between axes.
Current installed build: `research/vibes-20261128T173623Z/`, package SHA-256
`15f81720058f051a9aae29df8a6508d88a9de0ce2b4e45789fb2b13dfaf74431`.
All 47 groups passed; stage and independent read-back matched serial 537137172.
The previous layout build is preserved as `parent.kpa` and `device-before.kpa`.
On 2026-11-28 the owner accepted the relative-control correction: "thats good."
See this build's separate `physical-acceptance.json`; this does not qualify all
rules, timing, pause/resume or visible system icons. The predecessor's
`physical-acceptance.json` and `physical-control-report.json` preserve owner
reports separately from its synthetic `relative-control-reproduction.json`.
Reobserve the connected device before further writes; do not infer physical
acceptance from these installation or simulation records.

## Read first

- `README.md`: operation and present stage.
- `docs/BUILDING.md`: public source boundary, tooling and exact private inputs.
- `docs/ARCHITECTURE.md`: evidence boundaries and acceptance milestones.
- `docs/DEVLOG.md`: dated history; observations must be refreshed before device work.

## Files and ownership

Python scripts in this root are project source. `backups/` contains private,
immutable file snapshots and hash manifests. `research/` contains local vendor
and community samples plus generated analysis; do not commit these binaries,
personal media, accounts, or caches. `.venv/` is disposable tooling.

The user owns the physical device and confirms touchscreen/launch behavior.
Learning Lodge and VTech own their software and package formats. AXIOM owns this
local research workspace. There are no Praxis, Servo, Envoy or hosting dependencies.

## Commands and checks

- `python scripts/check_source.py`: public-source audit, Python/JSON syntax and
  ARM C compile checks for normal Vibes, recorder and standalone Brick Breaker.
  Requires only pinned `ziglang==0.13.0`; no private firmware/packages or device.
  `.github/workflows/source-checks.yml` runs it on Linux and Windows. It is not a
  substitute for the 47-group full verifier or physical acceptance.
- `python inspect_community_packages.py`: downloads two fixed-blob reference
  packages if absent, compares bytes, writes `research/kidicfw/comparison.json`.
- Analysis commands must read the device and write only under this project.
- Check Python syntax for changed tools. Validate parsers against the owner's
  copied package, explicit bounds, and known file hashes before using results.
- `decode_freedraw.py`: decode the pinned owner sample; verify round-trip bytes.
- `build_probe.py`: assemble a bounded native marker probe locally.
- `verify_probe.py <build>`: 19 ARM emulation cases with simulated file APIs.
- `device_probe.py check <build>`: read-only device observation.
- `device_probe.py stage|restore <build>` writes the exact app/marker targets;
  device writes require the environment's sandbox escalation. Follow the active
  user authorization and README. Never call emulation a successful watch test.
- `build_game.py`: compile the C Brick Breaker using pinned Zig/Clang and wrap it
  in the owner's exact FreeDraw package; outputs stay under ignored `research/`.
- `verify_game.py <build>`: actual ARM game, physics, rendering and lifecycle checks
  with simulated firmware APIs. See `docs/BRICK_BREAKER.md`.
- `device_game.py check|stage|restore <build>`: bounded FreeDraw-slot game deployment.
  Check is read-only. Stage/restore require sandbox escalation and preserve originals.
- `build_vibes.py`: compile the Vibes host and bundled apps, rename both English
  title banks, and replace the two true launcher icon bodies with the pixel V.
- `verify_vibes.py <build>`: all three game regressions, launcher navigation/lifecycle,
  memory/ABI guards, and actual reference firmware icon-reader checks.
- `verify_2048.py`: shared checks for merges, spawning, swipes, win/loss, scoring,
  rendering and a 512-move invariant run; invoked by the Vibes verifier.
- `verify_touch_firmware.py`: actual reference ARM classifier with synthetic touch
  state; supplies four native swipe events to the complete Vibes-loop regression.
- `device_vibes.py check|stage|revert <build>`: exact predecessor/volume checks,
  immutable backup, bounded package replacement, and read-back verification.
  Stage requires matching source hashes and all 47 verification groups. Revert
  restores the exact immediate predecessor recorded in that build.
- `build_vibes.py --input-trace`: temporary REC build with guarded existing-file
  APIs and a unique prepared `DOWNLOAD/VIBESTRC.BIN`. It records the first 505
  2048 events and writes once on Home/exit after exact full-file validation.
- `verify_input_trace.py <build>`: 16 actual ARM recorder cases, including file
  bounds, wrong/preused files, I/O failure, partial writes, fallback and overflow.
  The Vibes verifier invokes these for diagnostic builds; stage requires both
  their matching report and the ordinary game/package groups. Check copies the trace to
  ignored local research and parses it without changing the device. Revert
  preserves the trace file; never overwrite a previous capture without saving it.
- `verify_release_input.py <build>`: owner-recorded event replay and press/release
  controls in all directions, plus tap, threshold, invalid release, deduplication,
  menu, Home and overlay regressions. Included in the Vibes groups. Use
  `--expect-ignored` only to reproduce failure on the previous recorder binary.
- `verify_bitfall.py`: ten native ARM rule/input/render/lifecycle groups invoked
  by the Vibes verifier, including 298 row-clear cases and 1,200 mixed actions.
- `verify_continuous_touch.py`: actual reference setter/getter and touch-processor
  execution with simulated sensor/queue/timer services; the Vibes verifier replays
  the resulting held-movement events and checks every configuration restore path.
- `brand_game.py <parent-build>`: change only the two English titles and 32/86-pixel
  RLE images (not the true launcher textures); verifies unchanged native program.
- `device_branding.py check|stage|revert <build>`: update/revert branding only, with
  the exact predecessor hash, volume serial, local backup, and write read-back checks.
- `build_launcher_icons.py <parent-build>`: patch only the separate 0x801A BGRA icon
  bodies, keeping the accepted name/code. `verify_launcher_icons.py <build>` exercises
  the actual reference ARM reader with simulated I/O. Required before staging.
  Revert Vibes if installed, then the icon patch and first branding patch, before using
  `device_game.py restore` to restore official FreeDraw. See `docs/BRANDING.md`.

## Device work

Discover the current drive and label live; the letter is not a durable identity.
Keep snapshots immutable and verify copied files by SHA-256. A USB-file backup
does not include hidden firmware or establish a recovery procedure. Preserve
the installed official package as the baseline. Treat third-party exploit claims
as hypotheses; inspect their exact bytes without executing them. Firmware changes
need a concrete payload and a supported recovery assessment before staging.

## Skills and upkeep

Use `app-dev` for project implementation and `agent-onboarding-audit` when these
instructions become stale. Other shared skills are not required for local static
analysis. Update README/architecture when findings change the development path;
append date, outcome, evidence, limitations, and next step to the devlog.
