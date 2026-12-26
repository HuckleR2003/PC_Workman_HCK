"""PC Workman Central demo in the browser (pcworkman.dev/central/demo/app/).

Runs the SAME code as the public demo repository (pcw_central) inside Pyodide.
Nothing is changed in pcw_central: instead of an HTTP server on 127.0.0.1 the page
calls Handler.do_GET / do_POST directly, with the request held in memory.
No socket is opened, nothing is saved to disk, nothing is sent anywhere.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
from email.message import Message


def _pbkdf2_hmac(name: str, password: bytes, salt: bytes, iterations: int, dklen: int | None = None) -> bytes:
    """RFC 8018 PBKDF2 in plain Python: Pyodide's hashlib has no OpenSSL, so pbkdf2_hmac is missing.
    Same result as hashlib.pbkdf2_hmac (the password page of the demo keeps working, just slower)."""
    inner, outer = hashlib.new(name), hashlib.new(name)
    block = inner.block_size
    key = hashlib.new(name, password).digest() if len(password) > block else password
    key = key.ljust(block, b"\0")
    inner.update(bytes(x ^ 0x36 for x in key))
    outer.update(bytes(x ^ 0x5C for x in key))

    def prf(msg: bytes) -> bytes:
        i, o = inner.copy(), outer.copy()
        i.update(msg)
        o.update(i.digest())
        return o.digest()

    size = dklen or inner.digest_size
    out, n = b"", 1
    while len(out) < size:
        u = prf(salt + n.to_bytes(4, "big"))
        acc = int.from_bytes(u, "big")
        for _ in range(iterations - 1):
            u = prf(u)
            acc ^= int.from_bytes(u, "big")
        out += acc.to_bytes(len(u), "big")
        n += 1
    return out[:size]


if not hasattr(hashlib, "pbkdf2_hmac"):
    hashlib.pbkdf2_hmac = _pbkdf2_hmac   # type: ignore[attr-defined]
assert hmac  # hmac.compare_digest is used by pcw_central.accounts and exists in Pyodide

from pcw_central.fleet import SimulatedFleetSource
from pcw_central.licence import DEMO_KEY, SimulatedLicenceService
from pcw_central.server import CentralState, Handler
from pcw_central.storage import JsonStore

SEED = 2312
_state: CentralState | None = None
_opened: list[str] = []          # addresses Central asked to open (docs, plan, mailto): the page decides
_cookie = ""                     # the one browser tab's session cookie, as a browser would keep it


class _MemoryRequest(Handler):
    """One request, without a socket: the same checks and answers as the local server."""

    def __init__(self, state: CentralState, method: str, path: str, body: str):  # noqa: D401
        # BaseHTTPRequestHandler.__init__ would read a socket: set only what the handlers use.
        self.state = state
        self.command = method
        self.client_address = ("127.0.0.1", 0)   # the tab is the Central PC itself
        self.path = path
        data = (body or "").encode("utf-8")
        headers = Message()
        headers["Host"] = "127.0.0.1"
        headers["Content-Length"] = str(len(data))
        if _cookie:
            headers["Cookie"] = _cookie
        if method == "POST":
            headers["X-Central"] = "1"
            headers["Content-Type"] = "application/json"
        self.headers = headers
        self.rfile = io.BytesIO(data)
        self.answer = (500, {"error": "no_answer"})

    def _json(self, code: int, payload: dict) -> None:   # the server writes to a socket; here we keep it
        global _cookie
        set_cookie = getattr(self, "_set_cookie", None)
        if set_cookie:                                   # keep it like a browser: name=value, or forget it at Max-Age=0
            first = set_cookie.split(";", 1)[0]
            _cookie = "" if "Max-Age=0" in set_cookie or first.endswith("=") else first
        self.answer = (code, payload)


def start(lang: str = "", fleet: int = 42) -> str:
    """Build the simulated school, start the test licence and sign the admin in."""
    global _state, _cookie
    _cookie = ""
    lic = SimulatedLicenceService()
    lic.simulate("none")
    _state = CentralState(SimulatedFleetSource(fleet, SEED), lic, SEED, demo=True, store=JsonStore(None))
    _state.live_url = ""
    _state.windows = "browser"
    _state.open_external = _opened.append
    _state.licence.demo_start(DEMO_KEY)
    if lang in ("en", "pl"):
        _state.set_lang(lang)
    return json.dumps({"ok": True, "signed_in": _state.signed_in})


def request(method: str, path: str, body: str = "") -> str:
    if _state is None:
        start()
    req = _MemoryRequest(_state, method, path, body)
    try:
        if method == "POST":
            req.do_POST()
        else:
            req.do_GET()
    except Exception as exc:  # an error in one call must not stop the demo
        req.answer = (500, {"error": "demo_error", "detail": type(exc).__name__})
    code, payload = req.answer
    out = {"status": code, "data": payload}
    if _opened:
        out["open"] = _opened[:]
        _opened.clear()
    return json.dumps(out, ensure_ascii=False)
