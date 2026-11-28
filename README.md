# vtechvibes

**Vibes** is a native app launcher for the **VTech KidiZoom Smartwatch DX3**
(USB label `VTech 5490`). It bundles three games in a small ARM application:

| App | Play |
| --- | --- |
| Brick Breaker | Tap to launch; slide to move the paddle. |
| 2048 | Swipe in four directions to slide and merge equal tiles. |
| BITFALL | Slide relatively to position falling pieces; swipe up to rotate and down to drop. Clear rows for points. |

Use **Prev / Next** to choose a game, then tap its card. **Home** pauses a game
and returns to Vibes; reopen the card to resume. Home from the menu exits to the
watch. Sessions live in memory and end when Vibes exits.

BITFALL has a centered, full-height 6x12 board and a score along the left edge.
Touching down holds the piece's current position. Slide left/right to move it,
lift, then swipe up/down anywhere to rotate/drop without snapping sideways.
It is one geometric row-clearing game, without Binary, Math or Words modes.

## What is included

- Native C launcher, games, rendering and guarded firmware integration in `game/`.
- Python build, package-analysis and ARM-emulation verification tools.
- Original icon artwork, a recorded touch-event regression fixture and development documentation.
- A public source check that runs without proprietary device files.

Vibes uses the owner's existing FreeDraw application slot. Apps are compiled into
one package; it does not discover arbitrary app files or replace the watch OS.
Vendor firmware, FreeDraw packages, device backups and generated packages are
excluded from this repository. Full packaging needs the exact private inputs
described in [Building and verification](docs/BUILDING.md).

## Development

Use Python 3.12 and Git. From a fresh checkout on Windows:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-research.txt
.\.venv\Scripts\python.exe scripts/check_source.py
```

On Linux/macOS, use `python3.12` and `.venv/bin/python` instead. The public check
parses Python/JSON, audits the source-file boundary, and compiles native C
for ARM with Zig 0.13.0. It produces no watch package and does not test hardware.
GitHub Actions runs this check on pushes and pull requests.

With the private build inputs present, the complete local verification is:

```powershell
.\.venv\Scripts\python.exe build_vibes.py
.\.venv\Scripts\python.exe verify_vibes.py research\vibes-TIMESTAMP
```

Use the directory printed by the builder. Installation is a separate, bounded
operation with exact volume, predecessor, source and verification checks.
The current installer is deliberately tied to the development watch; see
[Building and verification](docs/BUILDING.md) before using device commands.

## Verified status

The three games have owner-observed physical play/input confirmation. The owner
accepted BITFALL's layout and its corrected relative controls on 2026-11-28.
The accepted local build is `research/vibes-20261128T173623Z/`: all 47 ARM/package
verification groups passed, installation read-back matched, and the program uses
17,060 of 32,424 available initialized bytes. Those private artifacts are not in
Git; [Vibes evidence](docs/VIBES.md) and the [development log](docs/DEVLOG.md)
record their identifiers and the scope of acceptance.

Independent top-level app registration, power-on boot and general compatibility
with other watch models are not established. The visible system-icon appearance
and broader physical timing/pause behavior retain their separate test status.

## Documentation

- [Build inputs, verification and installation](docs/BUILDING.md)
- [Vibes controls and adding an app](docs/VIBES.md)
- [BITFALL rules and touch behavior](docs/BITFALL.md)
- [Architecture and evidence boundaries](docs/ARCHITECTURE.md)
- [Package reverse engineering](docs/REVERSE_ENGINEERING.md)
- [Launcher/catalog findings](docs/LAUNCHER.md)
- [Contributing](CONTRIBUTING.md)

This is an independent owner-developed project; it is not an official VTech product.
