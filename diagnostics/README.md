# M-Film heap snapshot

Prepared for manual use on the IXUS 285 HS / ELPH 360 HS, GM1.00C, running the existing CHDK 1.5.0-5560. Physical execution is pending. The ZIP contains a CHDK Lua script and these instructions. The script reads allocator counters and displays results in the CHDK console. It writes no log.

After explicit authorization for card installation and execution:

1. Power off. Using the existing card layout, copy only `CHDK/SCRIPTS/MFMEM.LUA` to the matching scripts directory. Preserve any existing file of that name. Leave firmware, modules, settings and photographs in place.
2. Boot CHDK as usual. In playback, enter ALT, select the script in the CHDK scripting menu and start it with the shutter button. Record the displayed build and revision. An unexpected platform, subversion or platform ID ends the script.
3. Click SET to advance each page. Photograph or transcribe free bytes and largest free block for System, ARAM and EXMEM. A question mark means the field was omitted. “Unavailable” means CHDK returned no information for that pool. The final SET click exits.
4. Record mode, build, whether this was a fresh boot, and any error alongside the readings. Retain the report as separate physical evidence. The Lua interpreter is resident during sampling. Pool sizes do not establish exclusive application ownership. This snapshot does not load M-Film or measure its worker peak.

To remove the diagnostic, deselect the script and remove only the copy installed for this test after powering off.

## Stage two — standalone module

The archive includes `CHDK/MODULES/MFDIAG.FLT`. The pinned loader resolved its imports and parsed its revision-10 CFLA header. Its module descriptor requests platform 12989, CHDK main, and the pinned screen and camera-info interface versions. Source equivalence to the owner's experimental binary is open. Use playback with the camera supervised.

1. With power off, copy the diagnostic to the matching MODULES directory if the destination is unused. The only additional file created by the module is the append-only `CHDK/MFDIAG.LOG`.
2. Enter ALT with the configured ALT button. Press MENU, open Miscellaneous Stuff and File Browser with SET, open CHDK then MODULES, highlight MFDIAG.FLT and press SET. If the installed menu differs, use its File Browser entry. A module compatibility or load error ends this stage.
3. Expect white diagnostic text on a black background with current free bytes and largest block. Press SET once, then MENU to leave. Run the stage-one Lua snapshot again in the same playback state to check recovery. Compare the first and second Lua readings separately from the module's own entered, initialized, input and leaving samples.
4. Retain the log. A blank screen, log-write error, missing samples or failure to return to the previous menu is a failed test. Stop testing, power off normally if responsive, remove the diagnostic additions with the camera off and restart using the existing installation. Keep the original card backup available.

The diagnostic measures memory after the loader has admitted it. A leaving entry precedes unload. Only an external reading after exit can measure recovery. The full application, custom palette writes, screen-off development and thermal testing are later stages.
