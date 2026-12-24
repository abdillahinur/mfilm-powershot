"""Report audited CFLA residency and package the standalone CHDK diagnostic."""
import hashlib
import json
import struct
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HEADER = struct.Struct("<4s8I")


def residency(image):
    if len(image) < HEADER.size:
        raise ValueError("truncated FLT header")
    magic, rev, entry, data, bss_size, reloc, imports, import_size, info = HEADER.unpack_from(image)
    if magic != b"CFLA" or rev != 10 or entry != HEADER.size:
        raise ValueError("expected a CHDK revision-10 FLT")
    if not entry <= data <= info < reloc <= imports <= len(image) or imports + import_size != len(image):
        raise ValueError("inconsistent FLT offsets")
    # module_load.c: b_open, get_buffer, load_module_file and link_module.
    scratch = (max(4096, imports - reloc, import_size) + 3) & ~3
    resident = reloc + bss_size
    return dict(header=entry, text=data-entry, data=reloc-data, bss=bss_size,
                resident=resident, relocations=imports-reloc, imports=import_size,
                loader_scratch=scratch, load_peak_requests=resident+scratch)


def main():
    image = (ROOT / "build/module/mfilm.flt").read_bytes()
    record = json.loads((ROOT / "audit/module-build.json").read_text())["artifacts"]["mfilm.flt"]
    digest = hashlib.sha256(image).hexdigest()
    if digest != record["sha256"] or len(image) != record["bytes"]:
        raise ValueError("module differs from audited artifact")
    report = residency(image)
    out = ROOT / "build/diagnostics"
    out.mkdir(parents=True, exist_ok=True)
    (out / "residency.json").write_text(json.dumps(dict(flt_sha256=digest, bytes=report), indent=2) + "\n")
    archive = out / "mfilm-diag.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        for src, dest in [("MFMEM.LUA", "CHDK/SCRIPTS/MFMEM.LUA"), ("README.md", "README.md")]:
            bundle.writestr(zipfile.ZipInfo(dest), (HERE / src).read_bytes())
        diagnostic = (ROOT/'build/diagnostic-module/mfdiag.flt').read_bytes()
        record = json.loads((ROOT/'audit/diagnostic-build.json').read_text())
        if hashlib.sha256(diagnostic).hexdigest() != record['artifacts']['mfdiag.flt']['sha256']:
            raise ValueError('diagnostic differs from audited artifact')
        bundle.writestr(zipfile.ZipInfo('CHDK/MODULES/MFDIAG.FLT'), diagnostic)
    print(hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name)
    print(json.dumps(report))
    print(archive)


if __name__ == "__main__":
    main()
