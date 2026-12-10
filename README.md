# M-Film for the PowerShot ELPH 360 HS

An experimental port of [HNGSeries M-Film](https://github.com/HNGSeries/mfilm-canon-film-simulation), pinned at v0.2.5, to CHDK on the Canon ELPH 360 HS / IXUS 285 HS, firmware GM1.00C. Full upstream feature and visual parity is the objective.

**CHDK boot, controls and capture are physically confirmed by the user. M-Film is not yet ready to run on the camera.** The complete original film OS and image pipeline work on the host, including all 68 film definitions/tables, original fonts/artwork/animations, darkroom code and JPEG encoder. Fifteen host tests pass, including byte-for-byte comparisons of all 29 scripted UI scenes against an independently built upstream reference.

The main blocker is memory: the camera has **1,087,704 bytes of initial free heap**, with maximum contiguous allocation still unknown. Current host probes peak at **1.85 MB for the shelf** and **5.59 / 19.69 / 36.59 MB for Small / Medium / Large development**. The current implementation does not fit. Work is focused on bounded/tiled working stores and streaming while preserving final resolution, algorithms and effects.

## Current evidence

| Area | Status |
|---|---|
| Experimental CHDK 1.5.0-5560/100c | User physically verified autoboot, splash, ALT/menu navigation, RAW/DNG configuration and capture |
| Capture files | Simultaneous JPEG + DNG confirmed; DNG 1.3, 5344 × 3950, 12-bit, 21,108,800 samples, 31,663,200-byte RAW payload; metadata/packed decode passed |
| Physical memory | Free heap 1,087,704 bytes; CHDK 132,440 bytes at 0x2F6598; largest contiguous block unknown |
| Physical benchmarks | CPU, screen, memory, text and SD results recorded in [HARDWARE.md](HARDWARE.md); they are not application FPS or development-time predictions |
| Host | Original simulator/developer reused; strict DNG ingress, bounded allocation accounting, stage telemetry, protected RAW filesystem and persistent state codec implemented; 15 tests pass |
| Target baseline | Historical CHDK source plus traced 100c port cross-builds successfully; supplied binary/source equivalence remains unproven |
| M-Film target module | Complete engine + initial HAL compile to ARM objects/ELF; loadable FLT conversion is blocked by compiler-helper ARM/Thumb interworking |
| In-camera M-Film | Rendering, module lifecycle, actual development, capture/roll integration and memory fit remain pending |
| CI | Latest observed runs were cancelled; no remote passing CI result is claimed |

Hardware reports are user-supplied physical evidence, identified as HW-USER-001/002/003 in [audit/](audit/). No code has been executed on the camera by this agent. PTP, custom rendering and in-camera image development remain unverified.

## Build and test on a computer

Requires Git, make, a C99 compiler and Python 3.12. All output stays under build/.

```sh
python3 -m venv build/venv
build/venv/bin/pip install -r requirements.txt
python3 tools/stage.py --fetch
make host
make fetch-assets
make assets PYTHON=build/venv/bin/python
make check test PYTHON=build/venv/bin/python
```

The host adapter is `build/host/sim`; the CR2/DNG developer is `build/host/develop`. Scripted UI scenes and the independent original reference binaries are under `build/reference/ml-dev/filmos/sim`. This is an executable host prototype; a standalone interactive desktop UI is still pending. See [PORTING.md](PORTING.md) for asset paths and short mock-card path requirements.

```sh
# Reproduce host allocation measurements at the confirmed sensor geometry
build/venv/bin/python tools/profile_memory.py
python3 tools/performance_budget.py

# Cross-build the CHDK baseline; never install or flash
python3 tools/build_target.py --fetch
```

The experimental `make module` target currently records the FLT interworking failure. It must not be treated as an installable M-Film build. Build binaries, downloaded toolchains, camera images and boot backups are excluded from Git.

## Engineering records

- [STATUS.md](STATUS.md): current implementation, evidence, blockers and next work.
- [PARITY.md](PARITY.md): source-traceable requirements, implementation/test status and limitations; counts derive from the pinned source.
- [HARDWARE.md](HARDWARE.md) and [MEMORY.md](MEMORY.md): physical reports, stage allocation measurements, transfer-only budgets, and RAW/ARAM/EXMEM ownership constraints.
- [ARCHITECTURE.md](ARCHITECTURE.md) and [SPEC.md](SPEC.md): reuse boundary and full-parity acceptance.
- [PORTING.md](PORTING.md) and [TESTING.md](TESTING.md): reproducible builds and host/physical validation.
- [THIRD_PARTY.md](THIRD_PARTY.md): GPL code, OFL fonts and separate CC BY-SA table attribution.

The upstream checkout, supplied archives and boot backups remain unchanged. Camera execution, SD changes, raw-disk access and flashing require explicit authorization. Milestone commits are pushed to [abdillahinur/mfilm-powershot](https://github.com/abdillahinur/mfilm-powershot) under the user's Git identity.
