import unittest

from ccrule_check.checks.reads import check_reads
from ccrule_check.transcript import ToolEvent
from ccrule_check.report import PASS, FAIL, SKIP

ROOT = "/repo"


def ev(seq, name, rel):
    return ToolEvent(seq=seq, name=name, file_path=f"{ROOT}/{rel}")


def status_of(findings, rule_id):
    return next(f.status for f in findings if f.rule_id == rule_id)


CONFIG = {
    "required_reads": {
        "rules": [
            {"id": "design-before-src", "when_edit_glob": "src/**",
             "must_read": ["CLAUDE.md", "docs/design/**"], "match": "any"},
            {"id": "decisions-before-design", "when_edit_glob": "docs/design/**",
             "must_read": ["docs/decisions-index.md"], "match": "all"},
        ]
    }
}


class TestReads(unittest.TestCase):
    def test_pass_when_required_doc_read_before_edit(self):
        events = [
            ev(0, "Read", "CLAUDE.md"),
            ev(1, "Edit", "src/feature.py"),
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), PASS)

    def test_fail_when_edit_without_required_read(self):
        events = [
            ev(0, "Read", "README.md"),          # 無関係な読み
            ev(1, "Write", "src/feature.py"),
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), FAIL)

    def test_fail_when_read_happens_after_edit(self):
        # 順序が逆: 編集後に読んでも「編集前に読了」ではない
        events = [
            ev(0, "Edit", "src/feature.py"),
            ev(1, "Read", "CLAUDE.md"),
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), FAIL)

    def test_skip_when_rule_not_exercised(self):
        events = [ev(0, "Edit", "tests/x.py")]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), SKIP)

    def test_any_mode_satisfied_by_either(self):
        events = [
            ev(0, "Read", "docs/design/api.yaml"),
            ev(1, "Edit", "src/a.py"),
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), PASS)

    def test_all_mode_requires_every_doc(self):
        events = [
            ev(0, "Edit", "docs/design/new.md"),  # 必須の decisions-index 未読
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "decisions-before-design"), FAIL)

    def test_first_edit_is_the_strict_boundary(self):
        # 1回目の編集前に未読 → たとえ後で読んでも FAIL
        events = [
            ev(0, "Edit", "src/a.py"),
            ev(1, "Read", "CLAUDE.md"),
            ev(2, "Edit", "src/b.py"),
        ]
        f = check_reads(ROOT, CONFIG, events)
        self.assertEqual(status_of(f, "design-before-src"), FAIL)


if __name__ == "__main__":
    unittest.main()
