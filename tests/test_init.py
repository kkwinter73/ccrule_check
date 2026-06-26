import os
import tempfile
import shutil
import unittest

from ccrule_check.init import init_repo
from ccrule_check.engine import run_checks


class TestInit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_init_creates_expected_files(self):
        init_repo(self.tmp)
        for rel in [".claude/ccrule_check.json",
                    ".claude/hooks/scope_guard.py",
                    ".claude/rules/core.md",
                    ".claude/_origin/hooks/scope_guard.py"]:
            self.assertTrue(os.path.isfile(os.path.join(self.tmp, rel)), rel)

    def test_init_is_idempotent_skip(self):
        init_repo(self.tmp)
        log = init_repo(self.tmp)  # 2回目は既存をスキップ
        self.assertTrue(any("skip (既存)" in l for l in log))

    def test_initialized_repo_passes_drift_and_hooks(self):
        # init 直後の repo は drift 検査(原本と実体が一致)と hook 動的検証が通る。
        init_repo(self.tmp)
        report = run_checks("static", self.tmp)
        drift = next(f for f in report.findings if f.rule_id == "claude-template-drift")
        self.assertEqual(drift.status, "pass")
        report_h = run_checks("hooks", self.tmp)
        self.assertTrue(all(f.status in ("pass", "skip") for f in report_h.findings))


if __name__ == "__main__":
    unittest.main()
