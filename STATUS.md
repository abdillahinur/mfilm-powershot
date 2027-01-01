# Living status

Updated 2027-01-01. Experimental FLT conversion and export resolution passed locally. Full parity, memory fit, and camera application validation remain pending.

## Completed evidence

- **HW-USER-001:** the user physically verified CHDK 1.5.0-5560/100c autoboot, splash, ALT/menu navigation, RAW/DNG configuration, capture and simultaneous JPEG+DNG. DNG 1.3 metadata/packed-data decoding passed: 5344×3950, 12-bit, 21,108,800 samples, 31,663,200 RAW payload bytes. See audit/hardware.json. These results cover the existing experimental CHDK build.
- **HW-USER-002/003:** hard initial free heap **1,087,704 bytes**, CHDK size 132,440 bytes, load address 0x2F6598. Largest contiguous allocation remains unknown. Physical CPU/screen/memory/text/SD benchmark rates are recorded unchanged in audit/benchmark-hardware.json; they are not M-Film FPS/development estimates.
- The current host measurements and target admission shortfall are recorded in PERFORMANCE.md.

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

## Historical resume point at b578777

Implementation resumed after the user requested it. Public repository: https://github.com/abdillahinur/mfilm-powershot. The two verified milestones preceding the pause were `10761b5` (audit) and `03b6fed` (host/DNG). The last full host run passed 11 tests. The latest target driver also completed a CHDK baseline build successfully. The latest public CI run checked December 23 was [cancelled](https://github.com/abdillahinur/mfilm-powershot/actions/runs/48459405518).

The checkpoint adds a SHA-verified toolchain installer for macOS ARM64/Linux x64, a repeatable CHDK baseline build driver/report, staged CHDK compatibility patches, LUT cache preservation across restaging, and a CI workflow. A passing remote CI run remains pending. These build/CI changes need review on resume. In particular, ensure fresh upstream clones are checked out at the audited pin before running tools/audit.py when upstream HEAD has advanced.

A small unchanged MIT printf implementation at mpaland/printf commit `2b2507fbfffe16103d5b97182787b037fbb58cc6` now supplies bounded formatting in the experimental module ELF. Its original LICENSE is retained. The initial CHDK HAL covers files, palette/display mapping, keys, memory admission and state slots. Capture-setting overrides, logs, resident capture/HUD integration and power/backlight behavior remain incomplete.

The current host suite passes **17 tests**. It includes same-byte stamped S prints and JPEGs for all 68 film stocks on a synthetic CR2, the original 29 scene comparisons, DNG tests, state/torn-write checks, confirmed-heap refusal and per-stage telemetry, display mapping and fresh-clone pin preservation. The parity generator now checks its JSON/Markdown output for staleness.

Next resume: reduce the combined live UI/developer working set in the populated darkroom. At the ceiling its 123,686-byte open-stage allocation is refused, followed by a failed 1,036,800-byte contact-sheet request. The test fixture and both runs are in tools/profile_memory.py. Portrait development, integrated grain memory, capture/roll hooks and physical validation remain open.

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

## Validation at b578777

- `make check` passes the pinned inventory and generated parity matrix.
- `make test PYTHON=build/venv/bin/python` passes 17 tests, including original/adapter comparisons for every film and all 29 scenes, six ceiling-limited UI replays and all three requested landscape JPEG dimensions.
- `tools/profile_memory.py` records the successful standalone landscape profiles, the unrestricted populated darkroom print and its failure under the ceiling. S/M/L BMP/JPEG and M/L zoom files matched the prior unrestricted adapter byte for byte on the same synthetic DNG.
- The pinned ARM toolchain and elf2flt produced a 235,904-byte module. fltdump read the revision-10 header and platform 12989. See audit/module-build.json.
- Hardware/README/architecture/parity/memory records reflect HW-USER-001/002/003. No extra pool or native RAW workspace is assumed.


## Integrated darkroom checkpoint

The populated landscape medium workflow peaks at 707,902 charged bytes (1,026,149 before patches 0022 to 0024). It decodes a 1728×1296 JPEG and a 720×480 indexed print and sheet, creates the zoom file, preserves the negative and returns to browsing. It completes at 768 KiB and is refused at 640 KiB. See PERFORMANCE.md for phase boundaries, allocation lifetimes and loaded module accounting.

Standalone orientations 6 and 8 on the full-sensor synthetic crop produced identical stamped BMP/JPEG/zoom bytes to the unrestricted resident implementation for each requested size. Portrait JPEG dimensions are 360×480, 1296×1728 and 1944×2592. These test the adapter against its earlier implementation. Scene and stock regressions retain their separate upstream references.

The macOS simulator and the local visual comparison records are described in UI_PARITY.md. Stage-one Lua and stage-two FLT diagnostics build locally. Follow diagnostics/README.md for manual tests. No physical application or diagnostic execution has occurred.

The camera pair was absent from project storage. To import the two named files from an explicitly selected folder, run `build/venv/bin/python tools/camera_fixture.py /path/to/pair` after building the host and tables. The script preserves inputs, stores neutral and film outputs under ignored build/private-fixtures, and records metadata and image dimensions there. The IXUS175-derived matrix remains provisional. Firmware JPEG sharpening, tone mapping, lens correction and crop complicate direct comparisons.

Open engineering work includes integrated portrait admission, resident capture and JPEG association, durable multi-roll development with interrupted-output recovery, battery/thermal policy, screen-off playback, full-resolution output, and post-load working-set reduction. Logged frame names and the two-slot settings/roll codec exist. The pinned CHDK core owns raw_savefile in core/raw.c and calls hook_raw_save_complete from core/main.c. A standalone UI module cannot observe every capture after it unloads. Full capture integration requires a source-level core adapter and deferred logging after hook release.

Remote CI at b578777 was cancelled (run 51427328826). The workflow now includes the application module cross-build after the pinned baseline. A passing new remote run is outstanding.

The two-frame CR2 production darkroom test compares all seven output files with the unmodified upstream simulator. The DNG lookup test also covers CHDK's RAW/100CANON directory when the logged DCIM name has a different prefix. This verifies discovery of an existing negative; capture-time event delivery is still pending.

GitHub accepted checkpoint 6698e43. Its CHDK cross-build passed. The macOS host job was cancelled before runner assignment. Actions reported the macos-14-arm64-us-default configuration as unsupported. CI now requests macos-latest, runs the two host jobs independently, compiles the Cocoa simulator on macOS and export-checks the diagnostic FLT on Linux.

The 19-test suite passed at eeb339c on GitHub's Linux and macOS runners, alongside the CHDK baseline and application/diagnostic module cross-builds (Actions run 51500117417). A fresh local clone of 6698e43 reproduced 68 tables and passed all 19 tests after restoring the pinned upstream origin URL and supplying the 59 verified cached LUT inputs.

The standalone host job worker now uses the production film core in a persistent filesystem queue. Interrupted jobs restart at the photograph boundary. Published job directories contain decoded-image validation results and content hashes. The fault regression covers allocation denial, truncated JPEG, storage failure, battery and thermal suspension, pause/resume, cancellation, missing input, corrupt queue and restart after output publication. The supervisor and fault injection run on the host. The camera requires a durable supervisor integrated with its playback and power lifecycle.

The production encoder now stages JPEGs beside their destination and checks row completion, flush/close, file length and JPEG boundary markers before publishing. The enlargement and preview workers propagate write failures. In the host interruption regression, process exit midway, cancellation and a short write each preserved the prior JPEG or left the destination absent. A retry produced a decodable replacement. A hard process exit can leave a temporary sibling for cleanup. Camera filesystem behavior still needs measurement.

The enlargement worker now treats zoom open, header, row and publication failures as frame errors. A complete zoom is checked for FOZ1 dimensions and exact indexed-pixel length before rename. The host regression obstructs the temporary destination, confirms that the prior zoom and negative survive and that no print is marked complete, then retries and decodes the resulting JPEG.

## Resident capture experiment (2027-01-01)

A separate CHDK core now records exposures on the armed roll while the module is not loaded, and a separate companion module turns those records into the original roll logs and exposure count. Source findings, file formats, arming rules, known losses and evidence classes are in CAPTURE.md. `make capture PYTHON=build/venv/bin/python` builds both. Adding it left the baseline core (`7a214d3c…`) and module (`d03835c0…`) hashes unchanged.

Host tests: `tests/test_capture.py`, 22 tests. They found one defect during development: duplicate detection hashed each receipt including its own CRC, which gives the same value for every receipt and made every second exposure a duplicate. The core grows by 7,744 bytes of RAM, which comes out of the same heap the module needs. No capture code has run on a camera.

## Packed screen background (2027-01-01)

Patch 0022 removes the second full canvas. Navigation peaks fall by about 288 KB or more, to 711,402 bytes for film loading. That is the first time the UI fits what the loaded module leaves of the measured heap (798,220 bytes), although not with the provisional 256 KiB reserve. Output files are identical to those before the change.

`test_regression` now runs six UI scenes under the post-load budget. `test_background` compares shelf and page navigation with unmodified upstream while the clock changes, and checks that rows Canon draws over are painted again. Decoding cost on the camera is unmeasured.

`git apply` exits successfully after skipping a git-format patch below another repository's root. The first version of 0022 was skipped this way and its tests passed without it. Staging now stops if a patch changes nothing.

CI for bf0b533 passed on macOS and for both ARM builds, and failed on Ubuntu in the host tests. GCC rejected a formatting call in the reconciler that it could not prove bounded. Receipt decoding already limits the value, so no overflow was reachable. The call is now bounded locally, and CI publishes failing output as an annotation.

## Darkroom working set (2027-01-01)

Patches 0023 and 0024 bring the populated medium darkroom from 936,562 to 769,766 bytes, with identical output files. Landscape and portrait rolls at S and M complete within the 797,584 bytes the loaded module and its stack leave of the measured heap. `test_integrated` enforces this for M in both orientations. Size L does not fit there. Patch 0025 restores upstream's rule for that case, the next size down, which the port had lost when it deferred the allocation.

Sanitized S, M and L runs in all four orientations, and for a CR2, match the plain build. Frames of one colour, which overflow the 16-bit palette counters, match the previous 32-bit version.

What still prevents a launch on the camera is the provisional 256 KiB reserve in `src/chdk/module.c`. It admits about 535,000 bytes and the shelf needs 698,300. The reserve has no measurement behind it. Free heap and largest block with the module loaded (the diagnostic package, pending) decide whether it can be lowered.

## Shooting feedback and portrait memory (2027-01-01)

The capture core now shows a plain exposure count on the shooting screen, beeps at the last frame, and warns when a frame has no RAW or the roll is full. Loading a film sets the camera's ISO. Counting, signals and the ISO choice are host-tested. Drawing, sound and the ISO property are compiled only, and the original viewfinder artwork is not reproduced. CAPTURE.md lists the differences.

- Patch 0026 stores only the picture's own columns of a portrait preview. The portrait roll at S falls from 776,622 to 742,062 bytes.
- Patch 0027 lets a portrait enlargement sum fewer rows per pass when memory is short. This costs extra passes over the negative, whose time on the camera is unmeasured.
- Patch 0028 tries the memory for the JPEG encoder and the date stamp before accepting a print size, and packs the stamp's mask to one bit a pixel.

Patch 0027 first made a fault worse: a size L workspace could be accepted with no room left for the encoder, and the frame was lost. `test_integrated` caught it. Checking the same limits with the date stamp on then showed an older fault. A stamp mask that did not fit at print size was ignored, so the print would have had no date. It is now an error, and the trial allocation makes the next size down instead.

All sizes and orientations give the same files as before, and match under the sanitizers. Both the baseline module (796,176 bytes left) and the capture pair (776,924) develop S and M in both orientations. Size L still needs about 856,000 bytes for landscape, and becomes M.

## Waiting for battery, heat and card space (2027-01-01)

The original darkroom already pauses and stops with MENU, and continues a roll at its first undeveloped photograph. Patch 0029 adds waiting by itself. The panel says "Battery low", "Too warm" or "Card almost full", finished prints are kept, and the work goes on once the reading has recovered. `src/common/hold.c` holds the rules.

| Reason | Waits | Goes on | Source of the reading |
|---|---|---|---|
| Battery | 10% or less | 20% | CHDK's voltage scale, 3,250 to 4,050 mV for this camera |
| Heat | 60 °C or more | 50 °C | Hottest of CHDK's battery, sensor and lens temperatures |
| Card | under 32 MB free, before a photograph starts | 32 MB | `GetFreeCardSpaceKb` |

These limits are project policy. The heat limits are a cautious guess, not a Canon figure, and need the owner's measurements. Canon's own protections are untouched.

`tests/test_hold.py` injects the readings in the simulator. Waiting part way through a photograph changes no output. Ending the program while waiting leaves finished prints and negatives as they were, a restart with the battery still low begins nothing, and the next one makes only the missing photographs. The tests also pass under the sanitizers.

- Power: CHDK prevents automatic shutdown while the module is open, with its default `alt_prevent_shutdown` setting. The port adds nothing. A user who changed that setting loses it.
- Dimming: CHDK's backlight calls are empty stubs for GM1.00C, so INFO cannot dim the screen. The module logs this.
- Not implemented: development with the lens retracted or the screen off. No reading has been taken from the camera by this code.

## Large prints, the gallery and the end of a roll (2027-01-01)

Patch 0030 keeps one RGB row and one row of dithering errors while enlarging. All sizes, S to L, now finish in both orientations, with date stamps, in what the baseline module (795,472 bytes) and the capture pair (774,508) leave. Files are identical to those made before the patch on the small fixtures and on full-sensor random content. This replaces the statement above that size L does not fit.

Patch 0031 fixes a fault that no earlier test showed: at those same budgets the gallery could not load any print, contact sheet or shelf sample, and said they were not developed. The comparisons with upstream had run that screen on an empty card or without a limit. Prints are now read straight into the canvas and zoom reads sixteen rows at a time.

`tests/test_session.py` is new. It develops three rolls in one go with unmodified upstream and with the port, compares every JPEG, print, sheet and zoom file, then compares gallery, zoom, darkroom, home and sample screens frame by frame with the port held to what the capture pair leaves. It also deletes a roll's prints and develops them again at size L. The negatives are hashed throughout. All 29 upstream scenes now run at the loaded module's budget. Both use upstream's CR2 input, because upstream cannot read DNG.

The capture core gained the wind reminder with SET, the end-of-roll page opening by itself, the start screen at power-on with a guard against repeated crashes, PLAY opening the prints when it is not the ALT button, and the settings that go with them. Their decisions are host-tested. The key, ALT and module calls are compiled only. See CAPTURE.md.

Completion was reviewed: a photo's JPEG is published first, its zoom file second and its print last, each under a temporary name. Only the print marks it as developed, so a failure at any step leaves the photo waiting and the next run repeats it (`tests/test_zoom_publication.py`).

`tools/allocation_trace.py` had been broken by an earlier change to the source list. A test now links it.

None of this has run on a camera, and the 256 KiB reserve still prevents a launch there.
