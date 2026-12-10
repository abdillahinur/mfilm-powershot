# Living status

Updated 2026-12-09. **Checkpoint saved; work paused at the user’s request.** Objective: full upstream parity; **not achieved**. Hardware: **CHDK boot/menu/capture/JPEG+DNG and RAW decode confirmed by the user; M-Film-specific checks pending**. Agent camera execution remains unauthorized.

## Completed evidence

- **HW-USER-001:** the user physically verified CHDK 1.5.0-5560/100c autoboot, splash, ALT/menu navigation, RAW/DNG configuration, capture and simultaneous JPEG+DNG. DNG 1.3 metadata/packed-data decoding passed: 5344×3950, 12-bit, 21,108,800 samples, 31,663,200 RAW payload bytes. See audit/hardware.json. These results cover the existing experimental CHDK build.
- **HW-USER-002/003:** hard initial free heap **1,087,704 bytes**, CHDK size 132,440 bytes, load address 0x2F6598. Largest contiguous allocation remains unknown. Physical CPU/screen/memory/text/SD benchmark rates are recorded unchanged in audit/benchmark-hardware.json; they are not M-Film FPS/development estimates.
- Added bounded per-stage allocation telemetry, including port allocation-header charges, denied allocations and independent contiguous-block limits. Synthetic confirmed-size host profiles show S/M/L peaks of roughly **5.59 / 19.69 / 36.59 MB** and shelf peak **1.85 MB**. Small development fails at a **4,147,200-byte sums allocation** under the camera ceiling. The initial implementation does not fit; lower output resolution or omitted effects are not accepted workarounds. See MEMORY.md and audit/memory-profile.json.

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

## Resume point

Implementation resumed after the user requested it. Public repository: https://github.com/abdillahinur/mfilm-powershot. The two verified milestones preceding the pause were `10761b5` (audit) and `03b6fed` (host/DNG). The last full host run passed 11 tests. The latest target driver also completed a CHDK baseline build successfully. The first remote CI run was cancelled; it provides no passing or failing build evidence.

The checkpoint adds a SHA-verified toolchain installer for macOS ARM64/Linux x64, a repeatable CHDK baseline build driver/report, staged CHDK compatibility patches, LUT cache preservation across restaging, and a CI workflow. CI has not yet been observed remotely and must not be described as passing. These build/CI changes need review on resume. In particular, ensure fresh upstream clones are checked out at the audited pin before running tools/audit.py when upstream HEAD has advanced.

A small unchanged MIT printf implementation at mpaland/printf commit `2b2507fbfffe16103d5b97182787b037fbb58cc6` now supplies bounded formatting in the experimental module ELF. Its original LICENSE is retained. The initial CHDK HAL covers files, palette/display mapping, keys, memory admission and state slots. Capture-setting overrides, logs, resident capture/HUD integration and power/backlight behavior remain incomplete. A successful FLT module build is still blocked; no module has been loaded.

The current host suite passes **15 tests**. It includes the original 29 scene comparisons, DNG tests, state/torn-write checks, confirmed-heap refusal and per-stage telemetry, display mapping and fresh-clone pin preservation. The parity generator now checks its JSON/Markdown output for staleness.

Next resume: first replace the large preview sums, linear/RGB stores, large-print bands and UI caches with bounded exact stores while preserving all output sizes/effects; measure each replacement against the unrestricted reference. The host shelf currently returns normally after 307 denied allocations at the confirmed ceiling, so completion alone is not a visual-parity pass. Finish module interworking/export checks, DNG bad-pixel/discovery handling and capture/roll integration afterward. The temporary module-link investigation found that old elf2flt rejects direct Thumb calls to ARM compiler floating-point helpers; no guessed firmware API was substituted.

On the next requested resume: establish CI results; update parity rows with the existing test evidence; implement and test CHDK module/HAL compatibility; finish DNG discovery and bad-pixel correction; implement capture/roll persistence/log integration; add host demonstration and remaining regression suites; measure memory and prepare diagnostics. Keep physical tests pending until authorized.

## Blockers / limitations

- Canonical SVN anonymous access returned 401; mirrored SVN history is available. Supplied 5560 binary/source equivalence is unproven, and multiple forum builds share that number.
- DNG ingress is implemented locally; lab filename discovery and real capture integration still need DNG support. Unsupported correction opcodes, non-D65 matrices, nonidentity calibration, nonunit analog balance, unsupported CFA/orientation, multi-strip/compressed layouts and crops wider than 3:2 fail explicitly. The CHDK zero-bad-pixel opcode is accepted only when no zero samples occur; required bad-pixel correction remains an implementation blocker.
- Original platform marks one palette stub as guessed, disables firmware CRC, and copies its color matrix from IXUS175. Those limitations require physical evidence, not assumptions.
- Total free heap and synthetic hardware/SD benchmark rates are confirmed. Largest contiguous block, actual processing throughput, random-seek/flush latency, PTP, custom rendering, port capture-hook lifetime and in-camera M-Film development remain unverified.
- The full film OS + CHDK HAL compiles to ARM objects/ELF, but conversion to a loadable FLT is currently blocked by ARM/Thumb interworking in linked compiler/math helpers. No successful M-Film module build or loading is claimed. The baseline CHDK firmware build remains independently successful.
- Magic Lantern resident capture/playback/HUD hooks need CHDK integration beyond a standalone module.
- Darkrooms is closed source, absent from upstream; PowerShot DNG import is unknown. Binary releases cannot provide its source or prove interoperability.
- Docker daemon is unavailable. A local, SHA-pinned ARM compiler is available as an independent cross-build route.

## Authorization boundary

The user subsequently authorized ongoing pushes as their GitHub account and selected a **public** repository. Authenticated account: `abdillahinur`; Git author: Abdillahi Nur. No firmware flash, raw disk access, SD-card changes, camera commands, or camera scripts have occurred. Original source and boot backups stay unchanged.

## Current checkpoint validation

- `make check`: pinned-tree inventory and 645-row parity output are current.
- `make test PYTHON=build/venv/bin/python`: 15 tests pass; UI frame/palette equality remains unchanged after profiling hooks.
- `tools/profile_memory.py`: confirmed-size synthetic S/M/L and representative UI allocation profiles recorded; neither shelf nor development fits the initial heap. Contact-sheet/populated-gallery memory and isolated target LUT/grain timing still need measurement.
- `tools/build_module.py --skip-baseline`: C compilation and ELF linking succeeded; FLT conversion returned 9 on an ARM/Thumb compiler-helper relocation. Exact source hashes and the failure are in audit/module-build.json.
- Hardware/README/architecture/parity/memory records reflect HW-USER-001/002/003. No extra pool or native RAW workspace is assumed.
- All further implementation is paused until the user asks to continue.
