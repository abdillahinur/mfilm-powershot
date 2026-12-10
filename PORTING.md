# Reproducing the port

## Host

Requires Git, make, C99 compiler and Python 3.12. From this directory:

```sh
python3 -m venv build/venv
build/venv/bin/pip install -r requirements.txt
make host
make fetch-assets
make assets PYTHON=build/venv/bin/python
make test PYTHON=build/venv/bin/python
```

If upstream is absent, `python3 tools/stage.py --fetch` clones the pinned repository. All generated files belong under build/. A source update requires a deliberate lock update, regenerated audit, reviewed parity changes, and new reference comparisons.

The reference simulator runs from `build/mfilm/ml-dev/filmos/sim`; its scene files and generated font/profile blobs are there. Use a short relative mock-card path: original code has 64/128-byte on-camera path limits. Never point a host simulator at camera media. The port adapter is `build/host/sim`; `MF_MEMORY_LIMIT` bounds dynamic core allocations and `MF_STATE` selects a local persistence directory.

## Target provenance

`python3 tools/stage.py --chdk --fetch` stages CHDK r5560 plus the 100c subdirectory imported at r6092. The original 5560 base has no 100c subdirectory. This composite must not be presented as the source-exact supplied ZIP. Its license and SVN history are preserved. No firmware dump is downloaded or synthesized.

The locked xPack cross compiler is installed only under build/toolchain. The old CHDK build has compiler and host portability constraints; the port records needed flags and failures. Never replace missing firmware stubs with guessed addresses. A failed target link is a blocker, not a reason to disable core features or CRC checks silently.

## Physical validation

Read HARDWARE.md and TESTING.md. Diagnostics are prepared locally; installation or execution requires explicit user authorization. Nothing in a build command writes a card, opens a disk device, flashes firmware, or connects to a camera.
