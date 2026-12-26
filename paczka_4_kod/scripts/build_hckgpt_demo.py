"""scripts/build_hckgpt_demo.py - the hck_GPT demo for pcworkman.dev/features/hck-gpt/demo/app/.

hck_GPT answers in the browser, with the real code, on a simulated PC:

  * the Python code of hck_GPT and what it imports (hck_gpt, core, utils, hck_stats_engine,
    ui, three data files) is zipped as it is in the PUBLIC repository: --src must be a clean
    clone of it, and every file must be one git tracks there. Tests, question banks and
    settings/*.json are never packed;
  * scripts/hckgpt_demo/demo_pc.py is the simulated PC (fixed readings, two sudden shutdowns,
    a startup list, two weeks of history) and hckgpt_webdemo.py the bridge to the page;
  * Pyodide (CPython for WebAssembly, MPL-2.0) is NOT copied: the demo loads the copy the
    Central demo already serves at /central/demo/app/py/, so the browser keeps one cache.

The app page carries noindex: the landing pages /features/hck-gpt/demo/ are the ones to index.

    py scripts/build_hckgpt_demo.py --src <clean clone of github.com/HuckleR2003/PC_Workman_HCK>
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "features" / "hck-gpt" / "demo" / "app"
BRIDGE = Path(__file__).resolve().parent / "hckgpt_demo"
PYODIDE = "/central/demo/app/py/"
PACK_DIRS = ("hck_gpt", "core", "utils", "hck_stats_engine", "ui")
PACK_FILES = ("import_core.py", "data/process_library.json", "data/knowledge_cards.txt",
              "locales/en.json", "locales/pl.json")
NEVER = ("tests/", "settings/", "dist", "build/", "local_notes/", "devlog/")
PAGE_FILES = ("index.html", "demo.css", "demo.js", "demo-worker.mjs", "NOTICE.txt")


def tracked(src: Path) -> set:
    out = subprocess.run(["git", "-C", str(src), "ls-files"], capture_output=True, text=True, check=True).stdout
    return set(out.split("\n")) - {""}


def origin(src: Path) -> str:
    return subprocess.run(["git", "-C", str(src), "remote", "get-url", "origin"],
                          capture_output=True, text=True).stdout.strip()


def commit(src: Path) -> str:
    return subprocess.run(["git", "-C", str(src), "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip()


def files_to_pack(src: Path) -> list:
    pub = tracked(src)
    out = []
    for d in PACK_DIRS:
        for p in sorted((src / d).rglob("*.py")):
            rel = p.relative_to(src).as_posix()
            if "__pycache__" not in rel:
                out.append(rel)
    out += list(PACK_FILES)
    for rel in out:
        if rel.startswith(NEVER):
            sys.exit(f"refused: {rel} must never be in the demo")
        if rel not in pub:
            sys.exit(f"refused: {rel} is not a file of the public repository (git ls-files)")
    return out


def build(src: Path) -> None:
    if "HuckleR2003/PC_Workman_HCK" not in origin(src):
        sys.exit("--src must be a clone of github.com/HuckleR2003/PC_Workman_HCK")
    dirty = subprocess.run(["git", "-C", str(src), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    if dirty:
        sys.exit("--src has local changes; use a clean clone so the demo is exactly the public code")
    files = files_to_pack(src)
    OUT.mkdir(parents=True, exist_ok=True)
    zpath = OUT / "hckgpt_py.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in files:
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (src / rel).read_bytes())
        for name in ("demo_pc.py", "hckgpt_webdemo.py"):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (BRIDGE / name).read_bytes())
    zver = hashlib.sha256(zpath.read_bytes()).hexdigest()[:10]
    ver = hashlib.sha256(b"".join((BRIDGE / f).read_bytes() for f in PAGE_FILES) + zver.encode()).hexdigest()[:10]
    rev = commit(src)
    for name in PAGE_FILES:
        text = (BRIDGE / name).read_text(encoding="utf-8")
        text = (text.replace("__PYZIP_VERSION__", zver).replace("__VERSION__", ver)
                .replace("__PYODIDE__", PYODIDE).replace("__COMMIT__", rev)
                .replace("__ZIP_KB__", str(round(zpath.stat().st_size / 1024))))
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(files)} public files from {rev} + 2 demo files -> {zpath.relative_to(ROOT)} "
          f"({zpath.stat().st_size / 1024:.0f} KB); page {ver}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, type=Path, help="clean clone of the public repository")
    build(ap.parse_args().src.resolve())
