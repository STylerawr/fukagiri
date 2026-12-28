import os
import unittest

from helpers import HookTestCase


class EntryTest(HookTestCase):
    def test_us5_s3_inner_marker_does_nothing(self):
        path = self.write_doc("docs/reports/a.md", "一。二。\n")
        code, out, err = self.run_hook("record", self.tool_event("Write", {"file_path": path}),
                                       extra_env={"FUKAGIRI_INNER": "1"})
        self.assertEqual((code, out, err), (0, None, ""))
        self.assertFalse(os.path.exists(self.home))
        code, out, err = self.run_hook("check", self.stop_event(), extra_env={"FUKAGIRI_INNER": "1"})
        self.assertEqual((code, out, err), (0, None, ""))

    def test_broken_input_record(self):
        code, out, err = self.run_hook("record", None, raw="{not json")
        self.assertEqual(code, 0)
        self.assertIsNone(out)
        self.assertIn("fukagiri", err)

    def test_broken_input_check(self):
        code, out, err = self.run_hook("check", None, raw="")
        self.assertEqual(code, 0)
        self.assertIn("fukagiri", out["systemMessage"])
        self.assertNotIn("decision", out)

    def test_unknown_subcommand(self):
        code, out, err = self.run_hook("explode", {})
        self.assertEqual(code, 0)

    def test_internal_error_is_warning_only(self):
        path = self.write_with_record("docs/reports/a.md", "一。二。\n")
        code, out, err = self.run_hook("check", self.stop_event(),
                                       extra_env={"FUKAGIRI_TEST_RAISE": "1"})
        self.assertEqual(code, 0)
        self.assertIn("内部エラー", out["systemMessage"])
        self.assertNotIn("decision", out)
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。二。\n")

    @unittest.skipIf(os.name == "nt", "POSIX chmod only")
    def test_unwritable_home(self):
        os.makedirs(self.home)
        os.chmod(self.home, 0o500)
        try:
            path = self.write_doc("docs/reports/a.md", "一。二。\n")
            code, out, err = self.run_hook("record", self.tool_event("Write", {"file_path": path}))
            self.assertEqual(code, 0)
            code, out, err = self.run_hook("check", self.stop_event())
            self.assertEqual(code, 0)
            if out:
                self.assertNotIn("decision", out)
        finally:
            os.chmod(self.home, 0o700)

    def test_unwritable_home_file_collision_cross_platform(self):
        with open(self.home, "w", encoding="utf-8") as f:
            f.write("not a dir")
        path = self.write_doc("docs/reports/a.md", "一。二。\n")
        code, out, err = self.run_hook("record", self.tool_event("Write", {"file_path": path}))
        self.assertEqual(code, 0)
        code, out, err = self.run_hook("check", self.stop_event())
        self.assertEqual(code, 0)
        if out:
            self.assertNotIn("decision", out)

    def test_windows_os_name_is_no_longer_noop(self):
        import io
        import json as _json
        from unittest import mock
        import fukagiri as entry
        from fukagiri_lib import platform_util

        self.write_with_record("docs/reports/a.md", "一。二。\n")
        stdin = io.StringIO(_json.dumps(self.stop_event()))
        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(os, "name", "nt"), \
                mock.patch.object(platform_util, "is_windows", return_value=True), \
                mock.patch.dict(os.environ, self.env, clear=True), \
                mock.patch("sys.stdin", stdin), \
                mock.patch("sys.stdout", stdout), \
                mock.patch("sys.stderr", stderr):
            code = entry.main(["fukagiri.py", "check"])
        self.assertEqual(code, 0)
        parsed = _json.loads(stdout.getvalue())
        self.assertIn("docs/reports/a.md", parsed["systemMessage"])

    def test_utf8_bom_stdin_is_accepted(self):
        import json as _json
        path = self.write_with_record("docs/reports/a.md", "一。二。\n")
        raw = "\ufeff" + _json.dumps(self.stop_event())
        code, out, err = self.run_hook("check", None, raw=raw)
        self.assertEqual(code, 0)
        self.assertIn("docs/reports/a.md", out["systemMessage"])

