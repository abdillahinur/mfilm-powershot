# M-Film for the PowerShot ELPH 360 HS

An experimental full-parity port of HNGSeries M-Film v0.2.5 to CHDK on the Canon ELPH 360 HS / IXUS 285 HS, firmware GM1.00C.

**Camera compatibility is unverified. This is not yet a complete port.** The host builds the original film OS and image pipeline, with 68 profiles and the original artwork, fonts, animations, darkroom and JPEG encoder. Camera DNG ingestion, lifecycle integration and memory/display validation are tracked explicitly.

Start with [STATUS.md](STATUS.md), [PARITY.md](PARITY.md), [PORTING.md](PORTING.md), and [TESTING.md](TESTING.md). [SPEC.md](SPEC.md) defines acceptance; [ARCHITECTURE.md](ARCHITECTURE.md) describes the reuse boundary; [HARDWARE.md](HARDWARE.md) records source evidence and physical unknowns; [THIRD_PARTY.md](THIRD_PARTY.md) preserves attribution.

```sh
make host
make fetch-assets
make assets PYTHON=build/venv/bin/python
make test PYTHON=build/venv/bin/python
```

Create the local Python environment using PORTING.md first. Build and test outputs stay in build/. Nothing installs to camera media. The original upstream checkout and boot backups remain unchanged.
