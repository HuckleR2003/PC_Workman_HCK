"""The checker on pcworkman.dev/features/can-i-run-it/ must say what the
program says: docs/assets/js/can-i-run.js against hck_gpt/game_check.py."""
import json
import os
import re
import shutil
import subprocess
import unittest

from hck_gpt import game_check as gc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = os.path.join(ROOT, "docs", "assets", "js", "can-i-run.js")
DATA = os.path.join(ROOT, "docs", "assets", "data", "games.json")
CARDS = ("Intel HD 4000", "GeForce GTX 1060", "GeForce RTX 4060")


@unittest.skipUnless(os.path.exists(JS) and os.path.exists(DATA), "the site is not in this copy")
class TestSiteChecker(unittest.TestCase):
    def setUp(self):
        with open(DATA, encoding="utf-8") as fh:
            self.data = json.load(fh)

    def test_every_game_of_the_page_is_known_to_the_program(self):
        names = {g["name"].replace("\u2014", "-") for g in gc.all_games()}
        self.assertEqual([g[0] for g in self.data["games"] if g[0] not in names], [])
        self.assertGreater(len(self.data["games"]), 700)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_same_verdict_as_the_program(self):
        with open(JS, encoding="utf-8") as fh:
            src = fh.read()
        body = re.search(r"function judge\(.*?\n    }\n", src, re.S).group(0)
        powers = {c: gc.gpu_power(c) for c in CARDS}
        rams = (4, 16)
        games = self.data["games"][::4]         # all 775 take two minutes
        job = {"games": games, "powers": list(powers.values()), "rams": rams}
        code = body + """
const j = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = [];
for (const g of j.games) { const o = {rmin: g[1], rrec: g[2], need: g[3], good: g[4], tmin: g[5], trec: g[6], has: g[9] & 2};
  for (const p of j.powers) for (const r of j.rams) out.push(judge(o, r, p).v); }
console.log(JSON.stringify(out));"""
        got = json.loads(subprocess.run(["node", "-e", code], input=json.dumps(job), capture_output=True, text=True,
                                        encoding="utf-8", check=True).stdout)
        by, i, wrong = {g["name"].replace("\u2014", "-"): g for g in gc.all_games()}, 0, []
        for g in games:
            for card in CARDS:
                for ram in rams:
                    want = gc.judge(by[g[0]], ram, card, None)["verdict"]
                    if want != got[i]:
                        wrong.append((g[0], card, ram, want, got[i]))
                    i += 1
        self.assertEqual(wrong[:10], [], f"{len(wrong)} of {i}")


if __name__ == "__main__":
    unittest.main()
