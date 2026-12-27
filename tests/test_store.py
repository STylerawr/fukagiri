import json
import os
import stat
import time
import unittest

from helpers import HookTestCase
from fukagiri_lib import store


class StoreTest(HookTestCase):
    def setUp(self):
        super().setUp()
        self.st = store.Store(self.env)

    def test_append_and_read_with_permissions(self):
        self.st.append("s1", {"kind": "exec", "tool": "Bash"})
        self.st.append("s1", {"kind": "exec", "tool": "Grep"})
        recs = self.st.read("s1")
        self.assertEqual([r["tool"] for r in recs], ["Bash", "Grep"])
        path = self.st.session_path("s1")
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(self.home).st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(os.stat(os.path.dirname(path)).st_mode), 0o700)

    def test_broken_lines_are_skipped(self):
        self.st.append("s1", {"kind": "exec", "tool": "Bash"})
        with open(self.st.session_path("s1"), "a", encoding="utf-8") as f:
            f.write("{broken\n")
        self.st.append("s1", {"kind": "exec", "tool": "Read"})
        self.assertEqual(len(self.st.read("s1")), 2)

    def test_session_id_is_sanitized(self):
        path = self.st.session_path("../../etc/passwd")
        self.assertTrue(os.path.realpath(path).startswith(os.path.realpath(self.home)))

    def test_turn_seq_and_blocks(self):
        self.assertEqual(self.st.current_turn_seq("s1"), 0)
        self.st.append("s1", {"kind": "turn", "turn_seq": 0, "blocks": 1, "closed": False,
                              "prompt_id": "p1"})
        self.assertEqual(self.st.current_turn_seq("s1"), 0)
        self.assertEqual(self.st.blocks_in_turn("s1", 0, "p1"), 1)
        self.assertEqual(self.st.blocks_in_turn("s1", 0, "p2"), 0)
        self.st.append("s1", {"kind": "turn", "turn_seq": 0, "blocks": 0, "closed": True,
                              "prompt_id": "p1"})
        self.assertEqual(self.st.current_turn_seq("s1"), 1)
        self.assertEqual(self.st.blocks_in_turn("s1", 1, "p1"), 0)

    def test_turn_records_filter(self):
        self.st.append("s1", {"kind": "exec", "turn_seq": 0, "prompt_id": "p0", "tool": "A"})
        self.st.append("s1", {"kind": "turn", "turn_seq": 0, "blocks": 0, "closed": True})
        self.st.append("s1", {"kind": "exec", "turn_seq": 1, "prompt_id": "p0", "tool": "B"})
        self.st.append("s1", {"kind": "exec", "turn_seq": 1, "prompt_id": "p1", "tool": "C"})
        self.st.append("s1", {"kind": "exec", "turn_seq": 1, "prompt_id": None, "tool": "D"})
        recs = self.st.turn_records("s1", "p1", strict_prompt=True)
        self.assertEqual([r["tool"] for r in recs], ["C", "D"])
        recs = self.st.turn_records("s1", "p1", strict_prompt=False)
        self.assertEqual([r["tool"] for r in recs], ["B", "C", "D"])

    def test_retention(self):
        self.st.append("old", {"kind": "exec"})
        self.st.append("new", {"kind": "exec"})
        old = time.time() - 8 * 86400
        os.utime(self.st.session_path("old"), (old, old))
        removed = self.st.cleanup(7)
        self.assertEqual(removed, 1)
        self.assertFalse(os.path.exists(self.st.session_path("old")))
        self.assertTrue(os.path.exists(self.st.session_path("new")))

    @unittest.skipIf(os.name == "nt", "POSIX permissions only")
    def test_existing_loose_permissions_are_tightened(self):
        os.makedirs(os.path.join(self.home, "sessions"))
        os.chmod(self.home, 0o755)
        path = self.st.session_path("s1")
        with open(path, "w") as f:
            f.write(json.dumps({"kind": "exec"}) + "\n")
        os.chmod(path, 0o644)
        self.st.append("s1", {"kind": "exec"})
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(self.home).st_mode), 0o700)

    def test_windows_reserved_session_id_is_sanitized(self):
        path = self.st.session_path("CON")
        self.assertEqual(os.path.basename(path), "_CON.jsonl")
        path2 = self.st.session_path("nul.")
        self.assertEqual(os.path.basename(path2), "_nul.jsonl")

    def test_append_works_without_fchmod_on_windows(self):
        from unittest import mock
        from fukagiri_lib import platform_util
        with mock.patch.object(platform_util, "is_windows", return_value=True):
            with mock.patch.object(os, "fchmod", side_effect=AssertionError("fchmod must not run on Windows"),
                                   create=True):
                self.st.append("win-1", {"kind": "exec", "tool": "Bash"})
        recs = self.st.read("win-1")
        self.assertEqual(len(recs), 1)

