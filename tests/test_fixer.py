import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib.fixer import fix_newlines


class FixerTest(unittest.TestCase):
    def test_split_with_trailing_spaces(self):
        self.assertEqual(fix_newlines("一。二。三。\n", True), "一。  \n二。  \n三。\n")

    def test_without_trailing_spaces(self):
        self.assertEqual(fix_newlines("一。二。\n", False), "一。\n二。\n")

    def test_soft_wrapped_line_gets_spaces(self):
        self.assertEqual(fix_newlines("一。\n二。\n\n三。\n", True), "一。  \n二。\n\n三。\n")

    def test_idempotent(self):
        text = "# 見出し。です。\n一。二。\n- 項目。続き。\n  - 入れ子。続き。\n> 引用。続き。\n\n```\na。b。\n```\n"
        once = fix_newlines(text, True)
        self.assertEqual(fix_newlines(once, True), once)

    def test_list_continuation_indent(self):
        self.assertEqual(fix_newlines("- 項目。続き。\n", True), "- 項目。  \n  続き。\n")
        self.assertEqual(fix_newlines("1. 手順。続き。\n", True), "1. 手順。  \n   続き。\n")
        self.assertEqual(fix_newlines("  - 入れ子。続き。\n", True), "  - 入れ子。  \n    続き。\n")

    def test_blockquote(self):
        self.assertEqual(fix_newlines("> 引用。続き。\n", True), "> 引用。  \n> 続き。\n")

    def test_excluded_parts_unchanged(self):
        text = ("---\nt: a。b。\n---\n# 見出し。です。\n| a。b。 |\n|---|\n```\nx。y。\n```\n"
                "<!-- a。b。 -->\n")
        self.assertEqual(fix_newlines(text, True), text)

    def test_inline_code_and_brackets(self):
        text = "`a。b` と（注。注）です。\n"
        self.assertEqual(fix_newlines(text, True), text)

    def test_existing_spaces_kept(self):
        self.assertEqual(fix_newlines("一。   \n二。\n", True), "一。   \n二。\n")

    def test_no_spaces_before_list_or_blank(self):
        self.assertEqual(fix_newlines("一。\n- 項目。\n", True), "一。\n- 項目。\n")

    def test_crlf_kept(self):
        self.assertEqual(fix_newlines("一。二。\r\n", True), "一。  \r\n二。\r\n")

    def test_mixed_crlf_and_lf_handled_safely(self):
        self.assertEqual(fix_newlines("一。二。\r\n三。四。\n", True),
                         "一。  \r\n二。  \r\n三。  \r\n四。\r\n")

    def test_utf8_bom_preserved_with_frontmatter(self):
        src = "\ufeff---\nt: a。b。\n---\n一。二。\n"
        want = "\ufeff---\nt: a。b。\n---\n一。  \n二。\n"
        self.assertEqual(fix_newlines(src, True), want)
        self.assertEqual(fix_newlines(want, True), want)

