# Launcher findings and execution alternatives

On 2026-11-26 the owner reported that the branding patch did not visibly change
the icon. A fresh read of D: (VTech 5490, serial 537137172) still matched the exact
branded package SHA-256 `71668133364773a0498259f6c5caa6ca87af06c749b7a693ca41b79ff1d6a1f9`.
This rules out simple loss/replacement of the installed file at observation time.
The owner then confirmed that the name changed to Brick Breaker while the icon
stayed Free Draw. Subsequent analysis identified a separate 0x801A BGRA icon bank
in the package, traced its reference firmware readers, and produced a corrected
patch. See `BRANDING.md`. The pre-Vibes installed hash was
`57c3c15a6f92afc850a40c6ae3dd3c1b20c30ea6772fcdfd8a9b6dcfe2bb7a3a`;
physical icon acceptance remains pending.

## Static and emulated evidence

Reference `research/firmware-reference/APP_DATA.BIN` is pinned to SHA-256
`d0fe892b6b63a896c799c6f1ce1b97cad7d0e1348d7545255c8de5c081ad1f9a`.
Its exact firmware version has not been matched to the watch. This investigation
read that local reference and the installed package; it made no device writes.

- File offset 0x2E8520 contains five 18-byte package-ID entries, following a
  `VTSys/Console/dl.c` diagnostic string. Their suffixes are 707, 311, 309, 318, 305.
- Function at file 0x19BDBC / runtime 0x11BDBC copies this 90-byte table, compares
  each 17-byte ID to the current app identifier, and records a corresponding slot
  at offsets 0x1C, 0x20, 0x24, 0x28, or 0x2C.
- `research/check_catalog.py` emulates this routine with simulated memcpy, comparison,
  and slot-recording dependencies. All five known IDs were recognized; the invented
  `58-549000-200-999` was not. Evidence: `research/branding-analysis/catalog-recognition.json`.
  This is a bounded routine experiment, not a complete loader or physical test.
- English firmware strings at file 0x25AED75 and 0x25B1E8A include Free Draw, followed
  by Farm Keeper, Master Class Math, Monster Identity, and Super Snowboard. They are
  separate from the English strings changed in the downloadable package.
- The exposed `VTE_DATA/LL` directory currently contains only the app KPA. No separate
  launcher icon file was found there. This does not exclude an internal cache.

The earlier inference that this catalog explained the failed branding was too
broad. The name change worked, and a different package resource bank contains the
icon textures. The catalog recognition evidence still stands, but does not imply
that display names/artwork are fixed. The reference icon reader selects bank 0x801A;
the 32/86-pixel RLE images from bank 0x8008 were the wrong targets. Do not infer
that a successful name/icon change creates an independent package identity.

## What is and is not established

| Path | Evidence and limitation |
| --- | --- |
| Native app under FreeDraw identity | Physically proven: marker and usable Brick Breaker. The original drawing code is replaced, not used as a game engine. |
| Another existing download identity | Five identities exist in the reference catalog. Replacing another app is plausible but has not been tested. |
| Custom multi-game menu within the working app | Implemented as Vibes with Brick Breaker, 2048 and an extensible compiled registry. ARM navigation checks and physical acceptance are tracked in `VIBES.md`. |
| New independent top-level entry | Unproven. Needs launcher registration/catalog investigation beyond app-internal assets. |
| Custom startup or replacement firmware | Unproven. There is no qualified flashing/recovery procedure in this project. |

Current community material is research, not device qualification. The
[Kidizoom Unleashed README](https://github.com/HowToFix12342/Kidizoom-Unleashed-CFW)
describes its tools as unreleased and lists DX2 support. The
[KidiCFW README](https://github.com/awesomecfw/KidiCFW) makes exploit claims but
does not establish a working independent launcher on this owner's DX3. Previously
compared KidiCFW sample files differed by a small header string; those bytes alone
did not establish an exploit. Public claims do not replace inspected artifacts
and owner-observed behavior.
