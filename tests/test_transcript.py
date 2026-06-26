import json
import os
import tempfile
import unittest

from ccrule_check.transcript import parse_tool_events, slug_for_repo


def _assistant_line(blocks):
    return json.dumps({"type": "assistant", "message": {"role": "assistant", "content": blocks}})


def _tool_use(name, file_path):
    return {"type": "tool_use", "id": "x", "name": name, "input": {"file_path": file_path}}


class TestTranscript(unittest.TestCase):
    def test_parse_orders_and_filters(self):
        lines = [
            json.dumps({"type": "user", "message": {"content": "hi"}}),
            _assistant_line([{"type": "text", "text": "thinking"},
                             _tool_use("Read", "/repo/CLAUDE.md")]),
            _assistant_line([_tool_use("Bash", None)]),          # 無視される
            _assistant_line([_tool_use("Edit", "/repo/src/a.py")]),
            "not json",                                           # 壊れ行は飛ばす
        ]
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            fh.write("\n".join(lines))
            path = fh.name
        try:
            events = parse_tool_events(path)
        finally:
            os.unlink(path)

        self.assertEqual([e.name for e in events], ["Read", "Edit"])
        self.assertEqual([e.seq for e in events], [0, 1])
        self.assertEqual(events[0].file_path, "/repo/CLAUDE.md")

    def test_slug(self):
        self.assertEqual(
            slug_for_repo("/Users/x/Documents/ccrule_check"),
            "-Users-x-Documents-ccrule-check")


if __name__ == "__main__":
    unittest.main()
