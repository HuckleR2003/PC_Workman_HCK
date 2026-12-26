"""hckgpt_webdemo.py - the bridge between the demo page and hck_GPT, inside Pyodide.

The page sends a question, this module hands it to hck_GPT's own ChatHandler (the same
code as in the app, from the public repository) and returns the answer as plain parts the
page can draw: text, a band (warning, OK, note), a link to a guide on pcworkman.dev, or a
button that only exists in the app.

Nothing here opens a connection. The PC it talks about is demo_pc.py.
"""
from __future__ import annotations

import json
import os
import re

os.environ.setdefault("PCW_APP_DIR", "/home/pyodide/pcw")

import demo_pc

demo_pc.install()

H = None
LANG = "en"

# The app's sentences about where data goes are true in the app, but the app also has
# anonymous telemetry, ON by default. On this page they could read as "nothing ever leaves
# your PC", so these few are cut from the answers here.
CUT = (" Nothing goes to the internet.", " Nic nie wychodzi do internetu.",
       ", and with the switch off nothing leaves this PC", ", a po wyłączeniu nic nie wychodzi z tego komputera")

_TOKEN = re.compile(r"\[-> ([^\]]+)\]|\{\{act:([^|}]*)\|([^|}]*)\|([^}]*)\}\}")
_BANDS = {"§WARN ": "warn", "§OK ": "ok", "§NOTE ": "note", "§STEP ": "step", "§SRC ": "src", "§FACT ": "fact"}
SITE_LINKS = {"pcworkman.dev": "https://pcworkman.dev/"}


def start(lang: str = "") -> None:
    global H, LANG
    LANG = "pl" if lang == "pl" else "en"
    from hck_gpt.chat_handler import ChatHandler
    H = ChatHandler()
    demo_pc.patch_core()
    demo_pc.refresh()


def _parts(text: str, lang: str) -> list:
    from hck_gpt import guide_links
    out, pos = [], 0
    for m in _TOKEN.finditer(text):
        if m.start() > pos:
            out.append(["t", text[pos:m.start()]])
        if m.group(1) is not None:
            name = m.group(1).strip()
            hit = guide_links.slug_for_marker(name)      # ("slug", "en") for "Guide: ..."
            if hit:
                out.append(["a", guide_links.url_for(hit[0], lang), name])
            elif name in SITE_LINKS:
                out.append(["a", SITE_LINKS[name], name])
            else:
                out.append(["app", name])
        else:
            out.append(["act", m.group(4).strip()])
        pos = m.end()
    if pos < len(text):
        out.append(["t", text[pos:]])
    return out


def render(lines: list, lang: str) -> list:
    out = []
    for i, line in enumerate(lines):
        line = str(line)
        for c in CUT:
            line = line.replace(c, "")
        if line.strip() in ("§METHODS", "§PAUSE") or line.startswith("§CARD "):
            continue
        if line.startswith("hck_GPT:"):
            line = line[len("hck_GPT:"):].lstrip()
        kind = "text"
        for mark, k in _BANDS.items():
            if line.lstrip().startswith(mark):
                kind, line = k, line.lstrip()[len(mark):]
                break
        out.append({"k": kind, "p": _parts(line, lang)})
    return out


def _chips() -> list:
    try:
        return [[label, payload] for label, kind, payload in H.suggestions() if kind == "send"][:4]
    except Exception:
        return []


def ask(question: str, lang: str = "") -> str:
    lang = "pl" if lang == "pl" else "en" if lang == "en" else LANG
    demo_pc.refresh()
    try:
        lines = H.process_message(question, lang)
    except Exception as ex:          # never a stack trace on the page
        lines = [f"hck_GPT: ({type(ex).__name__})"]
    return json.dumps({"lines": render(lines, lang), "chips": _chips()}, ensure_ascii=False)


def pc(lang: str = "en") -> str:
    """The simulated PC, for the card next to the chat."""
    return json.dumps(demo_pc.card(lang), ensure_ascii=False)
