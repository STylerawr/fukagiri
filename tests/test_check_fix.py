import os
import sys
import unittest

from helpers import HookTestCase, fake_claude

LONG = ("キャッシュは有効だが、TTLが未設定のため、古い値が残り、DBと不整合が起きる場合があることを、"
        "本番環境のログと設定ファイルを突き合わせて確認した結果として報告する。")
GOOD = ("print(json.dumps({'1': ['キャッシュは有効だが、TTLが未設定である。',"
        " 'そのため、古い値が残り、DBと不整合が起きる場合があることを、"
        "本番環境のログと設定ファイルを突き合わせて確認した結果として報告する。']}))\n")
BAD = "print(json.dumps({'1': ['キャッシュは無効だ。', 'DBと不整合が起きる。']}))\n"


class FixTest(HookTestCase):
    def setUp(self):
        super().setUp()
        self.write_config({"mode": "fix"})

    def fake(self, body):
        return {"FUKAGIRI_CLAUDE_BIN": fake_claude(self.tmp, body)}

    def test_us3_s1_newline_fixed(self):
        self.write_with_record("docs/reports/a.md", "一。二。\n")
        out = self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。  \n二。\n")
        self.assertNotIn("decision", out)
        self.assertIn("改行", out["systemMessage"])

    def test_us3_s2_idempotent_via_hook(self):
        self.write_with_record("docs/reports/a.md", "一。二。\n")
        self.check()
        first = self.read_doc("docs/reports/a.md")
        self.prompt_id = "p2"
        self.write_with_record("docs/reports/a.md", first)
        self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), first)

    def test_long_sentence_split_accepted(self):
        self.write_with_record("docs/reports/a.md", "前文。" + LONG + "\n")
        out = self.check(extra_env=self.fake(GOOD))
        text = self.read_doc("docs/reports/a.md")
        self.assertIn("前文。  \nキャッシュは有効だが、TTLが未設定である。  \nそのため、", text)
        self.assertIn("分割", out["systemMessage"])
        self.assertNotIn("文字数", out["systemMessage"])

    def test_us3_s3_meaning_change_rejected(self):
        self.write_with_record("docs/reports/a.md", "前文。" + LONG + "\n")
        out = self.check(extra_env=self.fake(BAD))
        self.assertEqual(self.read_doc("docs/reports/a.md"), "前文。  \n" + LONG + "\n")
        self.assertIn("捨て", out["systemMessage"])

    def test_us3_s4_haiku_failure_keeps_newline_fix(self):
        self.write_with_record("docs/reports/a.md", "前文。" + LONG + "\n")
        out = self.check(extra_env=self.fake("sys.exit(1)\n"))
        self.assertEqual(self.read_doc("docs/reports/a.md"), "前文。  \n" + LONG + "\n")
        self.assertNotIn("decision", out)

    def test_us3_s5_file_changed_during_check(self):
        path = self.write_with_record("docs/reports/a.md", "前文。" + LONG + "\n")
        body = ("with open(%r, 'w', encoding='utf-8', newline='\\n') as _f:\n"
                "    _f.write('別の内容。\\n')\n" % path) + GOOD
        out = self.check(extra_env=self.fake(body))
        self.assertEqual(self.read_doc("docs/reports/a.md"), "別の内容。\n")
        self.assertIn("上書き", out["systemMessage"])

    def test_us3_s6_excluded_parts_unchanged(self):
        text = "---\nt: a。b。\n---\n# 見出し。です。\n| a。b。 |\n```\nx。y。\n```\n<!-- a。b。 -->\n"
        self.write_with_record("docs/reports/a.md", text)
        self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), text)

    def test_trailing_spaces_off(self):
        self.write_config({"mode": "fix", "trailing_spaces": False})
        self.write_with_record("docs/reports/a.md", "一。二。\n")
        self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。\n二。\n")

    def test_no_ai_call_when_no_long_sentence(self):
        marker = os.path.join(self.tmp, "called")
        body = "with open(%r, 'w') as _f:\n    _f.write('x')\nprint('{}')\n" % marker
        self.write_with_record("docs/reports/a.md", "一。二。\n")
        self.check(extra_env=self.fake(body))
        self.assertFalse(os.path.exists(marker))

    def test_out_of_target_untouched_in_fix(self):
        self.write_with_record("notes/a.md", "一。二。\n")
        self.check()
        self.assertEqual(self.read_doc("notes/a.md"), "一。二。\n")

    @unittest.skipIf(os.name == "nt", "POSIX mode bits only")
    def test_file_mode_preserved(self):
        path = self.write_with_record("docs/reports/a.md", "一。二。\n")
        os.chmod(path, 0o640)
        self.check()
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o640)

    def test_bom_and_mixed_crlf_preserved_with_split(self):
        raw = "\ufeff---\nt: a。b。\n---\r\n前文。" + LONG + "\n"
        path = self.doc_path("docs/reports/bom.md")
        with open(path, "wb") as f:
            f.write(raw.encode("utf-8"))
        self.record("Write", {"file_path": path})
        self.check(extra_env=self.fake(GOOD))
        with open(path, "rb") as f:
            got = f.read().decode("utf-8")
        self.assertTrue(got.startswith("\ufeff---\r\nt: a。b。\r\n---\r\n"))
        self.assertIn("前文。  \r\nキャッシュは有効だが、TTLが未設定である。  \r\nそのため、", got)



class FixAtomicityTest(HookTestCase):
    def test_exception_midway_writes_nothing(self):
        import io
        import json as _json
        from unittest import mock
        from fukagiri_lib import checks, hook

        self.write_config({"mode": "fix"})
        self.write_with_record("docs/reports/a.md", "一。二。\n")
        self.write_with_record("docs/reports/b.md", "三。四。\n")
        calls = {"n": 0}
        original = checks.check_verification

        def boom(*a, **k):
            calls["n"] += 1
            if calls["n"] == 2:
                raise RuntimeError("midway")
            return original(*a, **k)

        stdin = io.StringIO(_json.dumps(self.stop_event()))
        with mock.patch.object(checks, "check_verification", boom):
            with self.assertRaises(RuntimeError):
                hook.run_check(stdin, self.env)
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。二。\n")
        self.assertEqual(self.read_doc("docs/reports/b.md"), "三。四。\n")
