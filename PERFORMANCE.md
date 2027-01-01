# Integrated development and target memory

The medium CineStill 800T roll test uses a synthetic 5344×3950 DNG with a 5184×3888 crop. The populated production simulator peaked at 4,195,582 bytes at b578777. It now peaks at 771,814 bytes with an eight-byte host allocation header. The four output hashes match the earlier unrestricted adapter. The source hash is checked before and after. The 768 KiB, 896 KiB and full-ceiling runs complete with identical files. The 512 and 640 KiB runs refuse the photo and keep the negative.

| Allocation | Owner and lifetime | Effect on the peak |
|---|---|---|
| 123,686 | Film LUT plus coordinate tables, from developer open through processing | The retained UI canvases previously starved this allocation. The exact table still participates in the working set. |
| 345,600 | Canvas from navigation until active development | Replaced during development by two 5,760-byte eight-row bands. Recreated on return. The developer now writes each indexed row to a temporary sibling and verifies the BMP before rename. The gallery still loads a full print. |
| Up to 58,977 in the measured scenes | Packed background of the screen on show | Was a second 345,600-byte canvas. A screen bakes its background in the canvas, packs it, and repaints. Each row decodes alone. |
| 1,048,576 and 1,056,784 | Two periodic grain plates in enlargement | Per-row generation uses the original texel calculation and a bounded static array. Static storage is included in target BSS. |
| 1,036,800 | Full RGB contact sheet, after roll processing | The sheet reads thumbnail rows for the original histogram and dither passes. One RGB row and up to six thumbnail handles are used. |
| 86,400 | Active photograph halation grid | Overlaps the LUT and preview scratch until the processing pass completes. |
| 34,560 | Sixteen rows of preview RGB for the JPEG encoder | Reused on subsequent passes. Enlargements reread bounded sensor bands. |
| 129,940 charged | Process-lifetime font, film, and profile assets | Remain resident at simulator exit. UI frame storage, file handles, stdio buffers and tracer bookkeeping outside the port allocator require separate accounting. |

For each allocation, audit/allocation-baseline.json and audit/allocation-current.json record its index, source owner, expression, payload and allocation/free phase. In each run, peak_ids identify simultaneous allocations and each phase lists the surviving indices. Null end means still live when tracing ended. These traces cover allocations routed through the port on the host. The simulator's static display mirror and RGB window conversion buffer are host-only. On target the HAL writes to the validated bitmap mapping and owns separate palette state.

| Host workload | Zero-denial boundary (bytes) |
|---|---:|
| Shelf | 698,300 |
| Pages / screen | 603,812 / 604,582 |
| Film loading | 711,402 |
| Darkroom browsing / prints | 619,428 |
| Landscape developer S / M / L | 494,416 / 548,228 / 635,504 |
| Populated medium darkroom through restoration | 771,814 |

The same workload failed the zero-denial criterion one byte below each measured boundary. See audit/phase-admission.json. These bounds depend on the input and phase sequence. Camera allocation metadata, alignment, filesystem buffers, stack and fragmentation change admission.

The application FLT is 242,208 bytes on disk. The revision-10 header contributes 36 bytes, text 207,180, data and rodata 22,472 and BSS 44,544. The loader requires one 274,232-byte resident allocation. Relocations occupy 11,376 bytes and imports 1,144 bytes on disk. CHDK module_load.c retains a shared uncached loader buffer sized to the largest table or 4,096 bytes. Its pool and any preexisting buffer matter when estimating incremental cost.

Subtracting only residency and the 16,384-byte requested task stack from the initial free heap leaves 797,088 bytes, before firmware activity or fragmentation. A further 11,376 bytes would be consumed if the loader scratch also came from that heap and were newly allocated. The application samples GetMemInfo in the worker after task creation and retains its provisional 256 KiB reserve. Navigation and the darkroom at sizes S and M now fit that bound in both orientations. Size L does not. None of them fits under the 256 KiB reserve, so the module as built still refuses to open until a physical measurement justifies a smaller one.

| Full darkroom, 797,088-byte limit | S | M | L |
|---|---:|---:|---|
| Landscape | 737,898 | 771,814 | no (856,054); M is made instead |
| Portrait | 742,062 | 781,318 | no (870,310, or less with shorter passes); M is made instead |

The peaks above include a 2,048-byte trial allocation. A date stamp adds about 2,300 bytes at M.

The capture core and its module together leave 777,852 bytes. Landscape M fits there, stamped or not. Portrait M fits because its enlargement then sums fewer rows in each pass over the negative: more passes and time, the same picture. No ARAM, EXMEM or firmware-owned RAW buffer is credited.

The target build emits build/module/module.map and compiler per-function stack usage files. These do not establish nested call depth or runtime high-water marks. The 1,336-byte diagnostic FLT requests 1,180 resident bytes and uses the loader's 4,096-byte minimum scratch. Physical before/after snapshots, maximum contiguous block, post-unload recovery, filesystem overhead and actual worker stack usage remain pending.

The production roll peaks at 771,814 bytes, in the enlargement stage. The screen print is dithered first, as upstream does, and its tables are freed before the enlargement workspace is allocated. Navigating back no longer sets the peak. The active DNG developer defers enlargement scratch until the histogram has been released. During dither the indexed row is 720 bytes. An interrupted BMP write leaves the previously published print intact. Physical rename and flush semantics remain unmeasured.
