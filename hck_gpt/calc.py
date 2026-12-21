"""hck_gpt/calc.py - small sums and units asked in a sentence (2026-12-19).

"ile to 15% z 240", "2 to the power of 10", "60 C in F", "100 Mb/s w MB/s".
solve(text) -> (what was counted, the result) or None. The whole sentence has
to be a sum: "ile to 8 gb ramu" is not one. No eval: only + - * / of numbers.
"""
from __future__ import annotations

import re

_N = r"(-?\d+(?:[.,]\d+)?)"
_ASK = r"^(?:a )?(?:ile (?:to jest|to|jest|wynosi|bedzie)?|policz|oblicz|przelicz|zamien|what is|what s|whats|how much is|how many (?:is )?|calculate|convert)?\s*"
_UNIT = {"b": 1, "kb": 1e3, "mb": 1e6, "gb": 1e9, "tb": 1e12}
_WORDS = (("stopni celsjusza", "c"), ("stopni fahrenheita", "f"), ("stopni", ""), ("degrees", ""), ("celsjusza", "c"), ("celsjuszach", "c"),
          ("celsius", "c"), ("fahrenheitach", "f"), ("fahrenheita", "f"), ("fahrenheit", "f"), ("terabajtow", "tb"), ("terabajty", "tb"), ("terabajt", "1 tb"),
          ("terabyte", "tb"), ("gigabajtow", "gb"), ("gigabajty", "gb"), ("gigabytes", "gb"), ("megabajtow", "mb"), ("megabytes", "mb"),
          ("razy", "*"), ("times", "*"), ("plus", "+"), ("minus", "-"), ("podzielic przez", "/"), ("podzielone przez", "/"), ("divided by", "/"))


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def show(v: float) -> str:
    """Up to three decimals, thousands apart."""
    r = round(v, 3)
    if r == int(r):
        return f"{int(r):,}".replace(",", " ")
    return f"{r:,.3f}".rstrip("0").replace(",", " ")


def solve(text: str):
    low = (text or "").strip()
    speed = re.match(r"(?i)" + _ASK + _N + r"\s*(mb/s|mbps|mbit/s|gb/s|gbps)\s*(?:w|na|in|to)\s*(mb/s|mbps|mbit/s)\s*\??$", low)
    if speed:
        # capital B is bytes; "mbps" and "mbit" are always bits
        v, src, dst = _num(speed[1]), speed[2], speed[3]

        def bits(u):
            return u.lower() in ("mbps", "mbit/s", "gbps") or (u[1] == "b")
        mult = (1000 if src.lower().startswith("g") else 1) * (1 if bits(src) == bits(dst) else 0.125 if bits(src) else 8)
        return f"{show(v)} {src}", f"{show(v * mult)} {dst}"
    low = low.lower().translate(str.maketrans("ąćęłńóśźż×·÷–", "acelnoszz**/-"))
    for a, b in _WORDS:
        low = re.sub(rf"(?<![a-z]){a}(?![a-z])", b, low)
    low = re.sub(r"\s+", " ", low.strip(" ?!.="))
    m = re.match(_ASK + _N + r" ?% (?:z|ze|of) " + _N + "$", low)
    if m:
        return f"{m[1]}% × {m[2]}", show(_num(m[1]) * _num(m[2]) / 100)
    m = re.match(_ASK + _N + r" ?(?:do potegi|to the power of|\^|\*\*) ?" + _N + "$", low)
    if m and abs(_num(m[2])) <= 64 and abs(_num(m[1])) <= 1000:
        try:
            return f"{m[1]}^{m[2]}", show(_num(m[1]) ** _num(m[2]))
        except (OverflowError, ZeroDivisionError, TypeError, ValueError):
            return None
    m = re.match(_ASK + _N + r" ?°? ?([cf]) (?:w|na|in|to) (?:°)?([cf])$", low)
    if m and m[2] != m[3]:
        v = _num(m[1])
        return f"{m[1]}°{m[2].upper()}", f"{show(round(v * 9 / 5 + 32 if m[2] == 'c' else (v - 32) * 5 / 9, 1))}°{m[3].upper()}"
    m = (re.match(r"^(?:a )?(?:ile|how many) ([kmgt]?b) (?:ma|jest w|to|w|is|are in|in|does) (?:a |an )?(\d+ )?([kmgt]?b)(?: have)?$", low))
    if m and m[1] in _UNIT and m[3] in _UNIT:
        n = int((m[2] or "1").strip())
        return f"{n} {m[3].upper()}", f"{show(n * _UNIT[m[3]] / _UNIT[m[1]])} {m[1].upper()}"
    m = re.match(_ASK + _N + r" ?([kmgt]b) (?:w|na|in|to) ([kmgt]b)$", low)
    if m:
        return f"{m[1]} {m[2].upper()}", f"{show(_num(m[1]) * _UNIT[m[2]] / _UNIT[m[3]])} {m[3].upper()}"
    m = re.match(_ASK + r"(" + _N[1:-1] + r"(?: ?[-+*/x] ?" + _N[1:-1] + r"){1,6})$", low)
    if m and re.search(r"[-+*/x]", m[1].lstrip("-")) and not re.fullmatch(r"\d{2,4} ?[-/] ?\d{1,2}(?: ?[-/] ?\d{1,4})?", m[1]):
        parts = re.findall(r"\d+(?:[.,]\d+)?|[-+*/x]", m[1].replace(" ", ""))
        return _sum(parts)
    return None


def _sum(parts: list):
    nums, ops, sign = [], [], 1
    for p in parts:
        if p[0].isdigit():
            nums.append(sign * _num(p))
            sign = 1
        elif len(ops) < len(nums):
            ops.append("*" if p == "x" else p)
        elif p == "-":
            sign = -1
        else:
            return None
    if len(nums) != len(ops) + 1:
        return None
    text = " ".join(parts).replace("*", "×").replace("x", "×")
    i = 0
    while i < len(ops):                                  # × and / before + and -
        if ops[i] in "*/":
            if ops[i] == "/" and nums[i + 1] == 0:
                return None
            nums[i:i + 2] = [nums[i] * nums[i + 1] if ops[i] == "*" else nums[i] / nums[i + 1]]
            ops.pop(i)
        else:
            i += 1
    total = nums[0]
    for op, n in zip(ops, nums[1:]):
        total += n if op == "+" else -n
    return text, show(total)
