# Vibes

Vibes is the custom app launcher requested by the owner on 2026-11-26.
Its native apps are Brick Breaker, 2048 and BITFALL. The outer watch entry is named **Vibes**, with
a cyan/violet pixel V icon in the separate 0x801A texture bank.

## Controls

The owner confirms menu taps and Brick Breaker paddle sliding work. A recording
identified the 2048 swipe failure; the release-coordinate correction is installed.
On 2026-11-27 the owner confirmed that swipes now move the tiles. See Acceptance
for the current build and the scope of that confirmation.

- Open Vibes on the watch to see the app menu.
- Use **PREV/NEXT** to choose an app and tap its card.
- In Brick Breaker, tap to launch the ball; slide to
  move the paddle, as in the owner-accepted standalone game.
- In 2048, swipe left/right/up/down to slide and merge equal
  tiles, lifting your finger at the end. The release can complete the move even
  when the watch sends no intermediate movement. One move is accepted per gesture.
  A new 2 or 4 appears only after a move
  changes the board. Reaching 2048 shows a win screen; tap to keep playing. When
  no moves remain, tap to retry. Swipe controls are labeled on the menu card.
- Press Home in the game to return to Vibes. The game pauses in memory.
- In BITFALL, tap Start, drag horizontally anywhere on screen to position the piece,
  swipe up to rotate and swipe down to drop. Sliding is relative: a fresh touch
  holds the current column, and horizontal displacement moves the piece each frame.
  Vertical swipes work anywhere without repositioning the piece. Lift between
  sliding and swiping. The centered board fills the screen height and the score
  sits in the left margin. Clear rows for 100 points each. See `BITFALL.md` for
  the native rules and continuous touch evidence.
- Tap a card marked **TAP TO RESUME** to continue that game's independent session.
- Press Home in the Vibes menu to return to the watch.
- Exiting Vibes discards the session. Reopening starts a fresh game.

Camera and system exit events still leave the entire app through the existing
firmware lifecycle. Vibes uses the existing FreeDraw package ID; it is not a
replacement operating system or an independently registered top-level package.

## Build and verify

```powershell
.\.venv\Scripts\python.exe build_vibes.py
.\.venv\Scripts\python.exe verify_vibes.py research\vibes-TIMESTAMP
.\.venv\Scripts\python.exe device_vibes.py check research\vibes-TIMESTAMP --drive D:/
.\.venv\Scripts\python.exe device_vibes.py stage research\vibes-TIMESTAMP --drive D:/
```

Use the directory printed by the builder, and rediscover the drive before staging.
Stage needs sandbox escalation. It accepts only the exact previous package and
volume serial 537137172, validates the current sources and package, requires
47 verification groups, saves `device-before.kpa`, and checks written bytes.
Normal builds replace only `VTE_DATA/LL/APPS/58-549000-200-707.kpa`. Diagnostic
builds also prepare the single file described below. Proprietary binaries and
output packages remain private under ignored `research/`.

`device_vibes.py revert <build>` restores the exact predecessor saved by that
build. It checks the staging record and refuses unrelated device files.
This is app-package rollback; the USB backup does not contain hidden firmware.

## Add an app

Add a freestanding C module in `game/` and include it in `build_vibes.py:SOURCES`.
Give it its own in-memory state and register one `VibesApp` in `game/apps.c`:

```c
{"my-app", "TITLE", "SECOND", my_reset, my_touch,
 my_step, my_render, my_icon, my_pause, my_swipe, 0},
```

Callbacks use the definitions in `game/vibes.h`. Reset runs once on first open;
touch receives a `VIBES_TOUCH_MOVE`, `VIBES_TOUCH_DOWN` or `VIBES_TOUCH_UP` phase.
Press/move coordinates are validated in 0..127. Release carries its actual endpoint,
which may be the only movement sample; apps must validate it, then end the gesture
even if it is invalid. Release cannot activate menu cards/buttons. Step runs only while active; render
must cover a 128x128 RGB555 framebuffer; icon draws inside its 32x32 card area.
Title lines should use uppercase A-Z, digits or spaces, at most ten characters each. A callback
must return promptly. The watch host owns firmware APIs and app exit. Keep game
state in a named global and extend the emulator's allowed mutable ranges and
behavior checks for it. The registry permits at most eight apps and shows Prev/Next
buttons when there are multiple entries. The optional pause callback (use 0 when
unneeded) cancels transient input without discarding app state; 2048 uses it to
prevent a partial old swipe from firing when its card is reopened.
The optional swipe callback receives left=0, right=1, up=2, down=3 from the
firmware's classified gesture events. These events carry distance/region data,
not x/y coordinates. Apps must deduplicate raw movement, native recognition and release
within a single gesture; 2048 does this until release or the next press.
The final `continuous_touch` field requests raw movement while an app is open.
BITFALL sets it to 1; other apps use 0. The host saves/restores the previous
firmware region table and owns the two additional guarded configuration APIs.

Apps are compiled into Vibes. This version cannot discover or run arbitrary files
copied onto the watch. Additional apps need an updated build and explicit
predecessor pin for bounded installation. The three-app tests cover wraparound paging,
independent session retention, stale gesture cancellation and the full firmware
event loop. The ARM game checks include 2,000 Brick Breaker physics steps and
512 2048 moves, 298 BITFALL clear combinations and 1,200 BITFALL mixed actions.
All game state is in memory; none of the games writes saves or firmware.

## Acceptance

Current three-app build installed on 2026-11-28: `research/vibes-20261128T173623Z/`,
using 17,060 of 32,424 bytes. Package SHA-256:
`15f81720058f051a9aae29df8a6508d88a9de0ce2b4e45789fb2b13dfaf74431`.
All 47 ARM/package groups passed, including relative BITFALL sliding, off-center
vertical gestures, frame following and both earlier games. Staged and independent
read-back hashes match volume serial 537137172 at UTC 17:41:44 and 17:41:50.
The previous package is preserved for rollback. On 2026-11-28 the owner accepted
the relative controls: "thats good." The build's separate `physical-acceptance.json`
records that report without changing historical staging/emulation status. It
does not independently qualify every rule, timing, Home/resume or icon appearance.
See `BITFALL.md` and `BUILDING.md` for physical evidence and the public-source boundary.

The preceding layout build, `research/vibes-20261128T160949Z/`, used 16,832 bytes
and had package SHA-256
`cc79e1338f28e8906becdecfeede1d87aa9e72b2e8aae3f4232064a7e7eaec2b`.
Its 47 groups and independent read-back passed. The owner accepted its layout,
then identified horizontal jumps during up/down gestures and requested relative
sliding. Separate `physical-acceptance.json` and `physical-control-report.json`
preserve those reports; `relative-control-reproduction.json` reproduces the jump
with synthetic input on that binary. All seven rendered BITFALL captures are
byte-identical in the relative-control correction. Layout acceptance and control
acceptance remain distinct.

The first three-app build, `research/vibes-20261128T155110Z/`, had package SHA-256
`409eead8ea336222e36ba5c76ff3713b631ba8a2961d65cdef6e00191d6bc070` and used
16,568 bytes. It passed all 47 groups and independent device read-back. The owner
then confirmed: "Yes, it follows while dragging". Its `physical-acceptance.json`
records launch and continuous drag acceptance, without accepting every rule,
pacing, Home/resume or the subsequent layout/control changes.

Owner-accepted two-app predecessor: `research/vibes-20261127T063352Z/`, using 10,988 of
32,424 initialized bytes. Package SHA-256:
`2316a1baee4f2d0ba8876107c08e75191ca740e4a3703a01b48e0fedea095e19`.
The normal 2048 header replaces REC, and the recorder/file APIs are excluded.
The old diagnostic file remains preserved on the watch and in local research.
All 34 verification groups passed. Installed on serial 537137172 at UTC 06:36:30,
with exact package read-back confirmed again at UTC 06:36:38. The captured trace
file's hash remains unchanged. The immediate predecessor is backed up in this
build's `device-before.kpa`. On 2026-11-27 the owner answered the physical retest:
"Yes, swipes move the tiles now". This accepts the reported swipe-movement fix;
it does not independently verify all game rules, win/loss flows or icon appearance.
The separate `physical-acceptance.json` preserves this owner report; `staged.json`
retains its historical status at installation time.

The owner confirmed menu taps and paddle sliding, and the recorder produced eight
events with no drops (capture SHA-256
`97d03713bc6ad87af650c0a8f3b9c1cf01259a249013c393a91634244dfe2e23`).
It shows press at (102,106), release at (115,5); press at (115,65), release at
(97,121); then a stationary tap. No intermediate movement/native swipe events
occur. Vibes discarded those release endpoints and cancelled tracking. Replaying
these exact event words/order on the old ARM binary reproduces zero moves; the
corrected binary makes both expected moves and ignores the tap. Idle gaps are
removed and a controlled board is used for replay. All four directions also have
press/release-only regressions. The owner's subsequent physical confirmation
completes acceptance of the reported swipe failure.

On 2026-11-27 the owner reported that the native-event patch still did not fix
swiping. A fresh read-back at UTC 06:04:29 matched the last installed package,
ruling out a stale device package. No actual physical input trace was available.

Previous temporary recorder: `research/vibes-20261127T061226Z/`, using 20,220 of
32,424 initialized bytes. Package SHA-256:
`692e2f3f8e8955f6902f27e6d43aecfd4483190e01f179f6dd21c95a45514fc2`.
This collects evidence; it does not change the failed gesture logic. Consult
`staged.json` and `observation.json` in that build for installation/capture status.
All 31 game/package groups and 16 recorder cases passed. The writer backed up the
exact predecessor and installed on serial 537137172 at UTC 06:15:25. A second
check at UTC 06:15:33 matched the installed package and exact pending trace file.
Physical recording was subsequently collected successfully at UTC 06:31:30;
the correction above addresses the recorded failure.

Capture procedure after installation:

1. Eject/unplug USB, open Vibes, choose Next, and open 2048. Confirm REC at the top.
2. Make one clear swipe left, right, up, and down, lifting your finger between them.
3. Press Home to return to Vibes (this saves), then Home again to leave Vibes.
4. Reconnect USB. Run the following read-only device check to copy and decode it:

```powershell
.\.venv\Scripts\python.exe device_vibes.py check research\vibes-20261127T061226Z --drive D:/
```

The diagnostic uses `DOWNLOAD/VIBESTRC.BIN`, an exactly 8,192-byte, uniquely
prepared one-use file. It records the first 505 events while 2048 is active, with
raw and translated values, frame numbers, tracking and handled flags. Home/exit
saves once; later launches preserve that capture. Check writes local
`input-capture-SHA256.bin/.json` artifacts, including invalid/partial observations.
Status pending means the exact prepared file remains; captured means structural
validation/checksum passed, not that swipes worked. Inspect the event sequence.

Use `build_vibes.py --input-trace` for a new diagnostic build; the ordinary build
omits the recorder and file API dependencies. The Vibes verifier also runs
`verify_input_trace.py` for diagnostic builds. Stage requires its 16 cases plus
the current standard game/package groups. Revert restores the immediate predecessor package and
retains the diagnostic file. Preserve the captured file locally before any future
explicit cleanup/rearming; the installer refuses a different existing file.

Previous native swipe patch: `research/vibes-20261127T044827Z/`, using
10,940 bytes of the existing 32,424-byte initialized region. All 31 verification
groups passed, including real reference-classifier outputs through the complete
app loop. The earlier binary's failure on all four events was reproduced.
Installed on 2026-11-26 at UTC 2026-11-27T04:50:22; device read-back matched
`82aa6d568261499aa2d917787cd4845d623cc996ffa0904b32f894b8edc0bd78`.
The previous package is preserved in this build's `device-before.kpa`.
The owner subsequently reported this build still fails physical swiping; its
sensor events were not captured. No firmware or save files were changed.

First two-game build: `research/vibes-20261127T043414Z/`. Code, data
and BSS occupy 10,624 bytes of the existing 32,424-byte initialized region.
All 28 verification groups passed, including both games and two-app navigation.
Installed on 2026-11-26 at UTC 2026-11-27T04:36:28; read-back matched SHA-256
`a71565be5675cc7fa377af71a64e5955353806b8f22784b9355489b8ecfd5d2a`.
The immediately previous Vibes package is preserved as `device-before.kpa`.
Physical 2048 play, Vibes navigation, and icon appearance remain pending.

The owner subsequently reported that swiping does not work. Investigation reproduced
the problem in that installed binary: it ignores all four native directional events
emitted by the reference ARM classifier. Its 28 checks had supplied only raw press
and movement samples. A correction now routes native swipes and release, retains
raw drag support, and suppresses duplicate moves within one gesture. The expanded
31-group verifier includes the real classifier and a complete app-loop regression.

First installed build: `research/vibes-20261127T042622Z/` (6,724 bytes of the existing 32,424-byte
initialized region). Package validation preserves every unrelated resource and
both executable/package headers. All 17 verification groups passed. Installed on
2026-11-26 at UTC 2026-11-27T04:28:25; device read-back matched SHA-256
`42cfb0d3033000148fee97a2e164a20244403c3fd09db8dcebb1c5632c79e043`.
The predecessor is preserved as `device-before.kpa`. Physical navigation and
Vibes icon acceptance are pending.
