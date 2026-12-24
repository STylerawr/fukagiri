import json
import os
import unittest

from helpers import ROOT


class ExamplesTest(unittest.TestCase):
    def load(self, name):
        with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as f:
            return json.load(f)

    def test_settings_registers_three_events(self):
        hooks = self.load("settings.json")["hooks"]
        self.assertEqual(set(hooks), {"PostToolUse", "PostToolUseFailure", "Stop"})
        for event, sub in (("PostToolUse", "record"), ("PostToolUseFailure", "record"), ("Stop", "check")):
            handler = hooks[event][0]["hooks"][0]
            self.assertEqual(handler["type"], "command")
            self.assertEqual(handler["command"], "python3")
            self.assertEqual(handler["args"],
                             ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", sub])
        for event in ("PostToolUse", "PostToolUseFailure"):
            self.assertEqual(hooks[event][0]["matcher"], "Bash|Grep|Glob|Read|Write|Edit")
        self.assertGreater(hooks["Stop"][0]["hooks"][0]["timeout"], 60)

    def test_config_example_is_valid(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "hook"))
        from fukagiri_lib import config
        data = self.load("fukagiri.json")
        for key, value in data.items():
            self.assertIn(key, config.DEFAULTS)
            self.assertTrue(config._valid(key, value), key)

    def test_rules_file_present(self):
        path = os.path.join(ROOT, ".claude", "rules", "writing-rules.md")
        text = open(path, encoding="utf-8").read()
        self.assertTrue(text.startswith("# 文書出力ルール"))
        self.assertIn("## 確認方法", text)

    def test_rules_ask_for_trailing_spaces_and_show_them(self):
        """hook が警告する行末スペースを、文書ルールでも求め、良い例で見せる。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "hook"))
        from fukagiri_lib import fixer
        path = os.path.join(ROOT, ".claude", "rules", "writing-rules.md")
        with open(path, encoding="utf-8") as f:
            lines = f.read().split("\n")
        self.assertTrue(any("半角スペースを2つ付けてから改行する" in line for line in lines))
        missing = [i + 1 for i in fixer.soft_break_indexes(lines) if not lines[i + 1].startswith("</")]
        self.assertEqual(missing, [])
