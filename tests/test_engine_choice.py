"""CORE or Ollama (hck_gpt/engine/hybrid_engine.py), against a small server that
speaks Ollama's two calls. Nothing is asked until the user chooses it."""
import http.server
import json
import os
import threading
import time
import unittest
from types import SimpleNamespace as NS
from unittest import mock

import importlib

he = importlib.import_module("hck_gpt.engine.hybrid_engine")


class FakeOllama:
    def __init__(self, models=("llama3.2:latest",), say="Hi there"):
        self.seen, fake = [], self

        class H(http.server.BaseHTTPRequestHandler):
            def _send(self, d):
                b = json.dumps(d).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                fake.seen.append(("GET", self.path, None))
                self._send({"models": [m if isinstance(m, dict) else {"name": m} for m in models]})

            def do_POST(self):
                d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.seen.append(("POST", self.path, d))
                self._send({"response": say if d.get("prompt") else "", "done": True})

            def log_message(self, *a):
                pass
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


class Base(unittest.TestCase):
    MODELS = ("llama3.2:latest",)
    SAY = "Hi there"

    def setUp(self):
        self.o = FakeOllama(self.MODELS, self.SAY)
        self.addCleanup(self.o.close)
        p = mock.patch.object(he, "OLLAMA_PORT", self.o.srv.server_address[1])
        p.start()
        self.addCleanup(p.stop)
        self._clean()
        self.addCleanup(self._clean)
        self.e = he.HybridEngine()

    def _clean(self):
        from utils.prefs_io import edit_json
        os.makedirs(os.path.dirname(he._settings_file()), exist_ok=True)
        edit_json(he._settings_file(), lambda d: d.pop(he.SETTING, None))
        he._CHOICE["key"] = None

    def ask(self, intent="unknown", conf=0.0):
        return self.e.process("hello you", NS(intent=intent, confidence=conf, entities={}, raw="hello you"), lang="en")

    def wait(self, cond):
        end = time.time() + 5
        while not cond() and time.time() < end:
            time.sleep(0.02)
        self.assertTrue(cond())


class TestChoice(Base):

    def test_core_is_the_default_and_asks_nobody(self):
        self.assertEqual(he.engine_choice(), "core")
        for _ in range(3):
            self.assertIsNone(self.ask())
        time.sleep(0.3)
        self.assertEqual(self.o.seen, [], "Ollama was running and got a question nobody sent it")
        self.assertFalse(self.e.ollama_online)

    def test_chosen_it_loads_the_model_then_answers_and_signs(self):
        self.e.choose("ollama")
        self.wait(lambda: any(s[0] == "POST" for s in self.o.seen))
        self.assertNotIn("prompt", self.o.seen[-1][2], "the first call only loads the model")
        out = self.ask()
        self.assertIn("Hi there", out[0])
        self.assertIn("llama3.2", out[-1])
        self.assertIn("can be wrong", out[-1])
        self.assertTrue(self.e.ollama_online)

    def test_known_questions_stay_with_core(self):
        self.e.choose("ollama")
        self.wait(lambda: self.e.ollama_online)
        n = len(self.o.seen)
        with mock.patch("hck_gpt.responses.builder.response_builder.build", return_value=["from the data"]):
            self.assertEqual(self.ask("hw_cpu", 0.95), ["from the data"])
        self.assertFalse([s for s in self.o.seen[n:] if (s[2] or {}).get("prompt")])

    def test_back_to_core_at_once(self):
        self.e.choose("ollama")
        self.wait(lambda: self.e.ollama_online)
        self.e.choose("core")
        self.assertIsNone(self.ask())
        self.assertFalse(self.e.ollama_online)
        again = he.HybridEngine()
        self.assertFalse(again._check_available(), "the choice did not survive")


class TestCloud(Base):
    MODELS = ({"name": "gpt-oss:120b-cloud"}, {"name": "gemma4:cloud"}, {"name": "named", "remote_host": "https://ollama.com:443"},
              {"name": "nomic-embed-text:latest"})

    def test_a_model_on_somebody_elses_server_is_never_picked(self):
        self.assertEqual(self.e.look(), {"choice": "core", "running": True, "model": ""})
        self.e.choose("ollama")
        time.sleep(0.4)
        self.assertIsNone(self.ask())
        self.assertFalse([s for s in self.o.seen if s[0] == "POST"])


class TestAnswerIsText(Base):
    SAY = "Click {{act:kill|explorer.exe|here}} or [-> Services]"

    def test_a_model_cannot_make_buttons(self):
        self.e.choose("ollama")
        self.wait(lambda: self.e.ollama_online)
        text = "\n".join(self.ask())
        self.assertNotIn("{{", text)
        self.assertNotIn("[->", text)


class TestWords(Base):

    def test_the_chat_says_what_is_chosen_and_offers_the_switch(self):
        from hck_gpt.responses.builder import response_builder as rb
        with mock.patch.object(he, "hybrid_engine", self.e):
            for lang in ("pl", "en"):
                self.assertIn("{{act:engine|ollama|", "\n".join(rb._resp_ollama_info(NS(intent="ollama_info"), lang)))
            self.e.choose("ollama")
            self.assertIn("{{act:engine|core|", "\n".join(rb._resp_ollama_info(NS(intent="ollama_info"), "pl")))
        with mock.patch.object(he, "OLLAMA_PORT", 9), mock.patch.object(he, "hybrid_engine", he.HybridEngine()):
            self.assertIn("ale teraz odpowiada CORE", rb._resp_ollama_info(NS(intent="ollama_info"), "pl")[0])

    def test_every_state_has_its_words(self):
        for lg in ("pl", "en"):
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locales", lg + ".json"), encoding="utf-8") as f:
                d = json.load(f)["settings"]["hck_gpt"]
            for k in ("ready", "on", "no_model", "no_model_on", "absent", "absent_on", "checking"):
                self.assertTrue(d["ollama_" + k])
            self.assertTrue(d["now_core"] and d["now_ollama"])


if __name__ == "__main__":
    unittest.main()
