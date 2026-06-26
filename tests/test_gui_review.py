import json
import os
import tempfile
import shutil
import unittest

from ccrule_check.gui import _load_review


class TestLoadReview(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, ".claude"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_missing_review_is_skip_placeholder(self):
        r = _load_review(self.tmp)
        self.assertEqual(r["command"], "check-adr")
        self.assertEqual(len(r["findings"]), 1)
        self.assertEqual(r["findings"][0]["status"], "skip")
        self.assertEqual(r["counts"], {"pass": 0, "fail": 0, "warn": 0, "skip": 1})

    def test_loads_and_normalizes_findings(self):
        review = {
            "generated_at": "2026-06-26",
            "command": "/check-adr core/src",
            "findings": [
                {"file": "a.ts", "status": "pass", "message": "準拠", "detail": "d1"},
                {"file": "b.ts", "status": "warn", "message": "要確認", "detail": "d2"},
            ],
        }
        with open(os.path.join(self.tmp, ".claude", "ccrule-review.json"), "w") as f:
            json.dump(review, f)

        r = _load_review(self.tmp)
        self.assertEqual(r["counts"], {"pass": 1, "fail": 0, "warn": 1, "skip": 0})
        # file → rule_id に正規化され、check ラベルは check-adr
        self.assertEqual(r["findings"][0]["rule_id"], "a.ts")
        self.assertEqual(r["findings"][0]["check"], "check-adr")
        self.assertEqual(r["target"], "/check-adr core/src")


if __name__ == "__main__":
    unittest.main()
