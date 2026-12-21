"""The hck_GPT model is data, never code (2026-12-12)."""
import glob
import json
import os
import pickle
import re
import tempfile
import unittest

from hck_gpt.intents.ml_classifier import MLIntentClassifier

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASK = ("jaki mam procesor", "why is my pc slow", "temperatura gpu", "ile mam ramu", "banan teleskop")


class TestModelFile(unittest.TestCase):

    def _new(self, folder):
        m = MLIntentClassifier()
        m._cache_dir = folder
        return m

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.path = os.path.join(self.d, "intent_nb_classifier.json")

    def test_loaded_model_answers_exactly_like_the_trained_one(self):
        a, b = self._new(self.d), self._new(self.d)
        self.assertTrue(a._train_and_save())
        self.assertTrue(b._load_if_fresh())
        for q in _ASK:
            self.assertEqual(a.predict_proba(q), b.predict_proba(q))

    def test_a_pickle_is_never_opened_and_goes_away(self):
        mark = os.path.join(self.d, "ran")

        class Evil:
            def __reduce__(self):
                return (os.mkdir, (mark,))
        for name in ("intent_nb_classifier.pkl", "intent_nb_classifier.json"):
            with open(os.path.join(self.d, name), "wb") as f:
                pickle.dump(Evil(), f)
        m = self._new(self.d)
        self.assertTrue(m.load_or_train())
        self.assertTrue(m.is_ready)
        self.assertFalse(os.path.exists(mark))
        self.assertFalse(os.path.exists(os.path.join(self.d, "intent_nb_classifier.pkl")))

    def test_damaged_file_means_a_new_training(self):
        m = self._new(self.d)
        m._train_and_save()
        with open(self.path, encoding="utf-8") as f:
            good = json.load(f)
        for change in (lambda d: d["model"].pop("totals"), lambda d: d["model"].update(classes=[]),
                       lambda d: d.update(vocabulary="other"), lambda d: d["model"].update(smoothing=0)):
            bad = json.loads(json.dumps(good))
            change(bad)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(bad, f)
            self.assertFalse(self._new(self.d)._load_if_fresh())

    def test_no_pickle_in_the_program(self):
        for folder in ("core", "hck_gpt", "ui", "utils", "hck_stats_engine"):
            for p in glob.glob(os.path.join(_ROOT, folder, "**", "*.py"), recursive=True):
                with open(p, encoding="utf-8") as f:
                    self.assertIsNone(re.search(r"^\s*(import|from) (pickle|marshal|joblib|dill)\b", f.read(), re.M), p)


if __name__ == "__main__":
    unittest.main()
