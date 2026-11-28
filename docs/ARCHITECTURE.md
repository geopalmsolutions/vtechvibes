# Development and evidence contract

The initial flow is: read the USB filesystem and installed public application
files -> verified local copies -> static package analysis -> identify a real
execution interface -> build a minimal owner-written program -> verify on device.

The first milestone is understanding how a valid DX3 package is structured and
loaded. Packaging, accepted installation, code execution, drawing/input, and a
usable game are distinct milestones. None implies the next.

Research tools use Python and local files. They must not execute downloaded
experimental payloads or modify vendor DLLs or the connected watch. Device
experiments should be narrowly scoped, preserve the known official baseline,
and describe the exact expected observation and recovery limits.

The pinned FreeDraw payload has been decoded as ARM32 at load address 0x00500000,
with entry 0x00500010 and an API pointer table at 0x6B0. Learning Lodge copies this
download unchanged. The local builder preserves the vendor header and resources,
replaces the native entry with a bounded probe, and re-encodes the same sectors.

The physical marker test confirmed this watch accepts a modified payload and runs
our native entry through that slot. The original FreeDraw package was restored.
The owner subsequently confirmed that the installed Brick Breaker works well.
The full loader integrity policy, independent app identity, exact firmware version,
and firmware recovery remain unverified.
High entropy alone does not prove encryption; readable tags alone do not prove
that the payload is editable. Community reports are clues, not device evidence.

No public redistribution of proprietary samples, firmware, or personal backups
is part of this project. Remote services, web hosting, and account automation
are outside the current implementation.

Brick Breaker is newly written freestanding C in `game/`, compiled for ARM926EJ-S
by Zig/Clang. Its renderer owns a bounded 128x128 16-bit framebuffer returned by
the firmware. It calls only guarded graphics, event, delay and app lifecycle APIs;
there are no game filesystem operations or firmware writes. The outer package,
four-word executable header, and trailing resources remain from the owner's pinned
FreeDraw package. The initialized program region is replaced with our code/data and
zero fill; BSS stays inside that existing allocation. Vendor bytes remain private.

The attempted launcher branding is a separate resource-only transformation of the accepted game.
It changes image-bank entries 18/19 and the first string in both English banks;
the native program, package identity, resource offsets, and package size remain
identical. Both icons are newly generated artwork, converted to the observed
big-endian RGB555 run-length format. There is no new app registration or firmware
modification. Branding has its own predecessor backup and revert operation.

The owner confirmed that the name changed but the icon did not. A separate 0x801A
bank supplies BGRA8888 textures; the original patch targeted duplicate RLE artwork
in 0x8008. A second patch changes only the two BGRA image bodies and preserves all
descriptors and the accepted name/code. The reference ARM image reader passed both
indices with simulated I/O. Physical icon appearance is pending. See `BRANDING.md`.

Reference firmware analysis also found a five-entry package-ID recognition catalog;
see `LAUNCHER.md`. That does not imply fixed display names or artwork. The only
physically proven custom execution path still uses the FreeDraw identity.
Independent registration and power-on boot are not established.

## Vibes host and bundled apps

`game/watch.c` owns the guarded firmware integration. A VIBES build routes input,
ticks and rendering through `game/vibes.c`. `game/apps.c` owns the compiled registry
of `VibesApp` records (ID, two title lines, reset/touch/step/render/icon/pause/swipe callbacks).
Brick Breaker uses adapters around the unchanged accepted `game/game.c` source.
`game/ui.c` owns the launcher's small clipped framebuffer primitives and font.

The host starts at its menu. It initializes each app on first open, dispatches only
to the active app, and retains each app's memory while the menu is visible. Home
from an app returns to the menu and flushes queued input; Home from the menu exits.
Camera and system exit events retain their original firmware behavior. No app
ticks run while at the menu. Sessions are not persisted across Vibes exits.

The registry supports up to eight built-in apps, displaying one large tappable
card and Prev/Next controls when more than one app exists. Brick Breaker, 2048 and
BITFALL are implemented. More apps require a new bounded build; there is no filesystem scan,
dynamic binary loading, or new system registration. All code, constants and BSS
must fit the existing initialized allocation ending at 0x00507EA8.

`build_vibes.py` combines the compiled program with the exact current predecessor,
changes the first title in both English banks to Vibes, and replaces both 0x801A
icon bodies using original code-native pixel artwork. Headers, descriptors, size,
other text, and every unrelated resource stay identical. Build/source/package
hashes and a predecessor backup are required for installation. `verify_vibes.py`
exercises actual ARM code under simulated firmware APIs, including the existing
2,000-step game regression and reference icon reader. These checks do not establish
physical Vibes navigation, icon display, touch or timing acceptance.

BITFALL (`game/bitfall.c`) is a single 6x12 geometric row-clearing game. Its four
native shapes, rotation/kicks, landing preview, hard drop, bounded lock/gravity
timers and row collapse have separate ARM checks. The centered board spans the
full display height, with the score in the left margin. A press anchors the
current column and finger position. Horizontal displacement is scaled by 6/128
and sampled each frame. The first dominant motion of 8 pixels selects an axis
for that contact; vertical gestures never change the column via finger position.
They rotate up or drop down once at 18 pixels, with release-endpoint fallback.
Wall kicks retain their normal rotation rules. Spawn and Home cancel contact.
It requests continuous touch
through the registry; the host saves the firmware's existing touch region table,
enables a zero-threshold raw-movement region only while that app is open, and
restores the previous table on return or exit. The getter/setter are signature
guarded, and their actual reference implementations plus the movement producer
are exercised with simulated hardware services. See `BITFALL.md` for ABI and
physical acceptance boundaries. No installed firmware bytes or game saves change.
The owner separately accepted the full-height layout and, on 2026-11-28, the
relative-control correction. Those owner reports remain distinct from emulation
and package read-back. The public `vtechvibes` repository excludes private inputs
and artifacts; `BUILDING.md` distinguishes public compile checks from full local
package verification and the device-specific installer.

2048 is implemented in `game/game2048.c`. A press anchors a gesture; raw movement of
18 pixels, a classified firmware swipe, or a release endpoint triggers one move.
The host forwards 0x34/35/36/37 as right/left/down/up and 0x30 as release with its
low-12-bit X and next-12-bit Y coordinates. Physical recording confirms that a
swipe can consist solely of press/release; intermediate movement is not required.
A handled flag deduplicates raw, native and release reports. Release always
cancels tracking, including when its coordinates are invalid. The pause callback cancels
partial gestures. The 4x4 board stores powers of two, compacts each line, merges
equal neighbors once, and spawns a 2 or 4 only after a changed move. A local PRNG
is varied by active frame timing and requires no new firmware API. Win/continue,
no-moves/retry, maximum exponent and saturating score are checked under ARM
emulation. Rendering uses the same bounded RGB555 buffer, with independent state.

## Temporary physical input recorder

The owner reports that the native-event patch also fails on the actual watch.
Reference-classifier replay cannot explain the complete physical input sequence.
`INPUT_TRACE` builds add `game/input_trace.c` around event translation/dispatch,
without changing gesture handling. It records up to 505 raw/translated events,
frame numbers and pre-dispatch game flags in a fixed 8,192-byte buffer. A dropped
counter reports overflow. The 2048 header changes to REC for identification.

This diagnostic is an explicit exception to normal Vibes having no filesystem
operations. Five file APIs use the same slots/prefix guards as the physically
confirmed marker probe. On Home/exit, only an existing `A:\DOWNLOAD\VIBESTRC.BIN`
or fallback `F:\DOWNLOAD\VIBESTRC.BIN` can be opened, without create/truncate flags.
Every byte must match the build's unique 64-byte token followed by 8,128 zeroes,
with exact EOF. Only then does one bounded write occur. The record includes a
checksum and end marker; partial writes are rejected by the PC parser. No retry
follows a write attempt. Captured files cannot be overwritten on later launches.

The PC installer prepares that exact diagnostic file on the verified volume.
Check copies observations into ignored research, preserving invalid captures
too; it performs no device write. Revert restores the predecessor package and
leaves the diagnostic file for collection. These writes are touch diagnostics,
not game saves or firmware changes. Remove the recorder from the next normal
build after the actual input sequence has supplied a regression fixture.

The recorder was read successfully on 2026-11-27. Its eight-event capture has no
drops, two vertical press/release gestures, a tap, an orphan release and Camera
exit. No 0x33 or 0x34..0x37 events occur. The normal corrected build excludes the
recorder and its five file APIs; the old diagnostic file remains preserved. The
new regression replays exact recorded event words/order with idle frame gaps
removed and a controlled board. This proves the corrected software handles the
captured input; it does not replace a physical retest of the updated watch.

On 2026-11-27 the owner separately confirmed that swipes move the tiles on the
corrected watch build. The physical swipe fix is accepted, alongside the recorded
software evidence. Other game behavior and icon appearance retain their separate
acceptance status; the owner report is saved in the build's `physical-acceptance.json`.
