import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import checks


class ChecksTest(unittest.TestCase):
    def rules(self, text, max_chars=80):
        return [(v.rule, v.line) for v in checks.check_format(text, max_chars)]

    def test_newline_violation(self):
        self.assertEqual(self.rules("一。二。\n"), [("newline", 1)])

    def test_newline_ok(self):
        self.assertEqual(self.rules("一。  \n二。\n"), [])

    def test_newline_ignores_excluded(self):
        text = "# 見出し。です。\n| a。b。 |\n```\nx。y。\n```\n<!-- a。b。 -->\n"
        self.assertEqual(self.rules(text), [])

    def test_newline_inline_code_and_brackets(self):
        self.assertEqual(self.rules("`a。b` と（注。注）です。\n"), [])

    def test_length_violation(self):
        long = "あ" * 81 + "。"
        self.assertEqual(self.rules(long + "\n"), [("length", 1)])
        self.assertEqual(self.rules("あ" * 79 + "。\n"), [])

    def test_length_across_soft_wrap(self):
        text = "あ" * 50 + "\n" + "い" * 40 + "。\n"
        self.assertEqual(self.rules(text), [("length", 1)])

    def test_length_custom_max(self):
        self.assertEqual(self.rules("あいうえお。\n", max_chars=3), [("length", 1)])

    def test_list_items_are_separate(self):
        text = "- " + "あ" * 50 + "\n- " + "い" * 50 + "\n"
        self.assertEqual(self.rules(text), [])
