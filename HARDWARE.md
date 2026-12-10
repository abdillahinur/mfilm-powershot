# Hardware evidence and unresolved items

All camera checks: **PENDING — no code executed on the camera**.

## Sources

- [CHDK IXUS285 port discussion](https://chdk.setepontos.com/d/13604-ixus-285--ixus285-), especially posts 26, 30 and 32: different 5560 test builds, fixes, and final 100c source. Archive names alone do not establish equivalence.
- Canonical CHDK SVN: https://subversion.assembla.com/svn/chdk/trunk. Anonymous access returned HTTP 401 during this audit.
- [eoschdk conversion](https://github.com/eoschdk/trunk): mirrored SVN history retains `git-svn-id`; local `build/chdk-source`. Base r5560 is `82e82407ce7b917d05f91f7b2b760022f028dfcc`; 100c source entered trunk at r6092, `ce9f13a6ae7b5051d4c36b8152771e22a88ff8aa`, explicitly crediting blackhole's forum source. This is traceable source provenance, not binary equivalence to the supplied ZIP.
- Supplied ZIP camnotes/readme/changelog and directory inventory: `audit/chdk-*`. It reports PTP, TV/ISO/SD, scripts and RAW/DNG tested by its developer. Those are not tests performed here.

## Source audit

| Area | Evidence in pinned CHDK | Consequence / pending check |
|---|---|---|
| CPU/OS | platform/ixus285_elph360hs/makefile.inc; sub/100c/makefile.inc | DIGIC=41; DryOS 58; ARMv5TE soft-float build |
| Load/heap | sub/100c/makefile.inc, boot.c | MEMBASEADDR, ROMBASEADDR, MEMISOSTART come only from source; actual free heap and largest block unknown |
| RAW | platform_camera.h; lib.c; sub/100c/capt_seq.c | 5344x3950, 12-bit; active buffer pair; active area (96,18)-(5344,3950); physical capture pending |
| CFA/color | platform_camera.h | RGGB; matrix explicitly copied from IXUS175 upstream, so camera color calibration is unverified |
| RAW hooks | capt_seq.c, generic/capt_seq.c | Hook sequencing and DNG save timing require capture tests; never hold firmware RAW memory after hook release |
| Display | platform_camera.h, lib.c | 960x270 bitmap storage; aspect correction; active-buffer-only drawing; palette size 256x4/type 3; logical geometry must come from camera_screen |
| Viewport | lib.c | Separate viewport buffers, yscale=2; playback/record geometry differ; these are not the bitmap |
| Palette | sub/100c/stubs_min.S | active_palette_buffer is marked 'Guess!!!' by port author. Avoid using it; palette correctness/ownership remains a blocker |
| Input | kbd.c, platform_kbd.h | Arrows, SET, MENU, playback, video, Wi-Fi, zoom, half/full shutter; no physical dials or DISP; no adjustable iris |
| Exposure | camnotes.txt, platform_camera.h | ND-only lens; no exp_drv; documented developer overrides need physical validation; long shutter range not certified |
| Filesystem | stubs_entry_2.S; generic/wrappers.c | open/close overrides and mkdir return convention; close/write errors and power-loss behavior need tests |
| Timing | exported get_tick_count/msleep | Use CHDK timing; wrap-safe elapsed arithmetic needed for long uptime |
| JPEG | modules/module_exportlist.c; original fos_jpeg.c | No assumed Canon JPEG encoder API; reuse original streaming software encoder |
| Modules | modules/Makefile, module_def.h, flt.h | FLT conversion/export validation required. Module ABI is build-specific; target loading unverified |
| CRC gate | sub/100c/firmware_crc_data.h | Source disables firmware CRC; do not describe firmware identity as enforced |
| Backlight/video | stubs_entry_2.S, camnotes.txt | Backlight stubs are null; video features unsupported in supplied notes |

`locks/sources.json` hashes the original boot files. They are never used as build inputs and must stay unchanged. No raw disk has been opened.
