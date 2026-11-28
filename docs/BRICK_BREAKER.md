# Brick Breaker for the owner's DX3

Brick Breaker is now also bundled in [Vibes](VIBES.md). In that build, Home
returns to Vibes and pauses the game; Home from Vibes returns to the watch. The
standalone controls/builds and acceptance history below remain historical evidence.

The owner selected Brick Breaker after a native marker test succeeded physically.
The game is implemented and emulated. On 2026-11-26 the owner reported it "works well!"
after the physical test. This is broad gameplay acceptance, not an exhaustive report
of every lifecycle and edge case.
The verified build below was staged and read-back verified on 2026-11-26.
It uses FreeDraw's existing package slot. New Brick Breaker name/icon resources
were installed on 2026-11-26. The owner confirmed the name changed, but the first
icon edit did not work. A corrected 0x801A icon patch is installed and awaiting
visual confirmation; see `BRANDING.md`.
The original
FreeDraw package and drawings are preserved locally; app saves are not edited.

## Controls and behavior

- Tap to launch a ball, then slide anywhere across the screen to move the paddle.
- Break 24 bricks to clear a level. Tap through the level-clear screen, then launch.
- Three lives; losing a ball docks the next one. Tap after game over to restart.
- Home exits to the watch menu. Camera/system events are returned to the launcher.
- Score is in memory only; the game writes no files.

The UI is drawn in code: four coloured brick rows, a cyan paddle, a white ball,
score/lives, and launch/clear/retry screens. No external art assets or hosted
services are needed. The owner has accepted the physical game behavior.

## Build and verify

Source is `game/game.c`, `game/game.h`, `game/watch.c`, and `game/linker.ld`.
`build_game.py` uses `ziglang==0.13.0` from the project venv and its ARM926EJ-S
freestanding target. Generated code is linked at 0x500010, with all allocations
bounded below 0x507EA8. Native function boundaries are retained for direct ARM
verification. The firmware-reference hash and original package hash are pinned.

```powershell
.\.venv\Scripts\python.exe build_game.py
# Substitute the fresh output directory printed by build.
.\.venv\Scripts\python.exe verify_game.py research\brick-breaker-20261127T030748Z
.\.venv\Scripts\python.exe device_game.py check research\brick-breaker-20261127T030748Z --drive D:/
.\.venv\Scripts\python.exe device_game.py stage research\brick-breaker-20261127T030748Z --drive D:/
```

Current verified candidate: `research/brick-breaker-20261127T030748Z/`.
Package SHA-256: `5116d7ef2a6e28ccf1bf11244c8dc96df803189ed46af8b051650a1323bc34c1`.
Native code/data/BSS span 4,604 bytes including the preserved 16-byte header.
The KPA remains 192,000 bytes, keeping its vendor header and trailing resources.
Do not redistribute it. New source is separate from ignored vendor-derived artifacts.

The verifier runs the actual ARM binary and records 15 check groups: state reset,
clamped controls, wall/ceiling/paddle/brick collisions, scoring, clear/next level,
lives/retry, 2,000 physics steps, all screen renderings, Home/Camera/system exits,
all 17 API-prefix guards, and invalid framebuffer rejection. It checks writes stay
inside game state, stack, and framebuffer memory and preserves callee-saved registers.
Frames saved as PNGs come from the compiled renderer, not an approximation in Python.
Firmware APIs are simulated; these tests do not establish physical device behavior.

## Device test and restore

Stage requires the exact original FreeDraw package, a matching verification report,
unchanged source hashes, and the removable `VTech 5490` volume. It backs up the
original, replaces only that app file, and verifies the result. Device-write commands
require sandbox escalation. Firmware, drawings, and save files are not changed.

Eject/unplug USB, open FreeDraw, and verify the Brick Breaker title screen. Tap,
slide the paddle, observe ball/bricks/score, and verify Home returns to the menu.
Record owner observations separately. Reconnect before checking/restoring:

```powershell
.\.venv\Scripts\python.exe device_game.py check research\brick-breaker-20261127T030748Z --drive D:/
.\.venv\Scripts\python.exe device_game.py restore research\brick-breaker-20261127T030748Z --drive D:/
```

Restore accepts only this build or the exact original and verifies volume serial.
If it sees an unrelated changed package, it stops for review. The original is also
retained in earlier hash-verified snapshots. USB backups do not establish firmware
recovery. New name/icon resources are installed as described in `BRANDING.md`.
They retain the same package identity and slot. Follow the two-step branding revert
chain in `BRANDING.md` before using the original-game restore command above.
