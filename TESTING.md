# Validation protocol

## Automated evidence

Run `make test` with the locked Python environment. Tests must record the actual command result. Planned suites: upstream inventory/locks; all profiles/table hashes; original versus port UI scenes; deterministic RAW development; CR2 decoding including ARM unaligned-load simulation; grain statistics; S/M/L JPEG and zoom; contact sheets; roll state corruption/truncation/restart; protected RAW/filesystem confinement; memory admission/failure; and target compiler/link/export checks.

Golden comparisons use an independently compiled, unmodified pinned upstream executable. Never call a port-generated picture its own golden. Identical source reused unchanged still needs integration checks. Original upstream sanitizer/card tests run in staging, never in the upstream checkout. Generated CR2/DNG files are synthetic fixtures, not camera captures.

Image-quality criteria retain upstream limits: `colourtest.py` uses 0.02 EV, mean dE2000 <=1, blown-channel difference <=0.02; the documented Darkrooms comparison uses mean dE2000 <=1 and worst block <=3. Pixel equality is required for the unchanged host renderer and deterministic same-input grain. DNG calibration needs actual target captures and a known developer reference before accuracy is certified.

Memory reports distinguish live/peak allocated payload, largest allocation, allocation-header overhead, resident assets, static data and task stack. Test refusal under a small limit and clean recovery. Camera heap budgets remain unchosen until diagnostic evidence exists.

## Pending physical checks

HW-USER-001/002/003 record user-reported physical CHDK boot/menu/capture/DNG decoding, free heap and benchmark results. No diagnostic has been run by this agent. The M-Film-specific checks below remain pending; raw geometry and the baseline CHDK capture prerequisite are confirmed.

| Check | Required evidence |
|---|---|
| Firmware identity | GM1.00C independently recorded; matching platform ID; CRC limitation acknowledged |
| Memory | Initial total free bytes confirmed at 1,087,704. Largest block and memory before/after M-Film shelf, S/M/L and unload remain pending |
| RAW/DNG | Original capture checksums, dimensions, strip layout/CFA/levels/balance, successful read in independent developer |
| Display | Active buffer geometry/pitch, all original colors, refresh, playback switch, Canon overdraw, recovery |
| Buttons | Press/release/hold for every physical key; ALT/half-shutter/exit behavior; no lost capture events |
| Capture/persistence | Single and burst, filename wrap/folder change, reboot during each persistence phase, repeated capture deduplication |
| SD throughput | Baseline CHDK sequential/block rates confirmed. M-Film workload read/write/close/seek latency and free-space/failure recovery remain pending |
| Development | All films, S/M/L, cancel/retry, missing/corrupt DNG, memory denial, input checksums unchanged |
| Lifecycle | Load/unload, sleep, battery, playback concealment, Canon-menu handoff, long-running HUD |
| Desktop | Roll logs/table compatibility and actual Darkrooms import of PowerShot DNG |

Explicit authorization is required before copying or running scripts on the camera. Camera reports must be stored separately from host evidence.
