# BITFALL for the watch

Status: third compiled Vibes app, alongside Brick Breaker and 2048. On 2026-11-28
the owner confirmed the first native build follows the finger during contact.
The centered full-height layout has owner acceptance. The owner found that
absolute finger positioning also moved pieces during rotation/drop swipes.
The correction uses relative horizontal slides and keeps vertical gestures
independent of their screen position. The owner accepted that correction on
2026-11-28. Evidence is recorded below.

## One game

Open BITFALL from Vibes, tap to start, position and rotate falling pieces, and
complete horizontal rows. A completed row disappears; rows above collapse down.
Keep playing for a higher score until a new piece cannot enter or a locking piece
extends above the board. Show score and rows cleared with one large retry target.
Home uses Vibes' existing pause/return/resume behavior.

Keep BITFALL's four native footprints, including its two separated diagonal cells:

```text
Square     Diagonal pair     Corner     Bar
XX         .X                .X         X
XX         X.                XX         X
                                        X
```

The source coordinates, rotations and wall kicks come from
`C:/dev/BITFALL/src/core/bitfall.ts`: `LEGACY_FOOTPRINTS`, `rotationsFor`,
`tryRotate`, `collides`, `findCompletedRows`, and `lockPiece`. Use 90-degree
rotation and horizontal kick attempts 0, -1, +1, -2, +2. Treat the square as
unchanged when rotating. Each piece remains a single rigid footprint until lock,
including the disconnected diagonal pair.

Plain geometric blocks carry no binary digits, letters or arithmetic symbols.
Scoring is 100 points per cleared row, including simultaneous clears;
there are no symbol evaluations or extra drop bonuses. Every ten cleared rows
raises the level. These are watch-specific design choices, not the browser's
current Binary-mode scoring.

## Screen and controls

The native game has a fixed 6-column by 12-row board, centered horizontally and
using the full 128-pixel display height. Cells are 10 pixels wide and 10 or 11
pixels tall; dividing all 128 pixels among twelve rows avoids a header/footer.
The browser starts at 6 by 16; this edition keeps the existing twelve playable
rows. The owner confirmed the layout and corrected relative controls separately.

| Area | Pixel allocation |
| --- | --- |
| Score | Left margin: label at (2,4), six-digit number at (2,16) |
| Board | x=34..93, y=0..127; equal side margins, vertical border at x=33 and x=94 |
| Next piece and level | Right margin x=100..123 |
| Horizontal drag | Relative sliding anywhere on screen, including both margins |
| Rotate / Drop | Swipe up / swipe down; no on-screen action buttons |

Use the watch's existing dark background with cyan active blocks, quieter settled
blocks, and an outlined landing preview. A short row-clear flash gives feedback.
There is one upcoming piece preview. No on-screen text covers occupied cells.
Dragging at any height, including in a margin, permits keeping a finger away
from the falling piece; the landing preview may be occluded during contact.

- Drag: touching down anywhere records the finger position and the piece's
  current column without moving it. Slide left/right to move relative to that
  starting point, sampled each frame. A new touch establishes a new starting
  point, so repositioning the finger never snaps the piece across the board.
  A valid release supplies the final displacement and stops tracking.
- Swipe up: one quarter-turn using BITFALL's rotation order. Reject a blocked
  rotation if no kick succeeds. Only an ordinary rotation wall kick may adjust
  the column; the finger's absolute position never does.
- Swipe down: one hard drop in the selected column to the outlined landing
  position, then lock and spawn. A held finger never drops successors.
- The first dominant movement of at least 8 pixels selects horizontal sliding
  or a vertical gesture for that contact. A vertical gesture acts once when
  vertical travel reaches 18 pixels. It never applies sideways drift to the
  piece, including before activation, after rotation or on release. A horizontal
  slide cannot turn into a drop while the finger remains down. Lift before
  changing between sliding and swiping or performing another rotation.
- Endpoint-only gestures use the same rules. Taps, short strokes and equal-axis
  diagonal strokes do not rotate/drop. An invalid release cancels contact.
- Home: pause into Vibes; reopening the card resumes the same run. Leaving Vibes
  entirely ends the session, consistent with the other bundled games.

For a horizontal slide, each frame targets the starting column plus the finger
displacement scaled by `6/128`, rounded to the nearest column symmetrically.
This retains the previous full-screen sensitivity (about 21 pixels per column)
without absolute positioning. Clamp the whole rotated footprint and sweep every
intermediate column, stopping at the first collision. If a wall or stack stops
the piece, discard the extra travel and re-anchor there so reversing remains
responsive. Apply sliding before gravity and update the landing preview in the
same frame. Vertical gestures skip sliding entirely, including when several
events arrive in one frame. Once a piece locks or changes, cancel contact and
require a fresh press. Home/pause also clears all transient input.

The host now enables live movement reports only while BITFALL is open. Reference
firmware API slot `0x2ca0` returns the previous region-table pointer and writes its
count; slot `0x2c90` registers a persistent table. BITFALL uses one 24-byte selector-0
descriptor covering 128 by 128 pixels with zero time/distance thresholds. The
reference touch processor emits `0x33` movement events during contact; the frame
loop consumes the latest coordinate before gravity/rendering. Continuous relative
sliding uses this path after horizontal intent is selected. Existing games keep
their prior configuration.

Both new API targets receive the existing pointer/prefix guards. An invalid saved
table address/count exits before changing configuration. The exact prior pointer
and count are restored on Home, Camera and system exits, and re-established after
resuming BITFALL. The game neither patches a firmware image nor accesses hard-coded
firmware globals; its input implementation has no filesystem writes.

`verify_continuous_touch.py` executes the actual reference setter, getter and touch
processor with simulated sensor/queue/timer services. It reproduces endpoint-only
input with an empty table, enables movement with the new descriptor, checks slow
reversals, then restores the old behavior. This establishes the software path,
not physical sensor acceptance. The owner separately confirmed live dragging on
the first installed BITFALL build: "Yes, it follows while dragging". The layout
and the later relative controls were accepted separately. The earlier 2048 recording
and separate Brick Breaker report retain their own evidence limits.

## Pacing and run state

Start on an empty board. Spawn at a stable center position for the watch edition;
the moving spawn lane from the browser is omitted. Use a deterministic local
PRNG over the same four kinds, seeded per new run. Keep one next piece ready.

Gravity is one row per 56 active ticks initially, speeding up by four
ticks every level, capped at 16 ticks per row. At the host's nominal 16-ms delay
this is about 0.9 to 0.25 seconds; rendering overhead and physical feel must be
measured. A 20-grounded-tick lock budget gives time for a final correction;
movement and rotation never reset it, including ledge hops. Hard drop locks immediately.
Pause freezes gravity, lock and row-clear timers. Limit row-clear presentation
to about 10 active ticks before collapse/spawn. Scores saturate at 999999.

These are the initial watch defaults. Continuous touch response, readability and
fall speed are the principal physical-playtest questions. Best score is retained
in RAM across retries, but no best-score UI or on-device save file is included.

## Scope and implementation boundary

One single-player endless game. The owner explicitly excludes scoring modes.
For this small edition also omit campaign/mail, missions, collectible rewards,
sentries, hardware/economy, multiplayer, accounts, board growth, clutter setup,
hold-piece and network dependencies. No settings/mode selection screen.

The native module is `game/bitfall.c` plus a header, registered as the third Vibes
app. It reuses the UI and guarded firmware entrypoint. Its bounded state holds
occupancy, active/next footprint, PRNG, score/lines, timers and contact state;
there is no dynamic allocation or filesystem access. `game/watch.c` owns touch
configuration and restoration; `VibesApp.continuous_touch` requests that behavior.
The source browser game remains a reference owned by its separate repository.

The accepted two-app predecessor uses 10,988 of 32,424 initialized bytes. The
three-app implementation must satisfy the same linker allocation, bounded writes,
API guards and unrelated-resource preservation checks.

Before installation, verification covers footprint/rotation/collision,
all row-clear combinations, ghost/lock parity, top-out, frame-by-frame tracking,
fast-drag collision sweeps, reversals, release/pause/spawn input cancellation,
seed reproducibility and score bounds; menu tests cover three apps and retain
Brick Breaker/2048 regressions. Installation needs the freshly observed volume and
exact accepted predecessor hash. Physical play must separately confirm readable
blocks, usable controls, reasonable pacing and pause/resume.

## Control sketch

`research/design/bitfall-watch.html` is the historical pre-native layout preview.
Drag across the board, Turn and Drop manipulate a sample, with ghost and row collapse.
Gravity is deliberately paused so it illustrates controls without time pressure.
Its fixed demonstration queue and prefilled sample are not
the proposed native gameplay. Optional design controls compare 12 vs 16 rows and
toggle the landing preview. It remains a design sketch; native build and device
evidence are separate. Its board placement and Turn/Drop buttons have been
superseded by the full-height native layout and vertical swipe controls.

## Build and installation evidence

Installed on 2026-11-28 from `research/vibes-20261128T173623Z/`; program use is
17,060 of 32,424 initialized bytes. Package SHA-256:
`15f81720058f051a9aae29df8a6508d88a9de0ce2b4e45789fb2b13dfaf74431`.
All 47 ARM/package groups passed. Ten groups cover BITFALL, and three additional
groups cover continuous reference-firmware input and restoration. Existing game,
recorded 2048 gesture, lifecycle, 19 API guards and both icon-reader checks pass.
All seven native screen captures are byte-identical to the preceding layout
build. Input checks cover no jump at every screen x at top/middle/bottom,
relative frame motion, symmetric displacement, re-touch, wall/stack reversal,
off-center vertical swipes at multiple selected columns, sideways drift, axis
locking, endpoint fallback, deduplication and the complete app loop. Pixel checks
retain centering, full-height rows, left score and absent buttons.

The installer reobserved removable volume `VTech 5490`, serial 537137172, and the
exact predecessor hash `cc79e1338f28e8906becdecfeede1d87aa9e72b2e8aae3f4232064a7e7eaec2b`.
It preserved `device-before.kpa`, replaced only the Vibes app package, and recorded
matching staged and independent read-back hashes at UTC 17:41:44 and 17:41:50.
See `staged.json`, `observation.json`, `verification.json` and
`continuous-touch-verification.json` in the build directory. No recorder is included.

The first BITFALL build (`research/vibes-20261128T155110Z/`) has separate owner
acceptance of continuous dragging in its `physical-acceptance.json`. The owner
said "Yes, it follows while dragging" after its verified installation. That
report does not accept the new layout, mapping, vertical gestures or every rule.

On the preceding layout build (`research/vibes-20261128T160949Z/`), the owner
reported: "The layout is right, but a control needs fixing", then clarified that
up/down swipes moved the piece horizontally and made drops land incorrectly.
They requested relative sliding and vertical swipes from any screen position.
The two owner reports are preserved separately in that build's
`physical-acceptance.json` and `physical-control-report.json`. Synthetic replay
of that binary reproduced a jump from column 3 to 5 on an off-center upward
swipe, and 3 to 1 before a downward swipe. See `relative-control-reproduction.json`;
this is executable software evidence, not a sensor recording.

After installation and the retest request for relative sliding and off-center
rotation/drop, the owner replied "thats good." on 2026-11-28. The corrected
controls are accepted within that report's scope. This build's separate
`physical-acceptance.json` preserves it; the historical staged/emulated status
remains unchanged. No new device read/write was needed to record the response.
This acceptance does not independently measure frame timing, every game rule,
Home/resume or visible system icons. Future physical retests should continue to
check selected-column drops from the opposite screen edge and re-touch without
jumps, recording owner observations separately from software/staging reports.
Rollback is `device_vibes.py revert research/vibes-20261128T173623Z --drive D:/`
after rediscovering the current drive and obtaining the required sandbox escalation.
