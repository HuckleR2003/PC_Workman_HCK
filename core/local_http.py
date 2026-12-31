"""core/local_http.py - HTTP to a program on this PC only (2026-12-22).

LibreHardwareMonitor / OpenHardwareMonitor serve their sensor tree on
127.0.0.1. Plain urllib would follow a system proxy if one is set and read
any amount the answer claims; this opener never uses a proxy, refuses any
host other than 127.0.0.1 and stops reading at a fixed size, so a wrong
program on the port cannot make PC Workman swallow gigabytes.
"""
from __future__ import annotations

import urllib.parse
import urllib.request

MAX_BYTES = 8 * 1024 * 1024          # a big LHM tree is ~300 KB

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class TooBig(ValueError):
    pass


def _check(url: str) -> None:
    u = urllib.parse.urlsplit(url)
    if u.scheme != "http" or u.hostname != "127.0.0.1":
        raise ValueError("local_http only talks to http://127.0.0.1")


def fetch(url: str, timeout: float, data: bytes | None = None,
          limit: int = MAX_BYTES) -> bytes:
    """GET (or POST when data is given) a URL on 127.0.0.1. Raises on error."""
    _check(url)
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    with _opener.open(req, timeout=timeout) as r:
        raw = r.read(limit + 1)
    if len(raw) > limit:
        raise TooBig(f"answer larger than {limit} bytes")
    return raw
