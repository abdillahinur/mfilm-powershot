# Architecture

## Reuse boundary

The pinned upstream already supplies a portable C film OS: `fos_ui`, `fos_shelf`, `fos_pages`, `fos_hud`, `fos_film`, `fos_gfx`, `fos_font`, `fos_dark`, `fos_dev`, `fos_lab`, `fos_print`, `fos_looks`, and `fos_jpeg`. Its interface is `fos_port_*` in `fos.h`. Magic Lantern integration is in `ml-dev/fork/src/filmroll.c` and `filmhook.c`; those firmware dependencies must not enter the portable engine.

`tools/stage.py` exports the locked commit into `build/mfilm`, then applies tracked patches there. Neither the upstream checkout nor boot backups are edited. Original simulator/devtest binaries remain the reference. `src/host/simulator.c` includes the upstream simulator and wraps allocation, actions and persistence; the actual UI, animation clocks and rendering stay upstream. `src/host/files.c` wraps its POSIX filesystem with RAW protection and write confinement. Profile/font generation uses the original tools. All film tables must be generated without `--plain` for parity runs.

## Port services

`src/common` contains bounded heap accounting and a versioned, little-endian 512-byte persistence format. Two CRC-protected slots retain the previous valid generation during a torn update; invalid state fails closed. The filesystem and host fsync are backend responsibilities. Camera FAT power-loss guarantees require physical tests; a CRC is not a transactional filesystem.

CHDK integration must use exported functions and the pinned platform sources. Display adaptation converts the original 720x480 indexed artwork to the camera's logical bitmap geometry, respecting active buffers and palette ownership. The upstream canvas is retained to avoid changing the design. No direct firmware address is introduced by this port. CHDK module loading is distinct from resident capture/playback/HUD hooks; a simple module alone cannot supply the latter lifecycle.

## Image ingress and memory

The confirmed initial free heap is **1,087,704 bytes** (HW-USER-002/003). It is a total, with maximum contiguous allocation still unknown. It must cover or leave room for module code/data, stack, live assets, working buffers, allocator/file overhead and firmware activity. The HAL caps admission at this ceiling, consults CHDK's current memory information, and checks contiguous-block information when available. It never treats the 31,663,200-byte packed or 42,217,600-byte unpacked frame as a heap allocation.

Upstream CR2 ingress streams lossless JPEG samples into 720x480 sums. It is not a DNG decoder. DNG ingress must supply samples and explicit metadata into the same accumulation/color pipeline, not a separate artistic approximation. CHDK's source provides its packed RAW/DNG format; unsupported TIFF/DNG variants fail explicitly.

The original engine already uses integer pixel arithmetic, Cineon lookup coordinates, incremental time-budgeted stages, row-based JPEG encoding and banded larger prints. Retain those before proposing optimization. The full 20.2 MP mosaic must never be allocated by the port. Profile data and fonts remain resident while used; previews and big-print sums are significant consumers and need measurement.

Measured host allocation peaks at the confirmed sensor size are about 5.59 MB / 19.69 MB / 36.59 MB for S/M/L development. The shelf peaks around 1.85 MB. Small development requests one 4,147,200-byte sums block. These measurements demonstrate that the current stores require redesign; they do not certify target RAM use. The profiler records peaks, largest requests, denials and port-header charges by processing stage. Target allocator metadata, file buffers and stack still need physical measurements.

The next backend must keep exact sums/linear pixels in bounded tiled or sequential scratch stores, stream big-print rows into the original JPEG encoder, preserve all effects, and preserve the requested output dimensions. The 33³ RGB8 LUT is already byte-packed (107,811 bytes); exact plane/brick caching or lossless compression can reduce its resident size without inventing a smaller color model. Halation retains its original 86,400-byte coarse grid and filter. Grain retains upstream's procedural taps/weights when a texture cache is unavailable. Backgrounds, transition snapshots, canister textures and gallery pixels also need bounded storage to keep the original UI design and motion.

Native RAW buffer addresses and alternate buffers exist in the platform API, but ownership and lifetime remain unverified. They may be read only during an established hook lifetime and may be owned by Canon/JPEG tasks. The source identifies ARAM and EXMEM candidates; none is enabled, allocated or assumed safe. See MEMORY.md for source references and tests needed.

## Performance budgets

HW-USER-003 supplies screen/memory/SD benchmarks. At the reported 64 KiB read rate the packed payload transfer alone is about 1.83 s; a full bitmap write is about 26 ms at the screen benchmark rate. Computation, contention, random seeks and flushes add work. These are transfer baselines, not measured application timing. The 83 MIPS and screen/text FPS are not converted into development rates.

Use sequential SD blocks, cache-friendly integer passes, bounded row/tile windows and batched dirty-band refresh. The HAL now batches bitmap refresh in its sleep/frame boundary rather than refreshing once per presented row. Establish actual per-stage CPU time, app FPS, peak allocations and I/O counts before assigning an achievable development ETA or accepting visual-fidelity tradeoffs. The full budget and measurements are in MEMORY.md and audit/performance-budget.json.

## Desktop interoperability boundary

Keep `ML/DATA`, `ML/DARKROOM`, `DCIM/.../ROLL_nnn.TXT`, film keys, `FOL1` tables, indexed BMPs, `FOZ1` zoom data and JPEGs compatible. CHDK normally uses `A/` rather than ML's `A:/`; this is a HAL path concern. The lab adapter checks for logged DNGs and resolves CR2 log entries to a matching DNG before the JPEG fallback. Closed-source Darkrooms input support cannot be implemented or confirmed from this checkout.
