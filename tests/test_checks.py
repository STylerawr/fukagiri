import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import checks, fixer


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

    def test_crlf_hard_break_starts_new_paragraph(self):
        text = "あ" * 50 + "  \r\n" + "い" * 50 + "。\r\n"
        self.assertEqual(self.rules(text), [])

    def test_utf8_bom_with_frontmatter_ignored(self):
        text = "\ufeff---\ntitle: a。b。\n---\n本文。\n"
        self.assertEqual(self.rules(text), [])



class TrailingSpacesTest(unittest.TestCase):
    def lines(self, text, **kw):
        return [v.line for v in checks.check_format(text, 80, **kw) if v.rule == "trailing_spaces"]

    def test_missing(self):
        self.assertEqual(self.lines("一。\n二。\n"), [1])

    def test_one_space_is_not_enough(self):
        self.assertEqual(self.lines("一。 \n二。\n"), [1])

    def test_enough(self):
        self.assertEqual(self.lines("一。  \n二。\n"), [])

    def test_disabled(self):
        self.assertEqual(self.lines("一。\n二。\n", trailing_spaces=False), [])

    def test_only_where_next_line_continues_the_paragraph(self):
        text = "一。\n\n二。\n# 見出し\n三。\n- 四。\n- 五。\n> 六。\n\n```\n七。\n八。\n```\n"
        self.assertEqual(self.lines(text), [])

    def test_line_without_period_is_a_wrapped_sentence(self):
        self.assertEqual(self.lines("一は、\n二である。\n"), [])

    def test_list_continuation_and_quote(self):
        self.assertEqual(self.lines("- 一。\n  二。\n\n> 三。\n> 四。\n"), [1, 4])

    def test_crlf(self):
        self.assertEqual(self.lines("一。  \r\n二。\r\n三。\r\n"), [2])

    def test_same_count_as_fix_mode_and_none_left(self):
        for text in ("一。\n二。\n", "一。二。\n三。\n四。五\n六。\n", "- 一。二。\n  三。\n- 四。\n",
                     "> 一。\n> 二。\n三。\n", "一。 \r\n二。三。\r\n四。\r\n", "**一。**\n二。\n"):
            fixed, _, added = fixer.fix_newlines_counted(text, True)
            self.assertEqual(len(self.lines(text)), added, text)
            self.assertEqual(self.lines(fixed), [], text)
