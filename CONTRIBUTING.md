# Contributing

Read [AGENTS.md](AGENTS.md), [architecture](docs/ARCHITECTURE.md) and
[building instructions](docs/BUILDING.md) before changing the project.

Run `python scripts/check_source.py` with the pinned Zig Python package installed.
For gameplay, firmware integration or package changes, also run the affected
native checks and the complete 47-group verifier with the private local inputs
before a watch installation. Report source checks, emulation, installation
read-back and owner-observed behavior separately.

Keep each game's state and rules in its own `game/` module. Register new compiled
apps through the interface documented in [VIBES.md](docs/VIBES.md). Preserve
bounded framebuffer writes, API guards, predecessor checks and input cancellation
on pause or piece changes. Game code does not write saves or firmware.

Update the maintained controls/build documentation when behavior changes and
append material results to `docs/DEVLOG.md`. Preserve historical evidence.
Do not commit private device files, generated packages, proprietary samples,
credentials or caches. Include the checks you ran and any physical behavior still
awaiting confirmation in a pull request.
