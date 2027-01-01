# Resident capture experiment

Counts exposures on a virtual roll while the M-Film module is not loaded. It is a separate CHDK core and a separate module. The baseline core, the baseline module and the diagnostic build do not contain it, and their hashes are unchanged by it. Nothing here has run on a camera.

Build both with `make capture PYTHON=build/venv/bin/python`. Outputs:

- `build/chdk-capture/bin/DISKBOOT.BIN`: pinned CHDK plus `patches/chdk`, `patches/chdk-capture` and the collector.
- `build/capture-module/mfilmcap.flt`: the film OS with receipt reconciliation. It imports `mf_capture`, which only that core exports. CHDK's loader stops on a missing import, so this module does not load on the baseline core.

`audit/capture-build.json` records hashes, sizes, the linked interface object and compiler-reported stack depth.

## What was read in the pinned source

| Claim | Where |
|---|---|
| Canon's capture task sets `raw_save_stage`, then sleeps until CHDK calls `hook_raw_save_complete()` | `platform/generic/capt_seq.c`, `capt_seq_hook_raw_here` |
| `raw_process()` runs in CHDK's spytask inside that wait | `core/main.c`, `core_spytask` |
| `fn` holds the RAW path. `raw_createfile()` writes it, `raw_prepare_develop()` also writes it | `core/raw.c` |
| `write_dng()` can return 0 before `raw_createfile()` runs, leaving the previous shot's path in `fn` | `modules/dng.c`, failed header allocation |
| `write_dng()` ignores the result of every `write()`, so success does not mean a complete file | `modules/dng.c` |
| `capture_data_for_exif()` clears the shutter time | `modules/dng.c` |
| CHDK already does card I/O right after releasing the hook (`gps_waypoint()`) | `core/main.c` |
| The RAW directory option chooses Canon's current folder (the default), a fixed `A/DCIM/101___01`, or `A/RAW/<Canon folder>`. Only the first always matches the JPEG's folder | `core/raw.c`, `raw_get_path` |

These are source readings. Whether the hook runs in every shooting mode of this camera is a physical question.

## Collection

1. At the start of `raw_process()` the collector copies the shutter time and tick.
2. After the RAW save it copies the writer's result, the DNG path (only after a reported success), the expected JPEG path, exposure values, file number, orientation and the armed roll into a six-entry queue. This step does no file I/O and keeps no pointer to camera memory. USB remote capture, bad-pixel calibration and CHDK's RAW develop are not exposures on a roll.
3. After the hook is released, spytask writes one receipt per loop. Failed writes are retried after 0.5 s, doubling to 16 s, in order.

A receipt is 256 bytes, little-endian, versioned, with a CRC-32. It is written as `NN.TMP`, read back, then renamed to `A/ML/CAPTURE/RnnnHHHH/NN.MFR`. `nnn` is the roll number and `HHHH` is derived from the time the roll was loaded, which separates rolls that reuse a number. `NN` is the exposure number. A receipt is never rewritten. If an attempt landed but looked like a failure, the retry recognises its own event and does not write a second one. A damaged or foreign file keeps its number, and the next exposure takes the next one.

## When capture is armed

Loading a roll in the module stores the roll in the state slots, then arms the collector. Arming writes one of two CRC-checked slots, `A/ML/CAPTURE/ARM0.DAT` and `ARM1.DAT`.

- **After a reboot, before the module is launched:** the core reads the newest valid slot during startup and stamps exposures with that roll. No launch is needed. Exposures taken before spytask reaches that point, or before CHDK starts, are not recorded.
- **No roll armed, or no valid slot:** exposures are counted as ignored until reboot and get no receipt.
- **While a roll is being changed:** the collector is stopped first. If that cannot be stored, the change is refused. If power fails after the new roll is stored and before it is armed, exposures join no roll until the next launch, which arms the stored roll. They are never given to the wrong roll.
- **If an arming write fails:** nothing is stamped for the rest of the session. An older valid slot can still be used after a reboot, until the module is launched.

## Reconciliation

The module waits up to three seconds for pending receipts, reads them, and brings each `DCIM/<folder>/ROLL_nnn.TXT` into agreement. The original darkroom reads those logs unchanged. Running it again adds nothing. An interrupted log update is completed on the next launch, comments are kept, and a line that disagrees with its receipt is left alone and reported.

- The exposure count is the highest receipt number, up to the length of the roll. It never goes down. Later frames keep their receipts and are not logged, as upstream does.
- A frame whose DNG failed or was disabled still uses an exposure. The darkroom lists it as shot in JPEG when Canon's file exists.
- The JPEG path in a receipt is a prediction. Each launch checks new frames for files that are missing, too short, without the right signature, or claimed by two receipts. These results go to `A/ML/FILMROLL.LOG` and are not stored, so a late JPEG is found next time. Full DNG validation stays in the developer.

## Known losses

- Power lost between the hook and the receipt loses that receipt. The DNG remains on the card. Nothing reports this gap.
- A seventh unsaved exposure is dropped. The next receipt carries the number dropped.
- Receipts stop at 99 per roll.

## Evidence

| Kind | Evidence |
|---|---|
| Source inspection | Table above |
| Host execution | `tests/test_capture.py`. The collector, store, reconciler and module roll code under address and undefined-behavior sanitizers, with process exits and failures at each storage step. The simulator then develops a reconciled roll from `A/RAW` |
| ARM compilation | `audit/capture-build.json`. The core grows by 8,992 bytes of RAM and the module by 11,972. The project's own frames are at most 208 bytes inside the hook and 416 after it, on spytask's 8 KiB stack, and 168 in the keyboard task. CHDK and firmware callees are not included |
| Physical measurement | None |

## While shooting

Host tests cover the counting and the signals. The drawing and sound calls are compiled only.

- **Counter:** one line of text in CHDK's font, bottom left, on the shooting screen: `ROLL 012  5/36` (the next exposure, as upstream counts), then `ROLL 012  END`. It hides in Canon's menus, playback and CHDK's ALT mode. After a boot it shows `--` until the roll's receipts have been found, one file per loop.
- **Signals**, once the receipt is on the card, as upstream's `record_frame()`: two beeps for the last frame, one beep and `FRAME 5: NO RAW` for five seconds when no DNG was written, one beep and `ROLL IS FULL` past the end.
- **Wind reminder:** after each frame but the last, `WIND` blinks beside the count until SET is pressed. It never stops a photo. That press does not reach Canon; the next one does. "Wind" in the settings turns it off. It does not survive a power-off.
- **End of the roll:** 1.5 s after the last frame is recorded and once the camera is quiet (no half-press, menu or script), the core enters ALT and starts the module, which opens its end-of-roll page. This follows CHDK's own start-up script code, from the same task. Leaving the page returns to shooting. SET at the end of the roll opens it again. The page waits until SET is released.
- **At power-on:** "Start screen" and "Boot animation" work as upstream: within 15 s, once the shooting screen has been still for 0.3 s, the core opens the shelf or the animation. A half-press or ALT cancels it. A marker file, `START.DAT`, is written first and removed after 3 s or when the screen closes. If it is still there at the next power-on, nothing is opened that once. This is meant to keep a module that crashes at the start from crashing every power-on. The guard is compiled only, not exercised. Switching off within those 3 s also skips one start. Nothing opens until the module has run once and stored the setting.
- **PLAY:** opens the prints, if "PLAY shows prints only" is on and CHDK's ALT button is set to Video or Wi-Fi. By default PLAY is the ALT button on this camera and stays so, because taking it would lock the photographer out of CHDK. In that case holding PLAY still reaches Canon's playback, which shows undeveloped frames.
- **Settings:** the switches above and the viewfinder count are kept in the arming record, with or without a roll, so they work before the module is launched. "Re-apply film settings" sets the film's ISO again.
- **Film ISO:** loading a film sets Canon's ISO to the nearest full stop CHDK's table has (100 to 3200), once. The photographer can change it afterwards. Canon may ignore it in its automatic modes.

Differences from upstream:

- The original viewfinder (meter scale, LED strip, film name) is not drawn. It needs the film OS fonts and renderer, which are too large to stay resident.
- White balance, contrast, saturation and picture style are not set. The pinned CHDK has no accessor for a Kelvin white balance or the picture style. They affect only Canon's JPEG, not the negative.

Open questions for the camera: where the line lands on the screen, whether Canon redraws over it, whether the beep is audible while the camera is busy, whether the ISO setting holds, whether SET can be hidden from Canon on the shooting screen, and whether starting the module from spytask works outside start-up, and whether power-on gives it time. With the present 256 KiB reserve the module refuses to open, so the end-of-roll page cannot appear on the camera yet.
