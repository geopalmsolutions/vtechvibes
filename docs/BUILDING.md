# Building and verification

The repository is named `vtechvibes`. Its existing development checkout is
`C:\dev\vtech-dx3`; paths in the tools resolve relative to the checkout, so
clones can use another directory. Historical local build paths in the evidence
documents refer to ignored files on the development machine, not Git downloads.

## Source checks from a fresh clone

Python 3.12 and Git are required. `requirements-research.txt` pins the tooling,
including Zig/Clang 0.13.0, Unicorn, Capstone and Pillow.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-research.txt
.\.venv\Scripts\python.exe scripts/check_source.py
```

The check audits Git-visible paths, parses all Python and JSON sources, and
compiles three C configurations for ARM926EJ-S: standalone Brick Breaker,
normal Vibes and Vibes with the temporary input recorder. Temporary zero-valued
headers stand in for private API signatures and the recorder token **only for
compilation checks**. Object files and compiler caches are removed afterward.
There is no linking, package generation or device access. This check does not
establish API compatibility, game rules or physical behavior.
CI needs only `ziglang==0.13.0`; the other pinned packages support local research
and full verification. CI runs on Linux and Windows without private inputs.

## Private inputs for a complete build

The builder intentionally requires exact known inputs. Supply them locally;
do not add them to Git or attach generated packages to releases.

| Input | Local path | Required SHA-256 |
| --- | --- | --- |
| Owner's official FreeDraw package | `research/freedraw/58-549000-200-707.kpa` | `254c0b5f6a290d0d9233c685bcd66d17b284a8d8177b86e822760df19d6f0b44` |
| Reference firmware for API signatures and emulation | `research/firmware-reference/APP_DATA.BIN` | `d0fe892b6b63a896c799c6f1ce1b97cad7d0e1348d7545255c8de5c081ad1f9a` |
| Exact predecessor for the accepted relative-control build | `research/vibes-20261128T160949Z/58-549000-200-707.kpa` | `cc79e1338f28e8906becdecfeede1d87aa9e72b2e8aae3f4232064a7e7eaec2b` |

The FreeDraw input is owner-installed through Learning Lodge. Firmware provenance
is documented in [REVERSE_ENGINEERING.md](REVERSE_ENGINEERING.md). The predecessor
is a private development artifact, not a public download. A source-only clone can
run the source checks, but cannot reproduce the complete package without these
inputs. There is no generic first-install bootstrap in this repository.

`build_vibes.py` pins `PARENT_BUILD` and `PARENT_SHA256` to the predecessor used
for the accepted build. A subsequent update must deliberately advance that pin
to the observed installed package while retaining historical validation hashes.
Do not loosen a hash check to make an unknown package pass. This initial source
publication preserves the accepted runtime and builder source unchanged.

## Complete local verification

```powershell
.\.venv\Scripts\python.exe build_vibes.py
.\.venv\Scripts\python.exe verify_vibes.py research\vibes-TIMESTAMP
```

The builder prints a new timestamped directory. It validates the baseline,
generates guarded API signatures, compiles freestanding ARM C, checks the linker
allocation and preserves unrelated package resources. Output includes the
program, package, symbols, source hashes and build metadata under `research/`.

The 47-group verifier executes the actual ARM program with simulated firmware
services, exercises both reference icon readers and the reference touch path,
and retains Brick Breaker, 2048 and BITFALL regressions. Source or verifier
changes need a fresh matching build before staging. Physical acceptance remains
separate from these checks. The historical `physical_acceptance: false` in a
staging record is not rewritten after an owner report; a separate acceptance
record preserves that report.

## Device operations

The installation scripts use Windows volume APIs and target the development
watch's volume label/type and serial `537137172`. They are not a general-purpose
installer for an arbitrary device. The drive letter must be rediscovered live.

```powershell
.\.venv\Scripts\python.exe device_vibes.py check research\vibes-TIMESTAMP --drive D:/
.\.venv\Scripts\python.exe device_vibes.py stage research\vibes-TIMESTAMP --drive D:/
.\.venv\Scripts\python.exe device_vibes.py check research\vibes-TIMESTAMP --drive D:/
```

`check` reads the device and writes only local evidence. `stage` requires the exact
predecessor and matching complete verification, saves `device-before.kpa`, replaces
only the existing Vibes package, and verifies read-back. An environment with
sandboxed device writes also requires its normal escalation. The current accepted
package is already installed on the development watch; repeating an installation
with an obsolete predecessor intentionally fails.

`device_vibes.py revert <build> --drive <drive>` restores that build's exact
immediate predecessor after checking its staging record and device identity.
This is app-package rollback; a USB-file backup does not include hidden firmware.

## Repository contents

Commit source, original artwork, text fixtures and maintained documentation.
Keep `research/`, `backups/`, virtual environments, packages, firmware, executable
artifacts and credentials local. The Git ignore rules and source audit enforce
that boundary. There are no vendor binaries or device backups in the initial
repository, and no watch installation runs in CI.
