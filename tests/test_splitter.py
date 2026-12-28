import os
import unittest
import tempfile
import shutil

from helpers import HOOK_DIR, fake_claude  # noqa: F401
from fukagiri_lib import splitter

LONG = "キャッシュは有効だが、TTLが未設定のため、古い値が残り、DBと不整合が起きる場合がある。" * 2


class SplitterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.cfg = {"model": "haiku", "timeout_sec": 5, "max_chars": 80}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self, body):
        env = {k: v for k, v in os.environ.items() if not k.startswith("FUKAGIRI_")}
        env["FUKAGIRI_CLAUDE_BIN"] = fake_claude(self.tmp, body)
        return env

    def test_us5_s3_call_arguments_and_env(self):
        log = os.path.join(self.tmp, "log.json")
        body = ("with open(%r, 'w', encoding='utf-8') as _f:\n"
                "    json.dump({'argv': sys.argv[1:], 'inner': os.environ.get('FUKAGIRI_INNER'),"
                " 'cwd': os.getcwd(), 'stdin': sys.stdin.read()}, _f, ensure_ascii=False)\n"
                "print(json.dumps({'1': ['短い。']}))\n") % log
        splitter.request_splits(["長い文。"], self.cfg, self.env(body))
        import json
        with open(log, encoding="utf-8") as f:
            got = json.load(f)
        self.assertEqual(got["argv"], ["-p", "--model", "haiku", "--tools", "", "--no-session-persistence"])
        self.assertEqual(got["inner"], "1")
        self.assertNotEqual(os.path.realpath(got["cwd"]), os.path.realpath(os.getcwd()))
        self.assertIn("長い文。", got["stdin"])

    def test_accept_valid(self):
        body = ("print(json.dumps({'1': ['キャッシュは有効だが、TTLが未設定である。',"
                " 'そのため、古い値が残り、DBと不整合が起きる場合がある。']}))\n")
        res = splitter.split_long_sentences(
            ["キャッシュは有効だが、TTLが未設定のため、古い値が残り、DBと不整合が起きる場合がある。"],
            self.cfg, self.env(body))
        self.assertEqual(len(res.accepted[0]), 2)
        self.assertEqual(res.rejected, [])

    def test_reject_meaning_change(self):
        body = "print(json.dumps({'1': ['キャッシュは無効だ。', 'DBと不整合が起きる。']}))\n"
        res = splitter.split_long_sentences(["キャッシュは有効だが、DBと不整合が起きる場合がある。"],
                                            self.cfg, self.env(body))
        self.assertEqual(res.accepted, {})
        self.assertEqual(res.rejected, [0])

    def test_reject_still_too_long(self):
        s = "あ" * 100 + "。"
        body = "print(json.dumps({'1': [%r]}))\n" % s
        res = splitter.split_long_sentences([s], self.cfg, self.env(body))
        self.assertEqual(res.accepted, {})

    def test_broken_output(self):
        res = splitter.split_long_sentences(["長い。"], self.cfg, self.env("print('not json')\n"))
        self.assertEqual(res.accepted, {})
        self.assertTrue(res.error)

    def test_missing_number(self):
        res = splitter.split_long_sentences(["一。", "二。"], self.cfg,
                                            self.env("print(json.dumps({'1': ['一。']}))\n"))
        self.assertEqual(res.accepted, {})
        self.assertTrue(res.error)

    def test_failure_exit(self):
        res = splitter.split_long_sentences(["長い。"], self.cfg, self.env("sys.exit(3)\n"))
        self.assertTrue(res.error)

    def test_timeout(self):
        self.cfg["timeout_sec"] = 1
        res = splitter.split_long_sentences(["長い。"], self.cfg,
                                            self.env("import time\ntime.sleep(5)\n"))
        self.assertIn("時間", res.error)

    def test_missing_binary(self):
        res = splitter.split_long_sentences(["長い。"], self.cfg,
                                            {"FUKAGIRI_CLAUDE_BIN": "/nonexistent/claude"})
        self.assertTrue(res.error)

    def test_json_in_code_fence(self):
        body = "print('```json')\nprint(json.dumps({'1': ['一。', '二。']}))\nprint('```')\n"
        res = splitter.split_long_sentences(["一。二。"], self.cfg, self.env(body))
        self.assertEqual(res.accepted, {0: ["一。", "二。"]})

    def test_resolves_binary_via_shutil_which(self):
        from unittest import mock
        import subprocess
        fake_res = mock.Mock(returncode=0, stdout=b'{"1": ["a", "b"]}', stderr=b"")
        with mock.patch("shutil.which", return_value="C:\\npm\\claude.cmd") as m_which, \
                mock.patch.object(subprocess, "run", return_value=fake_res) as m_run:
            data = splitter.request_splits(["長い文。"], self.cfg, {"PATH": "C:\\npm"})
        self.assertEqual(data, {"1": ["a", "b"]})
        m_which.assert_called_once_with("claude", path="C:\\npm")
        self.assertEqual(m_run.call_args[0][0][0], "C:\\npm\\claude.cmd")

