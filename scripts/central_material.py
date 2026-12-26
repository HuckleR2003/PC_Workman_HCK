"""scripts/central_material.py - bring the builder's material for the Central feature pages into the site.

    py scripts/central_material.py --from <HCK_Labs/CENTRAL_STRONY_MATERIAL>          import everything
    py scripts/central_material.py --from <dir> --only lessons,backup                 import some features
    py scripts/central_material.py --from <dir> --check                               change nothing, exit 1 if out of date

What it does:
  * copies features.json to scripts/central_content/registry/features.json (the one source of every status);
  * converts each feature's shots/ to WebP in docs/assets/images/central/features/<slug>/ (max 1600 px wide);
  * writes scripts/central_content/registry/shots/<slug>.json: the callouts, with the WebP names and sizes.
Pages are then written by scripts/central_pages.py. Words stay in scripts/central_content/pearl_texts.py.

Refuses: a status key the registry does not define, a callout outside the picture,
a missing EN or PL file, and any text with an em or en dash."""

from __future__ import annotations

import argparse
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REG = os.path.join(ROOT, "scripts", "central_content", "registry")
IMG = os.path.join(ROOT, "docs", "assets", "images", "central", "features")
MAX_W = 1600


def fail(msg: str) -> None:
    print("REFUSED:", msg)
    sys.exit(2)


def check_text(where: str, obj) -> None:
    s = json.dumps(obj, ensure_ascii=False)
    for bad in ("\u2014", "\u2013"):
        if bad in s:
            fail(f"{where}: em or en dash in the text")


def webp_bytes(path: str) -> tuple[bytes, list[int]]:
    from PIL import Image
    im = Image.open(path)
    im = im.convert("RGB")
    if im.width > MAX_W:
        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=86, method=6)
    return buf.getvalue(), [im.width, im.height]


def og_bytes(path: str, callouts: list, baked: bool, lang: str = "en") -> bytes:
    """Share picture for Open Graph and X: 1200x630, the screenshot with its numbers drawn in."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(path).convert("RGB")
    W, H = 1200, 630
    sw, sh = im.size
    scale = max(W / sw, H / sh)
    im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    ox, oy = (im.width - W) // 2, 0                     # keep the top: titles and tabs live there
    im = im.crop((ox, oy, ox + W, oy + H))
    if not baked:
        d = ImageDraw.Draw(im)
        try:
            font = ImageFont.truetype("arialbd.ttf", 22)
        except OSError:
            font = ImageFont.load_default()
        r = 19
        for c in callouts:
            cx, cy = c["xy_pl"] if lang == "pl" and c.get("xy_pl") else (c["x"], c["y"])
            x, y = cx * sw * scale - ox, cy * sh * scale - oy
            if not (r <= x <= W - r and r <= y <= H - r):
                continue
            d.ellipse((x - r - 3, y - r - 3, x + r + 3, y + r + 3), fill=(10, 10, 10))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(229, 72, 77))
            d.text((x, y), str(c["n"]), font=font, fill="white", anchor="mm")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
    return buf.getvalue()


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)

    reg = json.load(open(os.path.join(a.src, "features.json"), encoding="utf-8"))
    check_text("features.json", reg)
    keys = set(reg.get("statuses", {}))
    for f in reg["features"]:
        if f["status"] not in keys:
            fail(f'{f["slug"]}: status "{f["status"]}" is not in "statuses"')
        for k in ("slug", "name", "line"):
            if k not in f:
                fail(f'{f.get("slug")}: missing "{k}"')
    only = {s for s in a.only.split(",") if s}
    writes: dict[str, bytes] = {}
    writes[os.path.join(REG, "features.json")] = (json.dumps(reg, ensure_ascii=False, indent=1) + "\n").encode("utf-8")

    for f in reg["features"]:
        slug = f["slug"]
        if only and slug not in only:
            continue
        sj = os.path.join(a.src, slug, "shots.json")
        if not os.path.exists(sj):
            continue
        shots = json.load(open(sj, encoding="utf-8"))
        check_text(sj, shots)
        out = []
        for s in shots:
            files, size = {}, None
            for lang in ("en", "pl"):
                name = (s.get("files") or {}).get(lang)
                p = os.path.join(a.src, slug, "shots", name or "")
                if not name or not os.path.isfile(p):
                    fail(f"{slug}/{s.get('id')}: no {lang.upper()} file")
                data, size = webp_bytes(p)
                webp = os.path.splitext(name)[0] + ".webp"
                writes[os.path.join(IMG, slug, webp)] = data
                files[lang] = webp
            for c in s.get("callouts", []):
                if not all(0 <= v <= 1 for v in (c["x"], c["y"], *(c.get("xy_pl") or ()))):
                    fail(f"{slug}/{s['id']}: callout {c['n']} is outside the picture")
                if not c.get("en") or not c.get("pl"):
                    fail(f"{slug}/{s['id']}: callout {c['n']} needs EN and PL text")
            og = {}
            for lang in (("en", "pl") if not out else ()):   # only the first shot of a page is shared
                p = os.path.join(a.src, slug, "shots", s["files"][lang])
                name = s["id"] + "_og_" + lang + ".jpg"
                writes[os.path.join(IMG, slug, name)] = og_bytes(p, s.get("callouts", []), bool(s.get("baked")), lang)
                og[lang] = name
            out.append({**s, "files": files, "size": size, **({"og": og} if og else {})})
        writes[os.path.join(REG, "shots", slug + ".json")] = (json.dumps(out, ensure_ascii=False, indent=1) + "\n").encode("utf-8")

    stale = []
    for path, data in writes.items():
        old = open(path, "rb").read() if os.path.exists(path) else None
        if old != data:
            stale.append(os.path.relpath(path, ROOT))
            if not a.check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, "wb").write(data)
    print(f"{len(writes)} files, {len(stale)} {'out of date' if a.check else 'written'}")
    for s in stale:
        print("  ", s)
    return 1 if a.check and stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
