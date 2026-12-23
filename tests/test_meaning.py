import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib.meaning import same_meaning

ORIG = ("キャッシュは有効だが、TTLが未設定のため、古い値が残り、"
        "DBと不整合が起きる場合がある(`src/cache.ts:42`)[確認1]。")


class MeaningTest(unittest.TestCase):
    def test_good_split(self):
        self.assertTrue(same_meaning(ORIG, [
            "キャッシュは有効だが、TTLが未設定である(`src/cache.ts:42`)[確認1]。",
            "そのため、古い値が残り、DBと不整合が起きる場合がある。"]))

    def test_number_changed(self):
        self.assertFalse(same_meaning("3件ある。", ["4件ある。"]))
        self.assertFalse(same_meaning("３件ある。", ["件ある。"]))

    def test_negation_dropped(self):
        self.assertFalse(same_meaning("使われていない。", ["使われている。"]))
        self.assertFalse(same_meaning("確認せずに進めた。", ["確認して進めた。"]))

    def test_condition_dropped(self):
        self.assertFalse(same_meaning(ORIG, [ORIG.replace("場合がある", "")]))
        self.assertFalse(same_meaning("失敗したら止める。", ["失敗して止める。"]))

    def test_speculation_dropped(self):
        self.assertFalse(same_meaning("原因はキャッシュだろう。", ["原因はキャッシュだ。"]))
        self.assertFalse(same_meaning("推測: 原因はA。", ["原因はA。"]))
        self.assertFalse(same_meaning("未確認: Bは読んでいない。", ["Bは読んでいない。"]))

    def test_code_link_ref_english_bold(self):
        self.assertFalse(same_meaning("`a.py` を見る。", ["`b.py` を見る。"]))
        self.assertFalse(same_meaning("[公式](https://a.example/x)を見る。", ["公式を見る。"]))
        self.assertFalse(same_meaning("根拠がある[確認2]。", ["根拠がある[確認3]。"]))
        self.assertFalse(same_meaning("Redis を使う。", ["キャッシュを使う。"]))
        self.assertFalse(same_meaning("**80字**以内。", ["80字以内。"]))

    def test_connectors_allowed(self):
        self.assertTrue(same_meaning("書き込みが多く、更新が遅い。",
                                     ["書き込みが多い。", "そのため、更新が遅い。"]))
        self.assertTrue(same_meaning("速いが、高い。", ["速い。", "ただし、高い。"]))
