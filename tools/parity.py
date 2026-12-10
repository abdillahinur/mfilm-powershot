#!/usr/bin/env python3
"""Generate explicit requirements and coverage annexes from the pinned audit."""
import json
import re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
A=json.loads((ROOT/'audit/upstream.json').read_text())
BASE='https://github.com/HNGSeries/mfilm-canon-film-simulation/blob/'+A['upstream']['commit']+'/'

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
        add(kind,name,[source(path,token)],target=target,limit=limit)
    for p in A['profiles']:
        add('film',f"{p['index']:02} {p['parameters']['name']} ({p['key']})",p['sources'],
            'original parameters, canister and '+p['table_source']+' table',tests='planned: all-film table/development regression',
            limit='No stock is measured against physical film upstream; target calibration pending')
    for s in A['settings']:
        add('setting',s,[source('fos.h',s)],tests='planned: serialization/menu/control tests',limit='Physical applicability, CHDK capability and setting effect need verification')
    for m in A['menus']:
        add('menu',m['label']+' / '+m['binding'],[m['source']],tests='planned: scene rendering and interaction')
    for s in A['scenes']:
        add('scene',Path(s).stem,[s+':1'],tests='planned: original-versus-adapter frame comparison',limit='Host replay proves rendering only; no camera input/display evidence')
    hardware=json.loads((ROOT/'audit/hardware.json').read_text())
    for capability in hardware['passes']:
        add('hardware',capability,['ml-dev/filmos/fos.h:1'],
            host='platform prerequisite; see HARDWARE.md / audit/hardware.json',
            target='PASS: user-reported physical CHDK validation',tests='HW-USER-001: '+capability,
            limit='Experimental CHDK 1.5.0-5560/100c; newly built M-Film artifacts unverified')
    raw=hardware['raw']
    add('hardware',f"DNG {raw['dng_version']}: {raw['width']}×{raw['height']}, {raw['bits_per_sample']}-bit, {raw['samples']} samples, {raw['payload_bytes']} payload bytes",
        ['ml-dev/filmos/fos_dev.c:1'],host='strict DNG ingress implemented; synthetic regression passes',
        target='CONFIRMED: user-reported physical capture and decode',tests='HW-USER-001; tests/test_dng.py',
        limit='Capture files were not attached; port-specific color/crop/processing checks pending')
    for capability in hardware['unverified']:
        add('hardware',capability,['ml-dev/filmos/fos.h:1'],host='pending',target='UNVERIFIED',
            tests='pending physical test',limit='HW-USER-001 explicitly leaves this unverified')
    # Coverage of every tracked artifact, including tooling, docs and media, is explicit.
    for f in A['files']:
        add('artifact',f['path'],[f['path']+':1'],host='inventoried SHA-256; retained unchanged',tests='tools/audit.py --check',
            target='integration/reference asset',limit='Inventory coverage does not imply semantic or hardware acceptance')
    return rows


def link(ref):
    p,_,n=ref.partition(':')
    return f'[{p}:{n}]({BASE}{p}#L{n})'


def main():
    rows=generate()
    (ROOT/'audit/parity.json').write_text(json.dumps(rows,indent=2)+'\n')
    text=['# Upstream parity matrix','',f"Baseline: `{A['upstream']['commit']}` (v{A['upstream']['version']}). Full parity is **not achieved**.",
          '',f"Derived inventory: {len(A['profiles'])} profiles, {len(A['settings'])} settings, {len(A['menus'])} menu rows, {len(A['scenes'])} replay scenes, {len(A['files'])} tracked artifacts. [Machine-readable requirements](audit/parity.json) include every row and its sources, implementation, test status and limitation.",
          '', '“Reused” describes source reuse, not a passing test. “Pending” is not an omission or acceptance waiver. Physical-only absences require an explicit equivalent or recorded limitation. Closed-source Darkrooms features remain external requirements.',
          '', 'The artifact annex covers the entire tracked tree and hashes every binary. [The full audit](audit/upstream.json) additionally indexes source strings, functions, documentation headings and all film parameters. Automated indexing cannot certify that every semantic edge case has been manually reviewed; that review remains open.',
          '', '## Behavior, film, settings, menus and scenes','', '| ID | Requirement | Upstream evidence | Host implementation | Target | Tests | Remaining limit |', '|---|---|---|---|---|---|---|']
    for r in rows:
        if r['category']=='artifact': continue
        text.append('| '+' | '.join([r['id'],r['requirement'],', '.join(map(link,r['sources'])),r['implementation'],r['target'],r['tests'],r['limitations']])+' |')
    text+=['','## Entire-tree artifact coverage','', 'Each file is listed in audit/parity.json as an ARTIFACT requirement, with size/SHA in audit/upstream.json. Original assets are retained, not redrawn. Release metadata is retained separately in audit/releases.json (including assets, digests and release notes). CI/build scripts, translated documentation, binaries, samples, website, fonts, film-generation/tuning tools, ML patches and simulator fixtures are all included. Release executables are not executed in this audit.','']
    (ROOT/'PARITY.md').write_text('\n'.join(text))
    print(f'{len(rows)} traced rows generated')


if __name__=='__main__': main()
