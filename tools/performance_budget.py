#!/usr/bin/env python3
"""Derive transfer baselines, never application FPS/CPU throughput predictions."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def generate():
    b=json.loads((ROOT/'audit/benchmark-hardware.json').read_text())
    m=json.loads((ROOT/'audit/memory-hardware.json').read_text())
    rates=b['sd_KB_per_s'];kb=1024  # pinned CHDK gui_bench.c reports value/1024
    payload=m['packed_raw_bytes'];bitmap=960*270
    profile_path=ROOT/'audit/memory-profile.json'
    profile=json.loads(profile_path.read_text()) if profile_path.exists() else None
    result=dict(scope='Transfer-only arithmetic at reported benchmark rates; elapsed development and application FPS unknown',
        bytes_per_reported_KB=kb,total_heap_ceiling=m['free_heap_bytes'],largest_contiguous_allocation=None,
        exact_lut=dict(rgb_bytes=33**3*3,cineon_coordinate_bytes=(4096+3841)*2),
        example_buffers=dict(raw_u16_row=5344*2,rgb_large_row=2592*3,indexed_canvas=720*480,
                             preview_sums=720*480*3*4,preview_linear=720*480*3*2,halation_grid=180*120*4,
                             tile_64x32_rgb_u16=64*32*3*2),
        transfer_seconds=dict(packed_raw_read_at_64KB_rate=payload/(rates['block_64KB_read']*kb),
                              packed_raw_write_at_RAW_rate=payload/(rates['raw_write']*kb),
                              packed_raw_write_at_64KB_rate=payload/(rates['block_64KB_write']*kb),
                              bitmap_full_write=bitmap/(b['screen']['write_KB_per_s']*kb),
                              bitmap_full_read=bitmap/(b['screen']['read_KB_per_s']*kb)))
    (ROOT/'audit/performance-budget.json').write_text(json.dumps(result,indent=2)+'\n')
    s=['# Memory and performance engineering record','',
       'Physical inputs: HW-USER-002 and HW-USER-003. CHDK `gui_bench.c` divides byte rates by 1024, so its displayed KB/s are treated as 1024 bytes/s. These transfer calculations exclude computation, contention, seeks, open/close, cache maintenance and filesystem overhead; they are not measured M-Film timings.','',
       '## Hard admission constraints','',
       f"- Total initial free heap: **{m['free_heap_bytes']:,} bytes**. Largest contiguous block: **unknown**. Do not infer one from the other.",
       '- Module code/data, stack, assets, allocation headers, camera allocator metadata, file-handle buffers and firmware activity also consume or constrain this memory. Host payload peaks alone cannot certify target fit.',
       '- A packed frame is 31,663,200 bytes; unpacked uint16 samples are 42,217,600 bytes. Neither is an application heap allocation candidate.',
       '- No extra heap or native RAW buffer is credited to the budget.','',
       '## Transfer baselines','', '| Operation | Bytes | Arithmetic at measured rate | Limit |','|---|---:|---:|---|']
    for title,key,n in [('Packed DNG payload read','packed_raw_read_at_64KB_rate',payload),('Packed payload RAW write','packed_raw_write_at_RAW_rate',payload),
                        ('Packed payload in 64 KiB writes','packed_raw_write_at_64KB_rate',payload),('Full bitmap write','bitmap_full_write',bitmap),('Full bitmap read','bitmap_full_read',bitmap)]:
        s.append(f"| {title} | {n:,} | {result['transfer_seconds'][key]:.4f} s | Transfer only; no application-time guarantee |")
    s+=['','## Stage budgets and strategy','',
        '| Work | Required strategy | Evidence needed |','|---|---|---|',
        '| RAW ingress | Retain packed originals; decode bounded rows/tiles. One uint16 row is 10,688 bytes. Prefer sequential 64 KiB I/O. | Actual decode time, callback lifetime, read/seek/close counts |',
        '| CFA sums and linear color | Store exact integer sums/linear values in a bounded window with sequential scratch passes; retain the original matrix/rounding. | Byte-identical sums and image comparisons, peak charged allocations |',
        '| LUT | Retain original 33³ RGB8 data: 107,811 bytes plus 15,874 coordinate bytes. Investigate exact plane/brick caches or lossless compression before quantization. Two RGB planes are 6,534 bytes; random plane misses may cost more than full resident data. | Exact tetrahedral outputs across every table, cache miss/I/O counts, dE tests before any lossy alternative |',
        '| Halation | Preserve the 180×120 int32 grid (86,400 bytes) and exact separable passes; bounded line temporary. | Exact grid/edge output, measured stage time |',
        '| Grain | Retain upstream deterministic procedural draws and tap weights; optional megabyte texture caches cannot be assumed. Preserve strength, clump and tone weighting. | Upstream grain suite, deterministic images and actual stage time; no deleted effect |',
        '| JPEG and full-size output | Reuse original row-based encoder; spool exact large-print sums in bounded bands rather than holding all of them. Preserve requested S/M/L dimensions. | Same-byte decoded pixels/JPEG, output dimensions, scratch I/O count |',
        '| UI and animation | Preserve 720×480 artwork/layout and original motion durations. Investigate bounded background/snapshot and canister caches; batch refresh after dirty bands. | Per-screen heap and largest allocation; observed application FPS and visual comparisons |',
        '| SD | Batch sequential transfers; account for scratch reads/writes and live file buffers. Random-seek latency is unknown. | On-camera workload timing and free-space/failure recovery |',
        '', '83 MIPS is recorded as a synthetic benchmark only. Screen 37/13 FPS and text 15/15 FPS describe their benchmarks; none is assigned to the application. A 28 ms full-frame UI budget would spend roughly 26 ms on a full bitmap write at the measured rate, before drawing. This motivates dirty bands and bounded caches; it does not establish achievable frame rate.','',
        '## Native and additional memory pools','',
        '- The platform has active/alternate RAW pointers via `hook_raw_image_addr` and `hook_alt_raw_image_addr`. Their existence does not establish ownership. Reading must be confined to a verified hook lifetime; the alternate buffer may be owned by capture/JPEG tasks. No buffer is borrowed after release or modified by this port.',
        '- r6092 100c `stubs_entry.S` reports an ARAM candidate of 0x22000 bytes (139,264) at its documented address. This is a source finding, not measured available heap. No ARAM setting is enabled or pool allocated.',
        '- The same source lists EXMEM types and CHDK exports allocation/status APIs. Availability, contention, corruption behavior and safe release are unverified. No EXMEM pool or camera address is selected by this port.',
        '- Memory-pool diagnostics must first report sizes/ownership without destructive probes; running them still requires authorization.','']
    if profile:
        s+=['## Measured host allocation profiles','',
            'Synthetic 5344×3950 12-bit input, source-derived 5184×3888 crop, original film/effects/date/JPEG chain. Peaks include this port’s allocation headers and exclude the target items listed above. Host times are deliberately not used as camera estimates.','',
            '| Case | Peak charged bytes | Largest requested allocation | Failures | Completed without allocation denial |','|---|---:|---:|---:|---|']
        for c in profile['cases']:
            p=c['allocation_profile']
            if p:s.append(f"| {c['name']} | {p['peak_charged_bytes']:,} | {p['largest_requested_payload_bytes']:,} | {p['failures']} | {'yes; allocation evidence only' if c.get('completed_without_allocation_denial',False) else 'no'} |")
        s+=['','The initial implementation **does not fit the confirmed camera heap**. The shelf uses one canister texture and regenerates the plain backdrop. Its limited host replay is compared frame by frame with upstream in tests/test_regression.py. Small development fails at its 4,147,200-byte sums request. Detailed per-stage peaks and allocations are in audit/memory-profile.json. Replacing these working stores is required; lowering output size or deleting effects is not accepted.','']
    (ROOT/'MEMORY.md').write_text('\n'.join(s))
    return result


if __name__=='__main__':generate()
