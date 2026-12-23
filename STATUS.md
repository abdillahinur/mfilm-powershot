# Living status

Updated 2026-12-23. Experimental FLT conversion and export resolution passed locally. Full parity, memory fit, and camera application validation remain pending.

## Completed evidence

- **HW-USER-001:** the user physically verified CHDK 1.5.0-5560/100c autoboot, splash, ALT/menu navigation, RAW/DNG configuration, capture and simultaneous JPEG+DNG. DNG 1.3 metadata/packed-data decoding passed: 5344×3950, 12-bit, 21,108,800 samples, 31,663,200 RAW payload bytes. See audit/hardware.json. These results cover the existing experimental CHDK build.
- **HW-USER-002/003:** hard initial free heap **1,087,704 bytes**, CHDK size 132,440 bytes, load address 0x2F6598. Largest contiguous allocation remains unknown. Physical CPU/screen/memory/text/SD benchmark rates are recorded unchanged in audit/benchmark-hardware.json; they are not M-Film FPS/development estimates.
- Added bounded per-stage allocation telemetry, including port allocation-header charges, denied allocations and independent contiguous-block limits. Synthetic confirmed-size host profiles show S/M/L peaks of roughly **5.59 / 5.82 / 5.92 MB** and shelf peak **986,332 bytes**. Small development fails at a **4,147,200-byte sums allocation** under the camera ceiling. The initial implementation does not fit; lower output resolution or omitted effects are not accepted workarounds. See MEMORY.md and audit/memory-profile.json.

- Locked M-Film v0.2.5 commit/tree and inventoried all 370 tracked files, including binary hashes, code symbols, strings, documentation headings, 68 complete film parameter records, 27 settings, 29 menu items and 29 scenes.
- Archived release metadata (24 releases, including historical desktop binary releases) and supplied CHDK ZIP metadata/notes; hashed both boot files without changing them.
- Located canonical CHDK repository and forum provenance. Staged historical r5560 plus the imported 100c source at r6092, explicitly distinct from binary-equivalent source.
- Built the unmodified complete host simulator, development reference, ARM unaligned-load reference, synthetic CR2 generator and grain test. Compiler produced two upstream float-promotion warnings in graintest.
- Fetched all 59 external LUT inputs and passed their upstream SHA checks.
- Generated all 68 exact film tables: 53 LUT-derived, nine spektrafilm, six original looks (no `--plain` fallback).
- Added bounded heap accounting, CRC/generation-based two-slot state codec, host filesystem RAW protection and simulator/developer adapters.
- Passed host regression: all 29 scene frame/palette sequences match independently built unmodified upstream byte-for-byte; original grain tests pass; state tests cover 512 torn-write lengths and 512 corruptions, generation wrap, invalid bounds and memory admission.
- Added strict 12/16-bit, little/big-endian, single-strip DNG ingress into the original development pipeline. Five DNG tests pass, including exact packed-sample recovery, malformed metadata rejection, identical 12/16-bit development and a CR2/DNG bridge within 4/4096 in linear light. These are synthetic tests, not camera calibration evidence.
- Cross-built CHDK r5560 + r6092 100c source with the SHA-pinned GCC 10 toolchain. `fir` completed and generated local DISKBOOT.BIN; this is not an M-Film-integrated or hardware-validated firmware. Tracked compatibility patches select ARMv5TE/common symbols and remove an obsolete loader linker flag.
- Root `.git` is read-only under workspace policy. Milestone commits use `build/history.git` with this directory as work tree; original Git metadata stays unchanged.

- Landscape DNG enlargements reread source rows and retain one row of integer sums. All eight S/M/L BMP, JPEG and zoom files on the confirmed-size synthetic fixture matched the previous resident adapter byte for byte. This comparison measures the memory change; CR2 and portrait DNG retain the original band store.

## Resume point

Implementation resumed after the user requested it. Public repository: https://github.com/abdillahinur/mfilm-powershot. The two verified milestones preceding the pause were `10761b5` (audit) and `03b6fed` (host/DNG). The last full host run passed 11 tests. The latest target driver also completed a CHDK baseline build successfully. The latest public CI run checked December 23 was [cancelled](https://github.com/abdillahinur/mfilm-powershot/actions/runs/48459405518).

The checkpoint adds a SHA-verified toolchain installer for macOS ARM64/Linux x64, a repeatable CHDK baseline build driver/report, staged CHDK compatibility patches, LUT cache preservation across restaging, and a CI workflow. A passing remote CI run remains pending. These build/CI changes need review on resume. In particular, ensure fresh upstream clones are checked out at the audited pin before running tools/audit.py when upstream HEAD has advanced.

A small unchanged MIT printf implementation at mpaland/printf commit `2b2507fbfffe16103d5b97182787b037fbb58cc6` now supplies bounded formatting in the experimental module ELF. Its original LICENSE is retained. The initial CHDK HAL covers files, palette/display mapping, keys, memory admission and state slots. Capture-setting overrides, logs, resident capture/HUD integration and power/backlight behavior remain incomplete.

The current host suite passes **17 tests**. It includes same-byte stamped S prints and JPEGs for all 68 film stocks on a synthetic CR2, the original 29 scene comparisons, DNG tests, state/torn-write checks, confirmed-heap refusal and per-stage telemetry, display mapping and fresh-clone pin preservation. The parity generator now checks its JSON/Markdown output for staleness.

Next resume: first replace the large preview sums, linear/RGB stores, large-print bands and UI caches with bounded exact stores while preserving all output sizes/effects; measure each replacement against the unrestricted reference. The shelf now recomputes the original backdrop and paints one original canister texture at a time. The ceiling-limited host shelf replay matches upstream with zero denied allocations. Fade snapshots store lossless literals and four-row backreferences. Load peaks at 999,434 bytes and prints at 932,820 bytes before target overhead. Capture/roll integration remains open.

On the next requested resume: establish CI results; update parity rows with the existing test evidence; implement and test CHDK module/HAL compatibility; implement capture/roll persistence/log integration; add host demonstration and remaining regression suites; measure memory and prepare diagnostics. Keep physical tests pending until authorized.

## Blockers / limitations

- Canonical SVN anonymous access returned 401; mirrored SVN history is available. Supplied 5560 binary/source equivalence is unproven, and multiple forum builds share that number.
- DNG ingress is implemented locally; the lab resolves logged DNGs and same-number DCIM folder alternatives in host fixtures. Capture-time logging and non-DCIM RAW locations remain open. Unsupported correction opcodes, non-D65 matrices, nonidentity calibration, nonunit analog balance, unsupported CFA/orientation, multi-strip/compressed layouts and crops wider than 3:2 fail explicitly. For the CHDK constant-zero opcode the decoder averages original, nonzero same-CFA diagonal neighbours two sensor sites away, including available neighbours at edges. An unrecoverable neighbourhood fails development. Synthetic 12/16-bit tests compare every corrected sample and preserve input bytes. Physical correction quality is unverified.
- Original platform marks one palette stub as guessed, disables firmware CRC, and copies its color matrix from IXUS175. Those limitations require physical evidence, not assumptions.
- Total free heap and synthetic hardware/SD benchmark rates are confirmed. Largest contiguous block, actual processing throughput, random-seek/flush latency, PTP, custom rendering, port capture-hook lifetime and in-camera M-Film development remain unverified.
- Physical module loading, rendering and development remain unverified.
- Magic Lantern resident capture/playback/HUD hooks need CHDK integration beyond a standalone module.
- Darkrooms is closed source, absent from upstream; PowerShot DNG import is unknown. Binary releases cannot provide its source or prove interoperability.
- Docker daemon is unavailable. A local, SHA-pinned ARM compiler is available as an independent cross-build route.

## Authorization boundary

The user subsequently authorized ongoing pushes as their GitHub account and selected a **public** repository. Authenticated account: `abdillahinur`; Git author: Abdillahi Nur. No firmware flash, raw disk access, SD-card changes, camera commands, or camera scripts have occurred. Original source and boot backups stay unchanged.

## Current checkpoint validation

- `make check`: pinned-tree inventory and 645-row parity output are current.
- `make test PYTHON=build/venv/bin/python`: 15 tests pass; UI frame/palette equality remains unchanged after profiling hooks.
- `tools/profile_memory.py`: confirmed-size synthetic S/M/L and representative UI allocation profiles recorded; neither shelf nor development fits the initial heap. Contact-sheet/populated-gallery memory and isolated target LUT/grain timing still need measurement.
- The pinned ARM toolchain and elf2flt produced a 233,280-byte module. fltdump read the revision-10 header and platform 12989. See audit/module-build.json.
- Hardware/README/architecture/parity/memory records reflect HW-USER-001/002/003. No extra pool or native RAW workspace is assumed.
- All further implementation is paused until the user asks to continue.
