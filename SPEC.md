# M-Film PowerShot specification

## Scope and baseline

Full feature parity with HNGSeries M-Film v0.2.5, commit `7aad4c6f130fa6e43cd7cecba18757c04f5bcc4e`, is the target. The exact source tree, assets, strings, functions, film parameters, settings and scenes are inventoried in [audit/upstream.json](audit/upstream.json). Inventory counts are derived, not assumed. The machine-readable requirements and human matrix live in PARITY.md and audit/parity.json.

The target is the original 2016 ELPH 360 HS / IXUS 285 HS, GM1.00C, DIGIC 4+. No claim extends to GM1.00B or the later HS A. The supplied CHDK archive is identified by SHA-256 in locks/sources.json. Developer reports are evidence to investigate, not physical validation here.

## Required behavior

- Retain the complete original film shelf, film descriptions, canister art, groups, recent films, load choices and animations. Use original fonts and palette.
- Retain Basic and Realistic roll workflows, 36/24/12 exposure choices, wind reminder, frame counts, end-of-roll/rewind, startup preferences, roll details and persistent settings.
- Retain all four HUD styles, exposure/meter/battery behavior where the hardware can supply it, and the original decoration and transitions. Adapt controls to the camera's real buttons. Describe physically absent controls explicitly.
- Develop packed CHDK DNG without altering originals, with explicit crop, CFA, white/black level, color matrix, balance and orientation. Reject unsupported layouts. Do not infer PowerShot calibration from an EOS M.
- Preserve upstream scanner exposure, fixed-point matrix/color pipeline, vignette, halation, Cineon/tetrahedral LUT sampling, deterministic grain, date stamp, palette/dither, S/M/L output, row-based JPEG encoding, print zoom and contact sheets.
- Retain darkroom queue, progress/cancel/retry, error reporting, gallery, undeveloped-frame concealment and roll persistence. Originals must survive all port operations, including the upstream 'whole roll' deletion path; this policy difference must remain visible.
- Preserve desktop-readable logs, table files, BMP/zoom/JPEG outputs and file naming. Darkrooms is a separate closed-source application, absent from the repository: PowerShot DNG acceptance remains unverified, never implied by a matching log.

## Acceptance evidence

Each requirement has upstream references, port status, test status, and limits. Host output is compared to independently compiled pinned upstream; fixed point or spatial changes require numerical/image evidence. Heap admission uses measured peak and largest allocation; statics, stack, font/profile blobs and firmware overhead are accounted separately. No hard-coded free-camera-memory claim is permitted.

Target compile/link, loading, capturing, and successful image development are different milestones. Physical checks remain pending until authorized and performed. No release, flash, SD modification, push, or publication is authorized.
