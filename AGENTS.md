# M-Film PowerShot engineering rules

Target: Canon PowerShot ELPH 360 HS / IXUS 285 HS, GM1.00C. Full parity with the pinned upstream is the objective.

- Read STATUS.md and the locks before making changes. Keep PARITY.md traceable to source and test evidence.
- Never edit upstream-mfilm, original archives, boot backups, raw disks, or camera media. Stage upstream under build/; keep changes as reviewed patches or adapters.
- No camera execution, flashing, SD writes, publishing, or pushing without explicit user authorization. Building local artifacts is authorized.
- Never invent firmware addresses, CHDK exports, calibration, memory availability, or passing hardware tests. A compiler result is not compatibility evidence.
- Reuse the original film OS, renderer, artwork, tables, grain, JPEG encoder, and workflows. A replacement filter is not parity.
- Preserve original RAWs. Destructive upstream roll deletion must be intercepted by the port's filesystem policy.
- Keep GPL code, OFL fonts, and CC BY-SA table attribution distinct. Preserve notices in copied/staged sources.
- Run `make test` for changes to portable code; `make check` for audit/lock changes. Target builds use the pinned source/toolchain and remain experimental.
- Every incomplete requirement needs a status, source, test, and limitation. Record failures honestly in STATUS.md; continue independent work.
- Do not add fabricated golden files. Generate references using an independently built, unmodified pinned upstream, then compare the adapter output.

The user's physical CHDK validation is recorded as HW-USER-001/002/003. Boot/menu/capture/JPEG+DNG and RAW geometry/decoding passed. Initial free heap is a hard 1,087,704-byte ceiling; largest contiguous block is unknown. Physical CPU/display/memory/SD benchmarks are recorded, but application throughput, PTP, custom rendering and in-camera M-Film development remain unverified. No agent camera execution is authorized.
