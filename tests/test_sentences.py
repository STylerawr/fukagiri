import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import sentences as S


class SentencesTest(unittest.TestCase):
    def test_split(self):
        self.assertEqual(S.split_sentences("一。二。三"), ["一。", "二。", "三"])

    def test_no_split_in_inline_code_or_brackets(self):
        self.assertEqual(S.split_sentences("`a。b` は（例。注）と「引用。」です。次。"),
                         ["`a。b` は（例。注）と「引用。」です。", "次。"])
        self.assertEqual(S.split_sentences("``x。`y`。z``。次。"), ["``x。`y`。z``。", "次。"])

    def test_unbalanced_bracket_does_not_block(self):
        self.assertEqual(S.split_sentences("1) 項目。次。"), ["1) 項目。", "次。"])

    def test_count_plain(self):
        self.assertEqual(S.count_chars("あいう。"), 4)

    def test_count_excludes_url_and_ref(self):
        self.assertEqual(S.count_chars("見る https://example.com/a/b [確認1]。"), 3)
        self.assertEqual(S.count_chars("[公式](https://example.com/x)を見る。"), 6)

    def test_count_inline_code_capped(self):
        self.assertEqual(S.count_chars("`abc`。"), 4)
        self.assertEqual(S.count_chars("`" + "a" * 30 + "`。"), 11)

    def test_count_ignores_markup(self):
        self.assertEqual(S.count_chars("- **重要**です。  "), 5)
        self.assertEqual(S.count_chars("> 1. 引用。"), 3)

    def test_strip_prefix(self):
        self.assertEqual(S.split_prefix("  - 項目。"), ("  - ", "項目。"))
        self.assertEqual(S.split_prefix("> 1. 引用。"), ("> 1. ", "引用。"))
        self.assertEqual(S.split_prefix("本文。"), ("", "本文。"))
