import json
import unittest

from ccrule_check.checks.hooks_dynamic import classify, BLOCK, REMINDER, ALLOW


class TestClassify(unittest.TestCase):
    def test_exit_2_is_block(self):
        self.assertEqual(classify(2, "", "denied"), BLOCK)

    def test_permission_deny_is_block(self):
        out = json.dumps({"hookSpecificOutput": {"permissionDecision": "deny"}})
        self.assertEqual(classify(0, out, ""), BLOCK)

    def test_top_level_decision_block(self):
        self.assertEqual(classify(0, json.dumps({"decision": "block"}), ""), BLOCK)

    def test_additional_context_is_reminder(self):
        out = json.dumps({"hookSpecificOutput": {"additionalContext": "注意"}})
        self.assertEqual(classify(0, out, ""), REMINDER)

    def test_empty_is_allow(self):
        self.assertEqual(classify(0, "", ""), ALLOW)

    def test_explicit_allow(self):
        out = json.dumps({"hookSpecificOutput": {"permissionDecision": "allow"}})
        self.assertEqual(classify(0, out, ""), ALLOW)

    def test_garbage_stdout_is_allow(self):
        self.assertEqual(classify(0, "not json", ""), ALLOW)


if __name__ == "__main__":
    unittest.main()
