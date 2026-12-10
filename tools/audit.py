#!/usr/bin/env python3
"""Read-only, deterministic inventory of the pinned upstream; no feature count assumptions."""
import ast
import hashlib
import importlib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
UP = ROOT / "upstream-mfilm"
PIN = "7aad4c6f130fa6e43cd7cecba18757c04f5bcc4e"


def git(*args):
    return subprocess.check_output(["git", "-C", str(UP), *args], text=True).strip()


def generate():
    if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain", "--untracked-files=all"):
        raise SystemExit("upstream checkout differs from audited pin; refusing to audit another tree")
    files, symbols, headings, strings = [], [], [], []
    for rel in git("ls-files").splitlines():
        data = (UP / rel).read_bytes()
        rec = dict(path=rel, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        try:
            src = data.decode("utf-8")
            if "\0" in src:
                raise UnicodeError()
        except UnicodeError:
            rec["kind"] = "binary"
        else:
            rec.update(kind="text", lines=len(src.splitlines()))
            for i, line in enumerate(src.splitlines(), 1):
                if line.startswith("#") and rel.endswith((".md", ".rst")):
                    headings.append(dict(source=f"{rel}:{i}", text=line))
                if rel.endswith((".c", ".h")):
                    m = re.match(r"^(?:static\s+)?(?:__attribute__\s*\(\(.*?\)\)\s*)?(?:[\w*]+\s+)+\**(\w+)\s*\([^;]*$", line)
                    if m:
                        symbols.append(dict(source=f"{rel}:{i}", name=m[1]))
                    for s in re.findall(r'"((?:[^"\\]|\\.)*)"', line):
                        if s:
                            strings.append(dict(source=f"{rel}:{i}", text=s))
            if rel.endswith(".py"):
                tree = ast.parse(src, filename=rel)
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        symbols.append(dict(source=f"{rel}:{node.lineno}", name=node.name))
        files.append(rec)
    sys.path.insert(0, str(UP / "ml-dev/films"))
    sys.path.insert(0, str(UP / "ml-dev/filmos/tools"))
    films = importlib.import_module("films")
    gen = importlib.import_module("genfilms")
    spektra = importlib.import_module("spektra")
    builtin = gen.builtin_keys()
    keys = builtin + [k for k in films.FILMS if k not in builtin]
    profiles = []
    for idx, key in enumerate(keys):
        sources = []
        for rel in ("ml-dev/films/films.py", "ml-dev/films/filmluts.py", "ml-dev/filmos/fos_film.c"):
            for n, line in enumerate((UP / rel).read_text().splitlines(), 1):
                if re.search(r'["\x27]' + re.escape(key) + r'["\x27]', line):
                    sources.append(f"{rel}:{n}")
                    break
        f = films.FILMS[key]
        profiles.append(dict(index=idx, key=key, parameters=f, sources=sources,
                             table_source="spektrafilm" if key in spektra.KEYS else "lut" if f.get("lut", "").startswith("filmluts/") else "look"))
    header = (UP / "ml-dev/filmos/fos.h").read_text()
    settings = list(dict.fromkeys(re.findall(r"\bFS_[A-Z_]+\b", header)))
    settings.remove("FS_COUNT")
    ui = (UP / "ml-dev/filmos/fos_ui.h").read_text()
    screens = list(dict.fromkeys(re.findall(r"\bSCR_[A-Z_]+\b", ui)))
    menus = []
    path = "ml-dev/filmos/fos_pages.c"
    for n, line in enumerate((UP / path).read_text().splitlines(), 1):
        m = re.search(r'\{ "([^"]*)".*?\b(IT_\w+),\s*(\w+)', line)
        if m:
            menus.append(dict(label=m[1], type=m[2], binding=m[3], source=f"{path}:{n}"))
    return dict(upstream=dict(url=git("remote", "get-url", "origin"), commit=PIN, tree=git("rev-parse", "HEAD^{tree}"), version=(UP / "VERSION").read_text().strip()),
                files=files, profiles=profiles, settings=settings, screens=screens, menus=menus,
                symbols=symbols, documentation_headings=headings, source_strings=strings,
                scenes=[x["path"] for x in files if x["path"].startswith("ml-dev/filmos/sim/scenes/")])


def main():
    data = generate()
    out = ROOT / "audit/upstream.json"
    encoded = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv:
        if not out.exists() or out.read_text() != encoded:
            raise SystemExit("audit inventory is stale: run python3 tools/audit.py")
    else:
        out.parent.mkdir(exist_ok=True)
        out.write_text(encoded)
    print(f"Audited {len(data['files'])} tracked files; {len(data['profiles'])} profiles; "
          f"{len(data['settings'])} settings; {len(data['menus'])} menu items; {len(data['scenes'])} scenes")


if __name__ == "__main__":
    main()
