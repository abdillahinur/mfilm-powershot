# Memory and performance engineering record

Physical inputs: HW-USER-002 and HW-USER-003. CHDK `gui_bench.c` divides byte rates by 1024, so its displayed KB/s are treated as 1024 bytes/s. These transfer calculations exclude computation, contention, seeks, open/close, cache maintenance and filesystem overhead; they are not measured M-Film timings.

## Hard admission constraints

- Total initial free heap: **1,087,704 bytes**. Largest contiguous block: **unknown**. Do not infer one from the other.
- Module code/data, stack, assets, allocation headers, camera allocator metadata, file-handle buffers and firmware activity also consume or constrain this memory. Host payload peaks alone cannot certify target fit.
- A packed frame is 31,663,200 bytes; unpacked uint16 samples are 42,217,600 bytes. Neither is an application heap allocation candidate.
- No extra heap or native RAW buffer is credited to the budget.

## Transfer baselines

| Operation | Bytes | Arithmetic at measured rate | Limit |
|---|---:|---:|---|
| Packed DNG payload read | 31,663,200 | 1.8307 s | Transfer only; no application-time guarantee |
| Packed payload RAW write | 31,663,200 | 1.5000 s | Transfer only; no application-time guarantee |
| Packed payload in 64 KiB writes | 31,663,200 | 3.8502 s | Transfer only; no application-time guarantee |
| Full bitmap write | 259,200 | 0.0264 s | Transfer only; no application-time guarantee |
| Full bitmap read | 259,200 | 0.0719 s | Transfer only; no application-time guarantee |

## Stage budgets and strategy

| Work | Required strategy | Evidence needed |
|---|---|---|
| RAW ingress | Retain packed originals; decode bounded rows/tiles. One uint16 row is 10,688 bytes. Prefer sequential 64 KiB I/O. | Actual decode time, callback lifetime, read/seek/close counts |
| CFA sums and linear color | Store exact integer sums/linear values in a bounded window with sequential scratch passes; retain the original matrix/rounding. | Byte-identical sums and image comparisons, peak charged allocations |
| LUT | Retain original 33³ RGB8 data: 107,811 bytes plus 15,874 coordinate bytes. Investigate exact plane/brick caches or lossless compression before quantization. Two RGB planes are 6,534 bytes; random plane misses may cost more than full resident data. | Exact tetrahedral outputs across every table, cache miss/I/O counts, dE tests before any lossy alternative |
| Halation | Preserve the 180×120 int32 grid (86,400 bytes) and exact separable passes; bounded line temporary. | Exact grid/edge output, measured stage time |
| Grain | Retain upstream deterministic procedural draws and tap weights; optional megabyte texture caches cannot be assumed. Preserve strength, clump and tone weighting. | Upstream grain suite, deterministic images and actual stage time; no deleted effect |
| JPEG and full-size output | Reuse original row-based encoder; spool exact large-print sums in bounded bands rather than holding all of them. Preserve requested S/M/L dimensions. | Same-byte decoded pixels/JPEG, output dimensions, scratch I/O count |
| UI and animation | Preserve 720×480 artwork/layout and original motion durations. Investigate bounded background/snapshot and canister caches; batch refresh after dirty bands. | Per-screen heap and largest allocation; observed application FPS and visual comparisons |
| SD | Batch sequential transfers; account for scratch reads/writes and live file buffers. Random-seek latency is unknown. | On-camera workload timing and free-space/failure recovery |

83 MIPS is recorded as a synthetic benchmark only. Screen 37/13 FPS and text 15/15 FPS describe their benchmarks; none is assigned to the application. A 28 ms full-frame UI budget would spend roughly 26 ms on a full bitmap write at the measured rate, before drawing. This motivates dirty bands and bounded caches; it does not establish achievable frame rate.

## Native and additional memory pools

- The platform has active/alternate RAW pointers via `hook_raw_image_addr` and `hook_alt_raw_image_addr`. Their existence does not establish ownership. Reading must be confined to a verified hook lifetime; the alternate buffer may be owned by capture/JPEG tasks. No buffer is borrowed after release or modified by this port.
- r6092 100c `stubs_entry.S` reports an ARAM candidate of 0x22000 bytes (139,264) at its documented address. This is a source finding, not measured available heap. No ARAM setting is enabled or pool allocated.
- The same source lists EXMEM types and CHDK exports allocation/status APIs. Availability, contention, corruption behavior and safe release are unverified. No EXMEM pool or camera address is selected by this port.
- Memory-pool diagnostics must first report sizes/ownership without destructive probes; running them still requires authorization.

## Measured host allocation profiles

Synthetic 5344×3950 12-bit input, source-derived 5184×3888 crop, original film/effects/date/JPEG chain. Peaks include this port’s allocation headers and exclude the target items listed above. Host times are deliberately not used as camera estimates.

| Case | Peak charged bytes | Largest requested allocation | Failures | Completed without allocation denial |
|---|---:|---:|---:|---|
| ui-shelf | 986,332 | 345,600 | 0 | yes; allocation evidence only |
| ui-pages | 917,204 | 345,600 | 0 | yes; allocation evidence only |
| ui-load | 999,434 | 345,600 | 0 | yes; allocation evidence only |
| ui-screen | 917,204 | 345,600 | 0 | yes; allocation evidence only |
| ui-darkroom | 932,820 | 345,600 | 0 | yes; allocation evidence only |
| ui-prints | 932,820 | 345,600 | 0 | yes; allocation evidence only |
| ui-shelf-heap | 986,332 | 345,600 | 0 | yes; allocation evidence only |
| develop-0 | 841,866 | 345,600 | 0 | yes; allocation evidence only |
| develop-1 | 857,549 | 345,600 | 0 | yes; allocation evidence only |
| develop-2 | 914,254 | 345,600 | 0 | yes; allocation evidence only |
| develop-heap | 839,350 | 345,600 | 0 | yes; allocation evidence only |
| populated-darkroom-unrestricted | 1,065,254 | 345,600 | 0 | yes; allocation evidence only |
| populated-darkroom-heap | 1,065,254 | 345,600 | 0 | yes; allocation evidence only |

The standalone landscape DNG developer passes the measured ceiling for S/M/L. The populated darkroom completes the medium print and sheet with zero denials at the measured ceiling. Smaller integrated budgets and target residency are recorded in PERFORMANCE.md. These runs exclude module and firmware overhead. See audit/memory-profile.json for per-stage measurements.
