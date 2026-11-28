# FreeDraw package and first native probe

## Evidence

Owner sample: `58-549000-200-707.kpa`, 192,000 bytes, SHA-256
`254c0b5f6a290d0d9233c685bcd66d17b284a8d8177b86e822760df19d6f0b44`.
Cache and device copies match. Owner confirmed launch and drawing with USB unplugged.
The app-state snapshot is `backups/freedraw-app-state-20261127T020138Z/`.

Reference firmware is from
https://github.com/Nickcreator10/VTech-KidiZoom-Dx3-Watch-System-Files/blob/main/APP_DATA.BIN
(Git blob `61b8660f722dfbdce6faa0705548e14394dd2fc8`), 44,433,416 bytes, SHA-256
`d0fe892b6b63a896c799c6f1ce1b97cad7d0e1348d7545255c8de5c081ad1f9a`.
Its provenance record is local `research/firmware-reference/source.json`.
The installed watch's firmware version has not been matched to this reference.

## Sector transform

Little-endian u32 at KPA offset 13 is the payload offset, 0xA00 in this sample.
The payload is 370 sectors of 512 bytes. Each little-endian word is decoded as:

```
plain_word = encoded_word XOR mask[word_index_within_sector]
             XOR absolute_file_sector_number
```

The first payload sector has absolute sector number 5. Normalizing just this
counter produces a 512-byte block repeated 42 times. Assuming those are zero-filled
padding recovers the mask. It yields coherent ARM code, a plausible program header,
and FreeDraw diagnostic strings. This inference is independently supported by the
reference firmware decoder at file offset 0x148344. Round-trip byte equality alone
does not prove key correctness or authenticity.

Decoded payload SHA-256:
`76755b83721d675827cac129e09dd0042b5c899376943b961e266d5433869082`.
Mask SHA-256:
`b35bf84dff26ca9597063c7aeba85a30899f82f0955e07855e7e34c787b580cf`.
The maintained decoder accepts only the exact pinned sample. Earlier ignored
`mode-xor`, `counter-*`, and `decoded-exact-candidate.bin` outputs were unsuccessful
experiments; use `research/decoded-freedraw/payload.bin` and its report instead.

## Runtime and probe

The first four decoded words are 0x500000, 0x500010, 0x7EA8, 0x8150, interpreted
as load address, entry address, initialized size, and total memory size (last two
semantics inferred). The official app calls function pointers from table 0x6B0.

The reference firmware main image starts at file offset 0x80000 with runtime base
zero. File coordinates below must subtract 0x80000 to obtain runtime addresses.

| API | Table offset | Reference file offset | Inferred interface |
| --- | --- | --- | --- |
| open | 0xC18 | 0x2553C0 | path, flags (2 for existing read/write) |
| close | 0xC1C | 0x255354 | descriptor |
| read | 0xC20 | 0x25543C | descriptor, buffer, byte count |
| write | 0xC24 | 0x2555A0 | descriptor, buffer, byte count |
| seek | 0xC2C | 0x255FC0 | descriptor, offset, origin |

The open wrapper adds the existing-file flag 0x100. The underlying function at
0x25C584 separates low access bits from create 0x400 and truncate 0x200. The probe
passes 2, never create/truncate. It does not use slot 0xC28 (a different, wider seek
interface). Function identities and argument meanings were inferred by static
disassembly; device acceptance is still required.

`probes/marker.s` is newly written ARM assembly. The builder appends a unique marker,
two bounded paths, and five 16-byte function prefixes. Before calling anything, the
probe checks pointer range/alignment and all prefixes; mismatch returns immediately.
It replaces payload bytes [16,588), preserving the program header, outer package
header, size, and all remaining bytes. Original FreeDraw code is not called by the
probe. It returns zero to the loader; this return behavior awaits device confirmation.

The app can mark only an already-present exact 64-byte sentinel. A successful
`DX3-PROBE-EXECUTED` marker with the build's nonce would provide evidence for native
execution. A pending marker is inconclusive: loader rejection, API mismatch, storage
path mismatch, or I/O failure could each cause it. The owner must separately report
launch/menu behavior. Restore the official package after collecting the observation.

## Outstanding work

1. Native marker execution was confirmed physically and FreeDraw was restored;
   see the 2026-11-26 devlog and recorded nonce observation.
2. Brick Breaker is built, emulated, and broadly accepted by the owner as working.
3. The resource branding patch did not visibly change the icon. Investigate the
   system catalog before further branding or independent-ID experiments; see `LAUNCHER.md`.

This is a local research path, not an official SDK or a firmware flashing procedure.

## Graphics and input inferred for Brick Breaker

The stock app's memory configuration contains four 0x8000-byte buffers. Layer
descriptors are `{int16 width,height,format,reserved; pointer pixels}` with values
128,128,4,0 and the corresponding buffer. Stock copies use 0x2000 words, confirming
32,768 bytes per layer. Clear uses 0x8000 for format 4, consistent with transparent
RGB1555; game pixels use RGB555 with the transparency bit clear. Physical colour
order remains to be accepted.

API slots used are listed by `GAME_APIS` in `build_game.py`; each of the 17 functions
gets a 16-byte prefix check before any API call. Calls mirror stock setup/cleanup:
0x12C0 memory setup, 0x12B4 buffer lookup, 0x235C graphics setup, 0x2398 layer setup,
0x23BC layer clear, 0x2360 mode, 0x2384 context, 0xF10 context flag, 0x19FC app-service
setup, 0x172C event flush, 0x2C18 activity, 0x1724 event poll, 0x17D0 event translation,
0x2368 present, 0x1250 delay, and 0x1F1C/0x1A20 cleanup (the complete list has 17;
app-service and cleanup names are semantic inferences). The native builder is the
authoritative enumeration; these descriptive names are not vendor symbols.

Touch events 0x31xxxxxx and 0x33xxxxxx carry X in low 12 bits and Y in the next 12,
matching FreeDraw's drawing handler. The game treats 0x31 as press and 0x33 as move,
and validates both coordinates below 128. Stock 0x30 handling clears drawing state
and is treated as release. Home low code 0x10E returns 0xF0A10000; Camera 0x104 returns
0xF0A00002, matching FreeDraw. System events in class 0xF are returned to the loader.
Exact hardware event sequencing is still a physical-test concern.

## Native swipe events (2048 correction)

The owner reported 2048 swipes did not work. Tracing the reference firmware's
touch producer at file 0x238F6C/0x238FB0 shows it calls the classifier at 0x237D44
with axis selectors 4/5 before falling back to a 0x33 movement report. When a
gesture is recognized, the raw movement report is replaced. The classifier emits
0x34 right, 0x35 left, 0x36 down, 0x37 up in the high byte. Its low fields contain
distance and region identity rather than coordinates. The translation API at
0x17773C calls an identity function in this reference, so these events reach apps.

`verify_touch_firmware.py` executes that actual ARM classifier, including its
rectangle helper, with bounded synthetic configuration and touch state. Four
80-pixel gestures produce 0x35001050, 0x34001050, 0x37001050, 0x36001050 for
left/right/up/down. `research/2048-swipe-failure.json` records that the original
two-game binary ignores all four. Vibes now routes these event types to an optional
app swipe callback, forwards release as a distinct phase, and prevents duplicates
when both raw and classified reports arrive. Brick Breaker ignores release/swipe
callbacks and retains its accepted press/move behavior. The complete firmware
event-loop regression uses the real classifier's output, not hand-assumed codes.
These are reference-code checks, not captured events from the physical sensor.

## Physical press/release trace (2026-11-27)

The input recorder produced eight events with no drops, capture SHA-256
`97d03713bc6ad87af650c0a8f3b9c1cf01259a249013c393a91634244dfe2e23`.
The exact owner-device words and their original frame numbers are preserved in
`fixtures/2048-touch-20261127.json`. Raw and translated words match throughout.
Two gestures are `3106a066 -> 30005073` and `31041073 -> 30079061`: start/end
positions (102,106)->(115,5) and (115,65)->(97,121). A stationary tap follows.
There are no 0x33 movement or native 0x34..0x37 gesture reports in this capture.

Thus 0x30 has useful release coordinates, in the same low-12-bit X / next-12-bit
Y layout as press. The previous implementation threw them away before cancelling
the gesture. The new handler evaluates that endpoint with the existing 18-pixel
threshold/dominant-axis rule, deduplicates any earlier move, then cancels tracking.
This does not imply every physical swipe lacks movement reports; Brick Breaker
paddle sliding was separately confirmed by the owner. Actual captured evidence
supersedes the earlier assumption that native classifiers must supply 2048 moves.

`verify_release_input.py` replays the exact event words/order with idle gaps
removed, reproducing zero moves on the old binary and two on the corrected binary.
It also covers all four press/release directions and lifecycle/deduplication edge
cases. The normal corrected build excludes temporary tracing and file API calls.

## Held movement configuration (2026-11-28)

The pinned reference exports touch-region getter `0x2ca0` -> runtime `0x1b6bcc`
and setter `0x2c90` -> `0x1b6c7c`. The getter writes a 32-bit count to its argument
and returns the persistent descriptor pointer. The setter takes pointer/count,
temporarily suspends touch processing, flushes the queue, stores the new table,
recomputes its selector mask, and restores processing. Descriptors are 24 bytes:
selector/padding at 0/1; signed 16-bit x/y/width/height/delay/hold/padding at 2..14;
32-bit distance threshold and event value at 16/20.

Selector 0 enables raw `0x33` movement. The movement filter at runtime `0x1b7290`
requires an enabled selector, an in-region coordinate, elapsed time at least the
descriptor delay, and either axis delta greater than its distance threshold.
Zero delay/distance therefore reports every changed integer coordinate. Its
caller, the actual touch processor `0x1b89f8`, still supplies normal `0x31` press
and `0x30` release. The application polls its event queue each frame and uses the
latest held sample before rendering; it does not poll guessed sensor globals.

`verify_continuous_touch.py` executes those reference routines with bounded
synthetic sensor/queue/timer services. An empty table reproduces press/release
without movement. Registering BITFALL's descriptor produces held moves, reversals
and release; restoring the prior table restores the old filtering. This is not a
physical capture. The Vibes verifier also routes those generated events through
the compiled app loop and checks table restoration for every exit route.
