import json
import os
import unittest

from helpers import ROOT


class ExamplesTest(unittest.TestCase):
    def load(self, name):
        with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as f:
            return json.load(f)

    def test_settings_registers_three_events(self):
        for filename, expected_cmd in (("settings.json", "python3"), ("settings.windows.json", "python")):
            hooks = self.load(filename)["hooks"]
            self.assertEqual(set(hooks), {"PostToolUse", "PostToolUseFailure", "Stop"}, filename)
            for event, sub in (("PostToolUse", "record"), ("PostToolUseFailure", "record"), ("Stop", "check")):
                handler = hooks[event][0]["hooks"][0]
                self.assertEqual(handler["type"], "command", filename)
                self.assertEqual(handler["command"], expected_cmd, filename)
                self.assertEqual(handler["args"],
                                 ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", sub], filename)
            for event in ("PostToolUse", "PostToolUseFailure"):
                self.assertEqual(hooks[event][0]["matcher"], "Bash|PowerShell|Grep|Glob|Read|Write|Edit", filename)
            self.assertGreater(hooks["Stop"][0]["hooks"][0]["timeout"], 60, filename)

    def test_config_example_is_valid(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "hook"))
        from fukagiri_lib import config
        data = self.load("fukagiri.json")
        for key, value in data.items():
            self.assertIn(key, config.DEFAULTS)
            self.assertTrue(config._valid(key, value), key)

    RULE = (".claude", "rules", "writing-rules.md")
    SKILL = (".claude", "skills", "fukagiri-writing", "SKILL.md")

    def read(self, parts):
        with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
            return f.read()

    def skill_parts(self):
        """スキルの (frontmatter, 本文) を返す。"""
        head, body = self.read(self.SKILL).split("\n---\n", 1)
        self.assertTrue(head.startswith("---\n"))
        return head, body

    def test_rule_is_a_short_entry_that_always_loads(self):
        """毎回読まれる入口は短くし、paths などの条件を付けない。"""
        text = self.read(self.RULE)
        self.assertTrue(text.startswith("# 文書出力ルール"))
        self.assertLessEqual(len(text.splitlines()), 20)

    def test_rule_tells_where_to_save_and_which_skill_to_call(self):
        """保存先は hook の検査対象と一致させる。スキルが呼ばれなくても検査を効かせるため。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "hook"))
        from fukagiri_lib import config
        text = self.read(self.RULE)
        for d in config.DEFAULTS["target_dirs"]:
            self.assertIn("`" + d + "/`", text)
        self.assertIn("`fukagiri-writing`", text)

    def test_skill_can_be_called_by_the_model(self):
        head, body = self.skill_parts()
        self.assertIn("\nname: fukagiri-writing\n", head)
        description = [x for x in head.split("\n") if x.startswith("description: ")][0]
        for word in ("調査レポート", "設計案", "実装プラン", "完了報告"):
            self.assertIn(word, description)
        self.assertNotIn("disable-model-invocation", head)
        self.assertIn("## 確認方法", body)

    def test_rule_and_skill_do_not_repeat_each_other(self):
        rule = {x.strip() for x in self.read(self.RULE).split("\n") if len(x.strip()) > 10}
        skill = {x.strip() for x in self.skill_parts()[1].split("\n")}
        self.assertEqual(rule & skill, set())

    def test_install_steps_copy_rule_and_skill(self):
        for parts in (("README.md",), ("specs", "001-writing-rules-hook", "quickstart.md")):
            text = self.read(parts)
            self.assertIn("/.claude/rules/writing-rules.md", text)
            self.assertIn("/.claude/skills/fukagiri-writing", text)

    def test_rules_ask_for_trailing_spaces_and_show_them(self):
        """hook が警告する行末スペースを、スキルでも求め、入口と良い例で見せる。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "hook"))
        from fukagiri_lib import fixer
        self.assertIn("半角スペースを2つ付けてから改行する", self.read(self.SKILL))
        for parts in (self.RULE, self.SKILL):
            lines = self.read(parts).split("\n")
            missing = [i + 1 for i in fixer.soft_break_indexes(lines) if not lines[i + 1].startswith("</")]
            self.assertEqual(missing, [], parts[-1])
