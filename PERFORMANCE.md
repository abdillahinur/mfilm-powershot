# Integrated development and target memory

The medium CineStill 800T roll test uses a synthetic 5344×3950 DNG with a 5184×3888 crop. The populated production simulator peaked at 4,195,582 bytes at b578777. It now peaks at 1,026,149 bytes with an eight-byte host allocation header. The four output hashes match the earlier unrestricted adapter. The source hash is checked before and after. The 512, 640, 768 and 896 KiB runs produced no completed photo. Only the full measured ceiling admitted this integrated workload.

| Allocation | Owner and lifetime | Effect on the peak |
|---|---|---|
| 123,686 | Film LUT plus coordinate tables, from developer open through processing | The retained UI canvases previously starved this allocation. The exact table still participates in the working set. |
| 345,600 each | Foreground and background canvases from navigation until active development | Replaced during development by two 5,760-byte eight-row bands. Recreated on return. The developer now writes each indexed row to a temporary sibling and verifies the BMP before rename. The gallery still loads a full print. |
| 1,048,576 and 1,056,784 | Two periodic grain plates in enlargement | Per-row generation uses the original texel calculation and a bounded static array. Static storage is included in target BSS. |
| 1,036,800 | Full RGB contact sheet, after roll processing | The sheet reads thumbnail rows for the original histogram and dither passes. One RGB row and up to six thumbnail handles are used. |
| 86,400 | Active photograph halation grid | Overlaps the LUT and preview scratch until the processing pass completes. |
| 34,560 | Sixteen rows of preview RGB for the JPEG encoder | Reused on subsequent passes. Enlargements reread bounded sensor bands. |
| 129,940 charged | Process-lifetime font, film, and profile assets | Remain resident at simulator exit. UI frame storage, file handles, stdio buffers and tracer bookkeeping outside the port allocator require separate accounting. |

For each allocation, audit/allocation-baseline.json and audit/allocation-current.json record its index, source owner, expression, payload and allocation/free phase. In each run, peak_ids identify simultaneous allocations and each phase lists the surviving indices. Null end means still live when tracing ended. These traces cover allocations routed through the port on the host. The simulator's static display mirror and RGB window conversion buffer are host-only. On target the HAL writes to the validated bitmap mapping and owns separate palette state.

| Host workload | Zero-denial boundary (bytes) |
|---|---:|
| Shelf | 986,332 |
| Pages / screen | 917,204 |
| Film loading | 999,434 |
| Darkroom browsing / prints | 932,820 |
| Landscape developer S / M / L | 596,538 / 728,665 / 851,182 |
| Populated medium darkroom through restoration | 1,026,149 |

The same workload failed the zero-denial criterion one byte below each measured boundary. See audit/phase-admission.json. These bounds depend on the input and phase sequence. Camera allocation metadata, alignment, filesystem buffers, stack and fragmentation change admission.

The application FLT is 238,380 bytes on disk. The revision-10 header contributes 36 bytes, text 203,732, data and rodata 22,272 and BSS 44,544. The loader requires one 270,584-byte resident allocation. Relocations occupy 11,268 bytes and imports 1,072 bytes on disk. CHDK module_load.c retains a shared uncached loader buffer sized to the largest table or 4,096 bytes. Its pool and any preexisting buffer matter when estimating incremental cost.

Subtracting only residency and the 16,384-byte requested task stack from the initial free heap leaves 800,736 bytes, before firmware activity or fragmentation. A further 11,268 bytes would be consumed if the loader scratch also came from that heap and were newly allocated. The application samples GetMemInfo in the worker after task creation and retains its provisional 256 KiB reserve. The observed integrated host requirement exceeds even the optimistic bound. Module separation alone would not reclaim the full deficit. Further work must reduce the two navigation canvases and the concurrent LUT, print index and progress-view storage. No ARAM, EXMEM or firmware-owned RAW buffer is credited.

The target build emits build/module/module.map and compiler per-function stack usage files. These do not establish nested call depth or runtime high-water marks. The 1,336-byte diagnostic FLT requests 1,180 resident bytes and uses the loader's 4,096-byte minimum scratch. Physical before/after snapshots, maximum contiguous block, post-unload recovery, filesystem overhead and actual worker stack usage remain pending.

The production roll peaks at 994,371 bytes through development and 1,026,149 bytes when explicitly navigating back. The active DNG developer defers enlargement scratch until the histogram has been released. During dither the indexed row is 720 bytes. An interrupted BMP write leaves the previously published print intact. Physical rename and flush semantics remain unmeasured.
