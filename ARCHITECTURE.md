# Architecture

## Reuse boundary

The pinned upstream already supplies a portable C film OS: `fos_ui`, `fos_shelf`, `fos_pages`, `fos_hud`, `fos_film`, `fos_gfx`, `fos_font`, `fos_dark`, `fos_dev`, `fos_lab`, `fos_print`, `fos_looks`, and `fos_jpeg`. Its interface is `fos_port_*` in `fos.h`. Magic Lantern integration is in `ml-dev/fork/src/filmroll.c` and `filmhook.c`; those firmware dependencies must not enter the portable engine.

`tools/stage.py` exports the locked commit into `build/mfilm`, then applies tracked patches there. Neither the upstream checkout nor boot backups are edited. Original simulator/devtest binaries remain the reference. `src/host/simulator.c` includes the upstream simulator and wraps allocation, actions and persistence; the actual UI, animation clocks and rendering stay upstream. `src/host/files.c` wraps its POSIX filesystem with RAW protection and write confinement. Profile/font generation uses the original tools. All film tables must be generated without `--plain` for parity runs.

## Port services

`src/common` contains bounded heap accounting and a versioned, little-endian 512-byte persistence format. Two CRC-protected slots retain the previous valid generation during a torn update; invalid state fails closed. The filesystem and host fsync are backend responsibilities. Camera FAT power-loss guarantees require physical tests; a CRC is not a transactional filesystem.

CHDK integration must use exported functions and the pinned platform sources. Display adaptation converts the original 720x480 indexed artwork to the camera's logical bitmap geometry, respecting active buffers and palette ownership. The upstream canvas is retained to avoid changing the design. No direct firmware address is introduced by this port. CHDK module loading is distinct from resident capture/playback/HUD hooks; a simple module alone cannot supply the latter lifecycle.

## Image ingress and memory

Upstream CR2 ingress streams lossless JPEG samples into 720x480 sums. It is not a DNG decoder. DNG ingress must supply samples and explicit metadata into the same accumulation/color pipeline, not a separate artistic approximation. CHDK's source provides its packed RAW/DNG format; unsupported TIFF/DNG variants fail explicitly.

The original engine already uses integer pixel arithmetic, Cineon lookup coordinates, incremental time-budgeted stages, row-based JPEG encoding and banded larger prints. Retain those before proposing optimization. The full 20.2 MP mosaic must never be allocated by the port. Profile data and fonts remain resident while used; previews and big-print sums are significant consumers and need measurement.

## Desktop interoperability boundary

Keep `ML/DATA`, `ML/DARKROOM`, `DCIM/.../ROLL_nnn.TXT`, film keys, `FOL1` tables, indexed BMPs, `FOZ1` zoom data and JPEGs compatible. CHDK normally uses `A/` rather than ML's `A:/`; this is a HAL path concern. The upstream lab searches CR2/JPEG filenames; DNG discovery needs explicit changes. Closed-source Darkrooms input support cannot be implemented or confirmed from this checkout.
