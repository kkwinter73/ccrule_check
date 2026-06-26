import os
import tempfile
import shutil
import unittest

from ccrule_check.govern import compute_governance, expand_paths, _walk_files

CONFIG = {
    "required_reads": {
        "rules": [
            {"id": "design-before-core", "when_edit_glob": "core/src/**",
             "must_read": ["core/CLAUDE.md", "docs/design/**"], "match": "any"},
        ]
    }
}


class TestGovern(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for rel in ["core/src/game.ts", "core/src/util/x.ts", "core/CLAUDE.md",
                    "docs/design/core-design.md", "web/src/App.tsx", "README.md"]:
            p = os.path.join(self.tmp, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write("x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_paths_mode_maps_governing_docs(self):
        r = compute_governance(self.tmp, CONFIG, paths=["core/src"])
        self.assertEqual(r["mode"], "paths")
        target_files = {t["file"] for t in r["targets"]}
        self.assertIn("core/src/game.ts", target_files)
        self.assertIn("core/src/util/x.ts", target_files)  # 再帰 ** が効く
        gov = {d["path"] for d in r["governing_docs"]}
        self.assertIn("core/CLAUDE.md", gov)
        self.assertIn("docs/design/core-design.md", gov)  # glob が実ファイルに解決される

    def test_ungoverned_listed(self):
        # web/src と README は core/src ルールに当たらない → ungoverned
        r = compute_governance(self.tmp, CONFIG, paths=["web/src", "README.md"])
        self.assertEqual(r["targets"], [])
        self.assertIn("web/src/App.tsx", r["ungoverned"])
        self.assertIn("README.md", r["ungoverned"])

    def test_read_status_null_without_transcript(self):
        # 一時ディレクトリには transcript が無い → read_in_session は None(判定不能)
        r = compute_governance(self.tmp, CONFIG, paths=["core/src"])
        self.assertTrue(all(d["read_in_session"] is None for d in r["governing_docs"]))

    def test_skip_dirs_excluded(self):
        os.makedirs(os.path.join(self.tmp, "node_modules/pkg"))
        with open(os.path.join(self.tmp, "node_modules/pkg/a.js"), "w") as f:
            f.write("x")
        files = _walk_files(self.tmp)
        self.assertFalse(any("node_modules" in f for f in files))

    def test_expand_paths_glob(self):
        cache = _walk_files(self.tmp)
        got = expand_paths(self.tmp, ["core/src/**"], cache)
        self.assertIn("core/src/game.ts", got)
        self.assertNotIn("web/src/App.tsx", got)


if __name__ == "__main__":
    unittest.main()
