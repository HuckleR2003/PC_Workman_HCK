"""scripts/pack_test_build.py - ZIP of a fresh PyInstaller build, refused when the folder was ever started.

    py scripts/pack_test_build.py <folder with "PC Workman HCK.exe"> <output.zip>

A started copy holds the data of the PC it ran on (its programs, games, history). So: pack first, try the
program from another copy. The check below compares everything next to the program with what the repository
ships, and stops on anything else.
"""
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHIPPED = {"data/games.json", "data/game_requirements.json", "data/guides.json", "data/knowledge_cards.txt", "data/process_library.json",
           "data/services_config.json", "data/process_info/processes_today.json", "data/process_info/process_patterns.json",
           "data/process_info/suspicious_flags.json", "settings/config.json", "settings/paths.json"}


def problems(src):
    bad = [x for x in os.listdir(src) if x not in ("PC Workman HCK.exe", "_internal", "LICENSE", "TRADEMARKS.md")]
    inner = os.path.join(src, "_internal")
    for top in ("data", "settings"):
        for d, _, fs in os.walk(os.path.join(inner, top)):
            for f in fs:
                rel = os.path.relpath(os.path.join(d, f), inner).replace("\\", "/")
                if rel.startswith(("data/icons/", "data/fonts/")):
                    continue
                with open(os.path.join(d, f), "rb") as a:
                    mine = a.read()
                try:
                    with open(os.path.join(ROOT, rel), "rb") as b:
                        same = b.read() == mine
                except OSError:
                    same = False
                if rel not in SHIPPED or not same:
                    bad.append("_internal/" + rel)
    return bad


def main(src, out):
    bad = problems(src)
    if bad:
        sys.exit("NOT PACKED, not part of the program: " + ", ".join(bad))
    for f in ("LICENSE", "TRADEMARKS.md"):
        shutil.copy2(os.path.join(ROOT, f), os.path.join(src, f))
    name, n = os.path.basename(os.path.normpath(src)), 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, _, fs in os.walk(src):
            for f in fs:
                p = os.path.join(d, f)
                z.write(p, f"{name}/" + os.path.relpath(p, src).replace("\\", "/"))
                n += 1
    print("packed", n, "files,", round(os.path.getsize(out) / 1e6, 1), "MB")


if __name__ == "__main__":
    main(*sys.argv[1:3])
