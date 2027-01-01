#!/usr/bin/env python3
"""Generate explicit requirements and coverage annexes from the pinned audit."""
import json
import re
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
A=json.loads((ROOT/'audit/upstream.json').read_text())
BASE='https://github.com/HNGSeries/mfilm-canon-film-simulation/blob/'+A['upstream']['commit']+'/'
LOCK=json.loads((ROOT/'locks/sources.json').read_text())

# Each line is a distinct behavior, including less visible error and lifecycle paths.
BEHAVIORS='''
shelf|Four groups, cross-process placement, top-dial navigation|fos_shelf.c|shelf_enter
shelf|Inertial scrolling, hold acceleration, spring settling|fos_shelf.c|shelf_update
shelf|3D canisters, reflections, filtered labels, texture quality adaptation|fos_film.c|fos_can_draw
shelf|Film descriptors, rated ISO, process, look ratings|fos_shelf.c|shelf_draw
shelf|36, 24 and 12 exposure selection and animated roll loading|fos_shelf.c|shelf_key
shelf|Recently loaded films and remembered selection|fos_shelf.c|FS_RECENT
shelf|Sample photo preview for each film|fos_shelf.c|sample
ui|Boot wordmark and animated iris|fos_ui.c|boot
ui|Home navigation and context-dependent primary action|fos_pages.c|home_enter
ui|Roll detail page and recent exposure details|fos_pages.c|roll_draw
ui|Shutter curtain entering and leaving shooting|fos_ui.c|shutter
ui|Screen fade and reduced-motion page-fade setting|fos_ui.c|GO_FADE
ui|Bottom confirmation sheet, third action and toast|fos_ui.c|ui_sheet3
ui|Dirty-row presentation and Canon overdraw repair|fos_ui.c|fos_ui_overdrawn
ui|Help hints, icons, battery, status and clock|fos_ui.c|ui_status_bar
ui|About, version, support QR and attribution|fos_pages.c|Support
ui|Missing asset/allocation failure handling|fos_ui.c|fos_ui_run
roll|Loading applies ISO, WB and preview picture-style parameters|../fork/src/filmroll.c|apply_film
roll|Raw/JPEG quality warning and raw capture log|../fork/src/filmroll.c|poll_frames
roll|Single/burst frame detection and filename wrap|../fork/src/filmroll.c|poll_frames
roll|Persistent roll number, loaded film, exposures and count|../fork/src/filmroll.c|roll_loaded
roll|Wind reminder, SET advance and shutter count feedback|../fork/src/filmroll.c|need_wind
roll|End of roll, Basic develop, Realistic rewind|fos_pages.c|roll_key
roll|Early rewind and new roll without losing previous files|../fork/src/filmroll.c|rewind_roll
roll|Append-compatible logs across DCIM folders and restart|../fork/src/filmroll.c|write_header
roll|Reapply film settings after manual changes|../fork/src/filmroll.c|FA_REAPPLY
roll|Playback interception hides undeveloped frames|../fork/src/filmroll.c|play_lock
roll|Startup selection, boot animation and Canon menu handoff|../fork/src/filmroll.c|startup_picker
hud|Classic aperture scale, meter needle and red LEDs|fos_hud.c|fos_hud_draw
hud|Minimal readout|fos_hud.c|FOS_HUD_MINIMAL
hud|Rangefinder bright lines, meter and focus patch|fos_hud.c|FOS_HUD_RANGE
hud|Clean viewfinder and transient shot count|fos_hud.c|FOS_HUD_CLEAN
hud|Split-image decoration and focus setting|fos_hud.c|focus_screen
hud|Half-shutter lighting, dial wake and blink timing|../fork/src/filmroll.c|leds_until
hud|Battery exact/level display and enable preference|fos_hud.c|batt
hud|DSLR top plate and partial-row overlay repair|fos_hud.c|fos_hud_plate
hud|Manual-lens aperture control and meter correction|../fork/src/filmroll.c|step_manual_fstop
darkroom|Discover/sort all roll logs, loaded and unknown film states|fos_lab.c|fos_lab_scan
darkroom|Find alternate DCIM folder, Adobe names and missing RAW|fos_lab.c|fos_lab_frames
darkroom|Single roll and all-roll development queue|fos_dark.c|dark_queue_add
darkroom|Prevent development/deletion of a loaded roll|fos_dark.c|in_camera
darkroom|Progress, ETA, animated latent print and completion|fos_dark.c|develop_draw
darkroom|Asynchronous budgeted work, cancel and retry|fos_dark.c|develop_update
darkroom|Busy power inhibition, dim/restore and battery reporting|fos_dark.c|FA_BUSY
darkroom|Skip existing prints and regenerate missing outputs|fos_dark.c|develop_enter
darkroom|Specific per-frame failure and missing-table errors|fos_dark.c|last_error
darkroom|Delete prints; explicit whole-roll workflow|fos_lab.c|fos_lab_delete
darkroom|Short-name fallback and failed-write cleanup|fos_lab.c|make_tagged
gallery|Contact sheet, frame navigation, details and empty state|fos_dark.c|prints_enter
gallery|Zoom and pan with streamed FOZ1 source|fos_dark.c|prints_key
gallery|Photo-specific palette and fixed overlay colors|fos_dark.c|fos_port_photo
gallery|Six by four contact sheet with missing-print cells|fos_dev.c|fos_dev_sheet
pipeline|CR2/TIFF bounds, sensor metadata and lossless-JPEG parsing|fos_dev.c|parse_tiff
pipeline|Huffman decode, prediction, slices and ARM alignment|fos_dev.c|unpack
pipeline|Streaming CFA accumulation and orientation|fos_dev.c|scatter
pipeline|Masked black, camera white and per-frame clipping|fos_dev.c|white_clip
pipeline|MakerNote white balance and daylight fallback logging|fos_dev.c|setup_colour
pipeline|Camera color matrix to linear sRGB in fixed point|fos_dev.c|setup_colour
pipeline|Negative scanner key and slide exposure|fos_dev.c|stage_key
pipeline|Position-dependent vignette|fos_dev.c|vig
pipeline|Quarter-grid halation, separable spread and self-glow subtraction|fos_dev.c|stage_glow
pipeline|33-cube Cineon LUT hash checking and tetrahedral interpolation|fos_dev.c|lut_apply
pipeline|Film model curves, selective hues and monochrome mix|fos_dev.c|fos_film_color
pipeline|Deterministic spatial grain seed, clumps, tone weight and size resolution|fos_dev.c|finish_grain
pipeline|Palette median cut and error diffusion|fos_dev.c|median_cut
pipeline|S/M/L prints, aspect/orientation, banded big processing|fos_dev.c|big_setup
pipeline|Date stamp at each print size|fos_dev.c|stamp_row
pipeline|Quality-92 software JPEG, 4:2:0 and row streaming|fos_jpeg.c|fos_jpeg
pipeline|Indexed BMP metadata/thumbnail and FOZ1 zoom serialization|fos_print.c|fos_print_load
pipeline|Error/OOM cleanup and incremental preview|fos_dev.c|fos_dev_free
interop|Stable film keys, roll text and JPEG folders|fos_lab.c|day_dir
interop|Desktop-compatible same-byte film tables|tools/gentables.py|main
interop|Measured-reference fitting, validation and developer tuning|../films/measure.py|main
interop|Darkrooms full-resolution EXIF and contact-sheet workflow|../../README.md|Darkrooms
interop|Darkrooms DNG acceptance for PowerShot|../../README.md|Darkrooms
distribution|English/Thai website, WASM camera and browser controls|web/web.c|fos_ui
distribution|Installer, release names and camera status table|../../site/js/install.js|install
distribution|Pay-what-you-want download and desktop download links|../../site/js/download.js|download
distribution|Build matrix, camera patches, source pins and release packaging|../../.github/workflows/camera.yml|name
'''


# Requirements the capture experiment covers on the host: implementation, test, remaining limit.
CAPTURE={
    'Raw/JPEG quality warning and raw capture log':
        ('receipts, roll log and a resident warning text with a beep','test_failed_and_disabled_raw_never_name_a_stale_file; test_viewfinder_count_and_signals',
         'Hook, text and sound compiled only; a frame without a DNG is listed as a JPEG in the darkroom'),
    'Single/burst frame detection and filename wrap':
        ('one receipt per RAW hook; no file-number differencing to wrap','test_queue_overflow_is_reported_by_the_next_receipt',
         'Burst timing, hook coverage in each mode and card contention unmeasured'),
    'Persistent roll number, loaded film, exposures and count':
        ('arming record, receipts and state slots reconciled','test_roll_across_launches_and_reboots',
         'The resident count is a plain text line, not the original viewfinder; physical display unverified'),
    'End of roll, Basic develop, Realistic rewind':
        ('two beeps and END at the last frame; the core opens the end-of-roll page; rewind closes the log','test_roll_end_rewind_and_next_roll; test_end_page_and_set_button; test_settings_and_end_page',
         'Entering ALT, starting the module and sound compiled only; refused while the 256 KiB reserve stands'),
    'Wind reminder, SET advance and shutter count feedback':
        ('resident blinking WIND text cleared by SET; upstream default and setting','test_winding; test_end_page_and_set_button; test_settings_and_end_page',
         'Key handling and text compiled only; plain text, not the original viewfinder'),
    'Reapply film settings after manual changes':
        ("module sets Canon's ISO again", 'test_settings_and_end_page', 'ISO only; no CHDK accessor for white balance or picture style'),
    'Playback interception hides undeveloped frames':
        ("core opens the prints on PLAY unless PLAY is CHDK's ALT button", 'test_power_on_and_play_button; test_power_on_and_play_settings_outlive_the_roll', "PLAY is the ALT button by default, and then Canon's playback stays reachable; key handling compiled only"),
    'Startup selection, boot animation and Canon menu handoff':
        ('core opens shelf or boot animation at power-on, with a crash guard', 'test_power_on_and_play_button; test_power_on_and_play_settings_outlive_the_roll', 'Crash guard, ALT entry and module start compiled only'),
    'Early rewind and new roll without losing previous files':
        ('previous receipts and logs retained; used numbers skipped','test_loading_and_rewinding',
         'Camera filesystem behavior unverified'),
    'Append-compatible logs across DCIM folders and restart':
        ('logs rebuilt from receipts and merged with existing lines','test_configured_raw_folders_and_new_dcim_folder; test_interrupted_log_update_recovers',
         'Canon folder rollover unobserved'),
}


def source(path,token):
    p=(ROOT/'upstream-mfilm/ml-dev/filmos'/path).resolve()
    if not p.exists(): return f'ml-dev/filmos/{path}'
    rel=p.relative_to(ROOT/'upstream-mfilm').as_posix()
    lines=p.read_text().splitlines()
    return f'{rel}:{next((i for i,l in enumerate(lines,1) if token in l),1)}'


def generate():
    rows=[]
    def add(kind,name,refs,host='reused; integration pending',target='pending',tests='planned',limit='Camera behavior unverified'):
        rows.append(dict(id=f'{kind.upper()}-{1+sum(r["category"]==kind for r in rows):03}',category=kind,
                         requirement=name,sources=refs,implementation=host,target=target,tests=tests,limitations=limit))
    for line in BEHAVIORS.strip().splitlines():
        kind,name,path,token=line.split('|')
        limit='Camera behavior unverified'
        target='pending'
        if kind=='distribution': limit='Existing upstream tooling retained; PowerShot distribution/WASM mapping pending'
        if 'DSLR top' in name or 'Manual-lens' in name:
            target='physically inapplicable / equivalent controls unresolved'; limit='Fixed lens; no optical SLR finder or adjustable iris. Original host behavior retained.'
        if 'Darkrooms' in name:
            target='external blocker'; limit='Closed-source app absent; no PowerShot import evidence or EXIF golden fixtures'
        if 'whole-roll' in name:
            limit='Port protects RAW originals; whole-roll operation must retain originals and disclose that limit'
        if name in CAPTURE:
            host,test,limit=CAPTURE[name]
            add(kind,name,[source(path,token),'evidence/CAPTURE.md'],host='experiment: '+host,target='ARM core and module link; physical execution pending',
                tests='tests/test_capture.py: '+test,limit=limit)
            continue
        add(kind,name,[source(path,token)],target=target,limit=limit)
    for p in A['profiles']:
        add('film',f"{p['index']:02} {p['parameters']['name']} ({p['key']})",p['sources'],
            'original parameters, canister and '+p['table_source']+' table',tests='tests/test_regression.py: original and adapter stamped S BMP/JPEG bytes match on synthetic CR2',
            limit='No stock is measured against physical film upstream; target calibration pending')
    for s in A['settings']:
        add('setting',s,[source('fos.h',s)],tests='planned: serialization/menu/control tests',limit='Physical applicability, CHDK capability and setting effect need verification')
    for m in A['menus']:
        add('menu',m['label']+' / '+m['binding'],[m['source']],tests='planned: scene rendering and interaction')
    for s in A['scenes']:
        add('scene',Path(s).stem,[s+':1'],host='PASS: frame/palette sequences match independent original on empty mock card',
            tests='tests/test_regression.py: test_all_ui_scenes_match_original',limit='Script replay does not verify capture, populated-card workflows or physical rendering')
    add('module', 'Cross-build the film OS and CHDK HAL as a platform module',
        ['evidence/tools/build_module.py:1', 'evidence/audit/module-build.json:1'],
        host='ARM ELF converted to CFLA revision 10', target='physical load pending',
        tests='pinned elf2flt and fltdump', limit='Runtime ABI, heap fit and rendering unverified')
    add('ingress', 'Apply the CHDK DNG constant-zero bad-pixel opcode',
        ['chdk-base/core/raw.c:367', 'evidence/src/common/dng.c:1'],
        host='synthetic corrected samples match the reference mosaic',
        tests='tests/test_dng.py', limit='All-zero neighbourhoods fail. Camera image quality unverified.')
    add('darkroom', 'Wait for battery, heat and card space; continue at the unfinished photograph',
        ['evidence/patches/mfilm/0029-wait-for-the-camera.patch:1', 'evidence/src/common/hold.c:1'],
        host='injected readings: outputs unchanged, restart completes only missing photographs',
        target='ARM module link; physical readings pending', tests='tests/test_hold.py',
        limit='Port addition. Limits are policy, not measured; backlight dimming unavailable in the pinned CHDK')
    add('ingress', 'Discover DNG frames from roll logs',
        [source('fos_lab.c','open_frame_file'), 'evidence/patches/mfilm/0007-find-logged-dng.patch:1'],
        host='host DCIM lookup and JPEG fallback verified', tests='tests/test_lab.py',
        limit='Logged names can come from capture receipts; camera filenames unobserved')
    hardware=json.loads((ROOT/'audit/hardware.json').read_text())
    source_files={
        'CHDK autoboot':'chdk-base/loader/ixus285_elph360hs/main.c:1',
        'CHDK splash screen':'chdk-base/core/main.c:1',
        'ALT mode':'chdk-base/core/kbd_process.c:1',
        'CHDK menu navigation':'chdk-base/core/gui.c:1',
        'RAW/DNG configuration':'chdk-base/core/gui.c:1',
        'Physical image capture':'chdk-port/platform/ixus285_elph360hs/sub/100c/capt_seq.c:1',
        'Simultaneous JPEG and DNG generation':'chdk-base/core/raw.c:1',
        'DNG metadata and packed sensor data decoding':'chdk-base/modules/dng.c:1'
    }
    for capability in hardware['passes']:
        add('hardware',capability,[source_files[capability],'evidence/audit/hardware.json:1'],
            host='platform prerequisite; see HARDWARE.md / audit/hardware.json',
            target='PASS: user-reported physical CHDK validation',tests='HW-USER-001: '+capability,
            limit='Experimental CHDK 1.5.0-5560/100c; newly built M-Film artifacts unverified')
    raw=hardware['raw']
    add('hardware',f"DNG {raw['dng_version']}: {raw['width']}×{raw['height']}, {raw['bits_per_sample']}-bit, {raw['samples']} samples, {raw['payload_bytes']} payload bytes",
        ['chdk-base/platform/ixus285_elph360hs/platform_camera.h:1','evidence/audit/hardware.json:1'],host='strict DNG ingress implemented; synthetic regression passes',
        target='CONFIRMED: user-reported physical capture and decode',tests='HW-USER-001; tests/test_dng.py',
        limit='Capture files were not attached; port-specific color/crop/processing checks pending')
    for capability in hardware['unverified']:
        if capability=='Available RAM and largest allocation': capability='Largest contiguous allocation (total free heap now confirmed)'
        if capability=='Processing and SD throughput': capability='Actual M-Film processing throughput and random-seek/flush latency (SD benchmarks confirmed)'
        add('hardware',capability,['evidence/audit/hardware.json:1','evidence/audit/memory-hardware.json:1','evidence/audit/benchmark-hardware.json:1'],host='pending',target='UNVERIFIED',
            tests='pending physical test',limit='HW-USER-001 explicitly leaves this unverified')
    mem=json.loads((ROOT/'audit/memory-hardware.json').read_text())
    add('memory',f"Hard initial total free heap: {mem['free_heap_bytes']:,} bytes; maximum contiguous block unknown",
        ['chdk-base/core/memmgmt.c:1','evidence/audit/memory-hardware.json:1'],
        host='charged allocation ceiling and separate block limit enforced',target='total measured; largest block unverified',
        tests='HW-USER-002/003; tests/test_memory.py; tests/state_test.c',limit='Module, stack, file and camera allocator overhead also need admission')
    add('memory',f"CHDK size {mem['chdk_size_bytes']:,} bytes; load address {mem['chdk_load_address']}",
        ['chdk-port/platform/ixus285_elph360hs/sub/100c/makefile.inc:1','evidence/audit/memory-hardware.json:1'],
        host='source load address agrees with physical report',target='CONFIRMED',tests='HW-USER-002/003',limit='Newly linked firmware/module layout still requires validation')
    add('memory','Native RAW lifetime, ARAM and EXMEM ownership; no additional pool assumed',
        ['chdk-base/platform/ixus285_elph360hs/lib.c:1','chdk-port/platform/ixus285_elph360hs/sub/100c/stubs_entry.S:1','chdk-base/core/memmgmt.c:1'],
        host='source audit and bounded-store design in MEMORY.md',target='UNVERIFIED; zero memory credited',tests='source audit; physical ownership/corruption checks pending',
        limit='No native buffer or extra pool borrowed, allocated or enabled')
    bench=json.loads((ROOT/'audit/benchmark-hardware.json').read_text())
    for name,value in [('CPU synthetic MIPS',bench['cpu_mips']),('screen',bench['screen']),('cached/uncached memory KB/s',bench['memory_KB_per_s']),
                       ('text output',bench['text']),('SD KB/s',bench['sd_KB_per_s'])]:
        add('benchmark',name+': '+json.dumps(value,separators=(',',':')),
            ['chdk-base/modules/gui_bench.c:1','evidence/audit/benchmark-hardware.json:1'],
            host='transfer-only budgets in MEMORY.md',target='MEASURED: user-reported physical benchmark',tests='HW-USER-003',
            limit='Benchmark rates are not application FPS or image-development estimates')
    profile_path=ROOT/'audit/memory-profile.json'
    if profile_path.exists():
        stages={}
        for case in json.loads(profile_path.read_text())['cases']:
            p=case['allocation_profile']
            if not p: continue
            for stage in p['stages']:
                name=stage['name'];record=stages.setdefault(name,dict(peak=0,request=0,failures=0))
                record['peak']=max(record['peak'],stage['peak_charged']);record['request']=max(record['request'],stage['largest_request'])
                record['failures']+=stage['failures']
        for name,p in stages.items():
            add('memory',f"{name}: host peak {p['peak']:,} charged bytes; largest request {p['request']:,} bytes",
                [source('fos_dev.c' if name.startswith('dev:') else 'fos_ui.c','dev_step' if name.startswith('dev:') else 'ui_alloc'),'evidence/audit/memory-profile.json:1'],
                host='measured stage telemetry; allocation counters retained',target='integrated memory fit pending',
                tests='tools/profile_memory.py; tests/test_memory.py',limit='Host payload + port headers; excludes target code/stack/file buffers/allocator overhead')
    # Coverage of every tracked artifact, including tooling, docs and media, is explicit.
    for f in A['files']:
        add('artifact',f['path'],[f['path']+':1'],host='inventoried SHA-256; retained unchanged',tests='tools/audit.py --check',
            target='integration/reference asset',limit='Inventory coverage does not imply semantic or hardware acceptance')
    return rows


def link(ref):
    p,_,n=ref.partition(':')
    if p.startswith('chdk-base/'):
        return f'[{p}:{n}](https://github.com/eoschdk/trunk/blob/{LOCK["chdk"]["base_commit"]}/{p[len("chdk-base/"):]}#L{n})'
    if p.startswith('chdk-port/'):
        return f'[{p}:{n}](https://github.com/eoschdk/trunk/blob/{LOCK["chdk"]["port_commit"]}/{p[len("chdk-port/"):]}#L{n})'
    if p.startswith('evidence/'):
        return f'[{p[len("evidence/"):]}]({p[len("evidence/"):]})'
    return f'[{p}:{n}]({BASE}{p}#L{n})'


def main():
    rows=generate()
    json_text=json.dumps(rows,indent=2)+'\n'
    text=['# Upstream parity matrix','',f"Baseline: `{A['upstream']['commit']}` (v{A['upstream']['version']}). Full parity is **not achieved**.",
          '',f"Derived inventory: {len(A['profiles'])} profiles, {len(A['settings'])} settings, {len(A['menus'])} menu rows, {len(A['scenes'])} replay scenes, {len(A['files'])} tracked artifacts. [Machine-readable requirements](audit/parity.json) include every row and its sources, implementation, test status and limitation.",
          '', '“Reused” describes source reuse, not a passing test. “Pending” is not an omission or acceptance waiver. Physical-only absences require an explicit equivalent or recorded limitation. Closed-source Darkrooms features remain external requirements.',
          '', 'The artifact annex covers the entire tracked tree and hashes every binary. [The full audit](audit/upstream.json) additionally indexes source strings, functions, documentation headings and all film parameters. Automated indexing cannot certify that every semantic edge case has been manually reviewed; that review remains open.',
          '', 'Hardware, memory and benchmark updates: HW-USER-001/002/003. The hard initial total free heap is 1,087,704 bytes; maximum contiguous allocation remains unknown. See HARDWARE.md and MEMORY.md. The standalone landscape developer fits this ceiling on the host. The populated host darkroom develops one medium photograph under this ceiling. Post-load target admission remains open.',
          '', '## Behavior, film, settings, menus, scenes and platform constraints','', '| ID | Requirement | Source / evidence | Host implementation | Target | Tests | Remaining limit |', '|---|---|---|---|---|---|---|']
    for r in rows:
        if r['category']=='artifact': continue
        text.append('| '+' | '.join([r['id'],r['requirement'],', '.join(map(link,r['sources'])),r['implementation'],r['target'],r['tests'],r['limitations']])+' |')
    text+=['','## Entire-tree artifact coverage','', 'Each file is listed in audit/parity.json as an ARTIFACT requirement, with size/SHA in audit/upstream.json. Original assets are retained, not redrawn. Release metadata is retained separately in audit/releases.json (including assets, digests and release notes). CI/build scripts, translated documentation, binaries, samples, website, fonts, film-generation/tuning tools, ML patches and simulator fixtures are all included. Release executables are not executed in this audit.','']
    md_text='\n'.join(text)
    for path,content in [(ROOT/'audit/parity.json',json_text),(ROOT/'PARITY.md',md_text)]:
        if '--check' in sys.argv:
            if not path.exists() or path.read_text()!=content: raise SystemExit(f'{path.name} is stale; run python3 tools/parity.py')
        else:path.write_text(content)
    print(f'{len(rows)} traced rows generated')


if __name__=='__main__': main()
