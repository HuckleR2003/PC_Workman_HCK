"""scripts/build_central_demo.py - PC Workman Central demo for pcworkman.dev/central/demo/app/.

Takes the PUBLIC demo package of Central (pcw_central, the same code as the demo repository)
and makes a static copy that runs in the browser:

  * the interface (pcw_central/web) is copied as it is, with four small, checked patches:
    root paths -> relative paths, fetch("/api/...") -> window.pcwDemo.fetch, and the
    "Copy link" address;
  * the Python code is zipped (central_py.zip) and runs in Pyodide in a Web Worker
    (scripts/central_demo/pcw_webdemo.py calls Central's own request handler, no socket);
  * Pyodide (CPython for WebAssembly, MPL-2.0) is copied from --pyodide into app/py/.

The app page carries noindex in its HTML: the landing pages /central/demo/ are the ones to index.
Every patch must match exactly once, or the build stops (so a change upstream is never silently lost).

    py scripts/build_central_demo.py --src <path to the demo repo> [--pyodide <dir with pyodide.mjs>]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "central" / "demo" / "app"
BRIDGE = Path(__file__).resolve().parent / "central_demo"
DEFAULT_SRC = Path.home() / "Desktop" / "HCK_Labs" / "DO_WGRANIA_CENTRAL_PREVIEW" / "repo"
PYODIDE_FILES = ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json", "package.json")
SKIP_JS = {"selftest.js", "audit.js"}          # development checks, opened only with ?selftest
SKIP_ASSETS = {"map", "central.ico"}           # the map is served by the Python side; .ico is for the .exe

PATCHES = {
    "js/store.js": [("const r = await fetch(path, opts);", "const r = await window.pcwDemo.fetch(path, opts);   // web demo: Python in the browser")],
    "js/csv.js": [("${live || location.origin}/#/", "${live || location.origin + location.pathname}#/")],
    "js/shell.js": [('"/assets/logo${size', '"assets/logo${size')],
    "js/views/reports.js": [('"/assets/logo_small.svg', '"assets/logo_small.svg')],
    "js/views/sites.js": [('"/assets/logo_small.svg', '"assets/logo_small.svg')],
}

CSP = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; connect-src 'self'; "
       "img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; font-src 'self'; object-src 'none'; "
       "base-uri 'self'; form-action 'none'")

HEAD_EXTRA = """<meta name="robots" content="noindex, nofollow">
<meta name="description" content="PC Workman Central demo running in your browser on simulated data.">
<meta http-equiv="Content-Security-Policy" content="{csp}">
<link rel="stylesheet" href="demo.css?v={v}">
<script src="demo-bridge.js?v={v}"></script>
"""

LOADER = """<div id="demoLoad" role="status" aria-live="polite" data-nosnippet>
  <img src="assets/logo.svg" alt="" width="96" height="96">
  <h1>PC Workman Central &middot; Demo</h1>
  <span data-line>Loading</span>
  <i class="bar" aria-hidden="true"></i>
  <div data-actions hidden><button type="button" data-retry>Try again</button> <a data-back href="/central/demo/">Back</a></div>
  <small>Demo: simulated data. Everything runs in this tab, nothing is sent anywhere.</small>
</div>
"""


def sub_once(text: str, old: str, new: str, where: str) -> str:
    n = text.count(old)
    if n != 1:
        sys.exit(f"build_central_demo: patch for {where} matched {n} times: {old[:60]!r}")
    return text.replace(old, new)


def short_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:10]


def build_zip(src: Path) -> bytes:
    pkg = src / "pcw_central"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(pkg.rglob("*")):
            if "__pycache__" in p.parts or not p.is_file():
                continue
            rel = p.relative_to(pkg).as_posix()
            if p.suffix == ".py" or rel in ("web/routes.json", "web/assets/map/world-110m.json"):
                info = zipfile.ZipInfo("pcw_central/" + rel, date_time=(2026, 12, 24, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, p.read_bytes())
        info = zipfile.ZipInfo("pcw_webdemo.py", date_time=(2026, 12, 24, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, (BRIDGE / "pcw_webdemo.py").read_bytes())
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=DEFAULT_SRC, help="the demo repository (folder with pcw_central)")
    ap.add_argument("--pyodide", type=Path, help="folder with pyodide.mjs etc. (kept from the last build when left out)")
    a = ap.parse_args()
    web = a.src / "pcw_central" / "web"
    if not web.is_dir():
        sys.exit(f"build_central_demo: no pcw_central/web in {a.src}")

    # Pyodide: keep the copy already in app/py unless a new one is given
    keep_py = OUT / "py"
    tmp_py = None
    if a.pyodide is None and keep_py.is_dir():
        tmp_py = OUT.parent / "_py_keep"
        shutil.rmtree(tmp_py, ignore_errors=True)
        shutil.move(str(keep_py), str(tmp_py))
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    (OUT / "py").mkdir()
    if a.pyodide:
        for name in PYODIDE_FILES:
            shutil.copy2(a.pyodide / name, OUT / "py" / name)
    elif tmp_py:
        for p in tmp_py.iterdir():
            shutil.move(str(p), str(OUT / "py" / p.name))
        tmp_py.rmdir()
    missing = [n for n in PYODIDE_FILES if not (OUT / "py" / n).is_file()]
    if missing:
        sys.exit(f"build_central_demo: Pyodide files missing in app/py: {missing} (pass --pyodide)")
    py_version = json.loads((OUT / "py" / "package.json").read_text(encoding="utf-8")).get("version", "?")
    cpython = json.loads((OUT / "py" / "pyodide-lock.json").read_text(encoding="utf-8")).get("info", {}).get("python", "?")

    # interface: copy, then patch
    for p in sorted(web.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        rel = p.relative_to(web)
        if rel.parts[0] == "js" and p.name in SKIP_JS:
            continue
        if rel.parts[0] == "assets" and (rel.parts[1] in SKIP_ASSETS):
            continue
        if rel.as_posix() in ("index.html", "routes.json"):
            continue
        dst = OUT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dst)
    for rel, subs in PATCHES.items():
        f = OUT / rel
        text = f.read_text(encoding="utf-8")
        for old, new in subs:
            text = sub_once(text, old, new, rel)
        f.write_text(text, encoding="utf-8", newline="\n")
    # a root path in the interface would load from pcworkman.dev/assets/ instead of the demo: stop, add a patch above
    for f in sorted(OUT.rglob("*.js")):
        if '"/assets/' in f.read_text(encoding="utf-8"):
            sys.exit(f"build_central_demo: a root path \"/assets/ is left in {f.relative_to(OUT).as_posix()}")

    # Python side
    pyzip = build_zip(a.src)
    (OUT / "central_py.zip").write_bytes(pyzip)
    worker = (BRIDGE / "demo-worker.mjs").read_text(encoding="utf-8").replace("__PYZIP_VERSION__", short_hash(pyzip))
    (OUT / "demo-worker.mjs").write_text(worker, encoding="utf-8", newline="\n")
    bridge_v = short_hash(worker.encode("utf-8") + (BRIDGE / "demo-bridge.js").read_bytes() + (BRIDGE / "demo.css").read_bytes())
    bridge = (BRIDGE / "demo-bridge.js").read_text(encoding="utf-8").replace("__BRIDGE_VERSION__", bridge_v)
    (OUT / "demo-bridge.js").write_text(bridge, encoding="utf-8", newline="\n")
    shutil.copy2(BRIDGE / "demo.css", OUT / "demo.css")

    # index.html: relative paths, noindex, CSP, bridge, loading screen
    html = (web / "index.html").read_text(encoding="utf-8")
    for old in ('"/assets/', '"/js/'):
        html = html.replace(old, '"' + old[2:])
    if '"/' in html.replace('"/>', ""):
        sys.exit("build_central_demo: a root path is left in index.html")
    html = sub_once(html, "<title>PC Workman Central</title>", "<title>PC Workman Central Demo (simulated data)</title>", "index.html")
    html = sub_once(html, "</head>", HEAD_EXTRA.format(csp=CSP, v=bridge_v) + "</head>", "index.html")
    html = sub_once(html, '<div id="app"></div>', LOADER + '<div id="app"></div>', "index.html")
    (OUT / "index.html").write_text(html, encoding="utf-8", newline="\n")

    # licences of what is served here
    notice = (a.src / "NOTICE").read_text(encoding="utf-8") if (a.src / "NOTICE").is_file() else ""
    (OUT / "NOTICE.txt").write_text(
        "PC Workman Central demo on pcworkman.dev\n\n"
        "PC Workman Central (pcw_central, interface and Python code): Copyright Marcin Firmuga, HCK_Labs.\n"
        "PolyForm Strict License 1.0.0, see the demo repository. Source-available, not open source.\n\n"
        f"Pyodide {py_version} (files in py/): Mozilla Public License 2.0, https://github.com/pyodide/pyodide\n"
        f"It contains CPython {cpython}, under the Python Software Foundation License, https://docs.python.org/3/license.html\n"
        "Source of Pyodide: https://github.com/pyodide/pyodide/tree/" + py_version + "\n\n"
        "Inter font (assets/InterVariable.ttf): SIL Open Font License 1.1, see assets/InterVariable-OFL.txt\n\n"
        + notice, encoding="utf-8", newline="\n")

    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    py_total = sum(p.stat().st_size for p in (OUT / "py").iterdir())
    print(f"central demo: {sum(1 for p in OUT.rglob('*') if p.is_file())} files, {total / 1e6:.1f} MB "
          f"(Pyodide {py_version}, Python {cpython}: {py_total / 1e6:.1f} MB, Central code zip {len(pyzip) / 1e3:.0f} kB) -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
