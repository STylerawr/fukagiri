import io
import os
import shutil
import tempfile
import unittest
from unittest import mock

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import platform_util as P


class FakeStream(object):
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def reconfigure(self, **kwargs):
        if self.fail:
            raise OSError("cannot reconfigure")
        self.calls.append(kwargs)


class PlatformUtilTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fukagiri-plat-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_configure_stdio_sets_utf8_and_ignores_unsupported_streams(self):
        s_in, s_out, s_err = FakeStream(), FakeStream(), FakeStream(fail=True)
        P.configure_stdio(s_in, s_out, s_err)
        self.assertEqual(s_in.calls, [{"encoding": "utf-8", "errors": "replace"}])
        self.assertEqual(s_out.calls, [{"encoding": "utf-8", "errors": "replace"}])
        # StringIO には reconfigure がないが例外を出さない
        P.configure_stdio(io.StringIO(), io.StringIO(), io.StringIO())

    def test_from_msys_path(self):
        self.assertEqual(P.from_msys_path("/c/Users/me/repo", windows=True), "C:\\Users\\me\\repo")
        self.assertEqual(P.from_msys_path("/d", windows=True), "D:\\")
        self.assertEqual(P.from_msys_path("/d/", windows=True), "D:\\")
        # UNC や通常の POSIX パスは変換しない
        self.assertEqual(P.from_msys_path("//server/share", windows=True), "//server/share")
        self.assertEqual(P.from_msys_path("/usr/bin/python", windows=True), "/usr/bin/python")
        # POSIX 環境では変換しない
        self.assertEqual(P.from_msys_path("/c/Users/me/repo", windows=False), "/c/Users/me/repo")

    def test_normalize_path_windows(self):
        self.assertEqual(P.normalize_path("docs/reports/a.md", "C:\\Repo", windows=True),
                         "C:\\Repo\\docs\\reports\\a.md")
        self.assertEqual(P.normalize_path("/c/Repo/docs/a.md", "C:\\Other", windows=True),
                         "C:\\Repo\\docs\\a.md")
        self.assertEqual(P.normalize_path("docs/a.md", "/c/Repo", windows=True),
                         "C:\\Repo\\docs\\a.md")

    def test_is_under_windows_case_and_msys(self):
        self.assertTrue(P.is_under("C:\\Repo\\docs\\reports\\a.md", "c:/repo/docs/reports", windows=True))
        self.assertTrue(P.is_under("/c/Repo/docs/reports/a.md", "C:\\repo\\docs\\reports", windows=True))
        self.assertFalse(P.is_under("D:\\Repo\\docs\\reports\\a.md", "C:\\Repo\\docs\\reports", windows=True))
        self.assertFalse(P.is_under("C:\\Repo\\docs\\reports2\\a.md", "C:\\Repo\\docs\\reports", windows=True))

    def test_path_key_case_insensitive_on_windows(self):
        a = P.path_key("C:\\Repo\\docs\\reports\\A.md", windows=True)
        b = P.path_key("/c/repo/docs/reports/a.md", windows=True)
        self.assertEqual(a, b)

    def test_display_relpath_uses_forward_slashes(self):
        rel = P.display_relpath("C:\\Repo\\docs\\reports\\a.md", "c:/repo", windows=True)
        self.assertEqual(rel, "docs/reports/a.md")
        other = P.display_relpath("D:\\Elsewhere\\a.md", "C:\\Repo", windows=True)
        self.assertEqual(other, "D:\\Elsewhere\\a.md")

    def test_sanitize_filename_handles_windows_reserved_and_trailing_dots(self):
        self.assertEqual(P.sanitize_filename("sess-1"), "sess-1")
        self.assertEqual(P.sanitize_filename("CON"), "_CON")
        self.assertEqual(P.sanitize_filename("nul.jsonl"), "_nul.jsonl")
        self.assertEqual(P.sanitize_filename("com1"), "_com1")
        self.assertEqual(P.sanitize_filename("LPT9.log"), "_LPT9.log")
        self.assertEqual(P.sanitize_filename("abc..."), "abc")
        self.assertEqual(P.sanitize_filename("..."), "unknown")
        self.assertEqual(P.sanitize_filename("../../etc/passwd").startswith(".."), False)

    def test_atomic_replace_retries_on_windows_permission_error(self):
        src = os.path.join(self.tmp, "src.txt")
        dst = os.path.join(self.tmp, "dst.txt")
        with open(src, "w", encoding="utf-8") as f:
            f.write("new")
        with open(dst, "w", encoding="utf-8") as f:
            f.write("old")

        real_replace = os.replace
        calls = {"n": 0}

        def flaky(a, b):
            calls["n"] += 1
            if calls["n"] < 3:
                raise PermissionError("locked")
            return real_replace(a, b)

        with mock.patch.object(os, "replace", side_effect=flaky):
            P.atomic_replace(src, dst, retries=3, delay=0.001, windows=True)
        self.assertEqual(calls["n"], 3)
        with open(dst, encoding="utf-8") as f:
            self.assertEqual(f.read(), "new")

    def test_atomic_replace_does_not_retry_on_posix(self):
        with mock.patch.object(os, "replace", side_effect=PermissionError("denied")) as m:
            with self.assertRaises(PermissionError):
                P.atomic_replace("a", "b", retries=3, delay=0.001, windows=False)
        self.assertEqual(m.call_count, 1)

    def test_strip_bom_and_split_lines(self):
        self.assertEqual(P.strip_bom("\ufeff# title\r\n"), ("# title\r\n", True))
        self.assertEqual(P.strip_bom("# title\n"), ("# title\n", False))
        self.assertEqual(P.split_lines("a\r\nb\nc\r"), ["a", "b", "c", ""])

    def test_windows_permission_helpers_skip_chmod_and_fchmod(self):
        target_dir = os.path.join(self.tmp, "priv")
        target_file = os.path.join(target_dir, "s.jsonl")
        with mock.patch.object(P, "is_windows", return_value=True):
            with mock.patch.object(os, "chmod") as m_chmod:
                P.ensure_private_dir(target_dir)
                P.set_posix_mode(target_dir, 0o600)
                fd = P.open_private_append(target_file)
                try:
                    os.write(fd, b"hello\n")
                finally:
                    os.close(fd)
                self.assertEqual(m_chmod.call_count, 0)
        with open(target_file, "rb") as f:
            self.assertEqual(f.read(), b"hello\n")

    def test_file_lock_mutual_exclusion_and_timeout(self):
        import subprocess
        import sys

        lock_path = os.path.join(self.tmp, "shared.lock")
        holder_code = (
            "import sys\n"
            "sys.path.insert(0, {!r})\n"
            "from fukagiri_lib import platform_util as P\n"
            "with P.file_lock({!r}, timeout=5.0):\n"
            "    sys.stdout.write('LOCKED\\n')\n"
            "    sys.stdout.flush()\n"
            "    sys.stdin.readline()\n"
        ).format(HOOK_DIR, lock_path)

        proc = subprocess.Popen(
            [sys.executable, "-c", holder_code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = proc.stdout.readline().strip()
            if ready != "LOCKED":
                self.fail("holder did not acquire lock: {!r} stderr={!r}".format(ready, proc.stderr.read()))
            with self.assertRaises(TimeoutError):
                with P.file_lock(lock_path, timeout=0.08, poll_interval=0.01):
                    pass
        finally:
            try:
                proc.stdin.write("release\n")
                proc.stdin.flush()
            except OSError:
                pass
            proc.communicate(timeout=5)
        self.assertEqual(proc.returncode, 0)

        # 解放後は即座に取得できる
        with P.file_lock(lock_path, timeout=1.0):
            pass

    def test_file_lock_windows_msvcrt_retry_and_unlock(self):
        lock_path = os.path.join(self.tmp, "win.lock")
        calls = []

        class FakeMsvcrt(object):
            LK_NBLCK = 2
            LK_UNLCK = 0

            @staticmethod
            def locking(fd, mode, nbytes):
                calls.append((mode, nbytes))
                if mode == FakeMsvcrt.LK_NBLCK and len(calls) < 3:
                    raise PermissionError("locked")

        with mock.patch.object(P, "is_windows", return_value=True):
            with mock.patch.object(P, "msvcrt", FakeMsvcrt):
                with mock.patch.object(os, "fchmod", side_effect=AssertionError("no fchmod on Windows"),
                                       create=True):
                    with P.file_lock(lock_path, timeout=1.0, poll_interval=0.001):
                        pass

        self.assertEqual(
            calls,
            [
                (FakeMsvcrt.LK_NBLCK, 1),
                (FakeMsvcrt.LK_NBLCK, 1),
                (FakeMsvcrt.LK_NBLCK, 1),
                (FakeMsvcrt.LK_UNLCK, 1),
            ],
        )

    def test_file_lock_windows_msvcrt_timeout(self):
        lock_path = os.path.join(self.tmp, "win-timeout.lock")
        calls = []

        class FakeMsvcrt(object):
            LK_NBLCK = 2
            LK_UNLCK = 0

            @staticmethod
            def locking(fd, mode, nbytes):
                calls.append(mode)
                raise PermissionError("still locked")

        with mock.patch.object(P, "is_windows", return_value=True):
            with mock.patch.object(P, "msvcrt", FakeMsvcrt):
                with self.assertRaises(TimeoutError):
                    with P.file_lock(lock_path, timeout=0.05, poll_interval=0.01):
                        pass

        self.assertGreaterEqual(len(calls), 1)
        self.assertNotIn(FakeMsvcrt.LK_UNLCK, calls)

