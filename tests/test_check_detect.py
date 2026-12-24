import json
import os

from helpers import HookTestCase

BAD = "結論は出た。理由は二つある。\n" + "あ" * 85 + "。\n"


class DetectTest(HookTestCase):
    def test_us1_s1_s2_newline_and_length_warn_without_change(self):
        self.write_with_record("docs/reports/2026-12-22-a.md", BAD)
        out = self.check()
        self.assertNotIn("decision", out)
        msg = out["systemMessage"]
        self.assertIn("docs/reports/2026-12-22-a.md", msg)
        self.assertIn("改行", msg)
        self.assertIn("文字数", msg)
        self.assertEqual(self.read_doc("docs/reports/2026-12-22-a.md"), BAD)

    def test_us1_s2_no_ai_in_detect(self):
        marker = os.path.join(self.tmp, "called")
        fake = os.path.join(self.tmp, "fake.sh")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\ntouch '%s'\n" % marker)
        os.chmod(fake, 0o755)
        self.write_with_record("docs/reports/a.md", BAD)
        self.check(extra_env={"FUKAGIRI_CLAUDE_BIN": fake})
        self.assertFalse(os.path.exists(marker))

    def test_us1_s3_outside_target(self):
        self.write_with_record("notes/a.md", BAD)
        self.write_with_record("docs/reports/a.txt", BAD)
        self.assertEqual(self.check(), {})

    def test_us1_s4_not_written_this_turn(self):
        self.write_doc("docs/reports/old.md", BAD)
        self.record("Read", {"file_path": self.doc_path("docs/reports/old.md")})
        self.assertEqual(self.check(), {})

    def test_previous_turn_file_not_checked(self):
        self.write_with_record("docs/reports/a.md", "よい文。\n")
        self.check()
        self.prompt_id = "prompt-2"
        self.write_doc("docs/reports/a.md", BAD)
        self.assertEqual(self.check(), {})

    def test_plans_dir_and_edit(self):
        path = self.write_doc("docs/plans/p.md", BAD)
        self.record("Edit", {"file_path": path, "old_string": "a", "new_string": "b"})
        self.assertIn("docs/plans/p.md", self.check()["systemMessage"])

    def test_deleted_or_binary_file(self):
        path = self.write_with_record("docs/reports/gone.md", BAD)
        os.remove(path)
        bad = self.doc_path("docs/reports/bin.md")
        with open(bad, "wb") as f:
            f.write(b"\xff\xfe\x00bad")
        self.record("Write", {"file_path": bad})
        out = self.check()
        self.assertNotIn("decision", out)

    def test_config_warning_is_shown(self):
        self.write_config("{broken")
        self.write_with_record("docs/reports/a.md", BAD)
        msg = self.check()["systemMessage"]
        self.assertIn("設定ファイル", msg)


class DeletedDocTest(HookTestCase):
    def test_deleted_doc_warns(self):
        path = self.write_with_record("docs/reports/gone.md", "一。\n")
        os.remove(path)
        msg = self.check()["systemMessage"]
        self.assertIn("docs/reports/gone.md", msg)
        self.assertIn("見つからない", msg)


class DetectTrailingSpacesTest(HookTestCase):
    """句点の後で改行していても、行末の半角スペース2つがないと GitHub では1行につながる。"""

    REL = "docs/reports/a.md"
    SOFT = "一。\n二。\n三。\n"

    def stats(self):
        with open(os.path.join(self.home, "stats.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_us1_s5_missing_trailing_spaces_warn_without_change(self):
        self.write_with_record(self.REL, self.SOFT)
        out = self.check()
        self.assertNotIn("decision", out)
        self.assertIn("docs/reports/a.md に違反2件(行末スペース2)", out["systemMessage"])
        self.assertIn("- docs/reports/a.md:1 行末スペース: ", out["systemMessage"])
        self.assertIn("(1、2行目)", out["systemMessage"])
        self.assertEqual(self.read_doc(self.REL), self.SOFT)

    def test_counted_as_violation_not_as_fix(self):
        self.write_with_record(self.REL, self.SOFT)
        self.check()
        st = self.stats()
        self.assertEqual(st["docs_with_violations"], 1)
        self.assertEqual(st["violations"], {"trailing_spaces": 2})
        self.assertEqual(st["fixes_applied"], {})

    def test_no_warning_when_breaks_are_visible(self):
        self.write_with_record(self.REL, "一。  \n二。\n\n三。\n")
        self.assertEqual(self.check(), {})

    def test_no_warning_when_disabled_by_config(self):
        self.write_config({"trailing_spaces": False})
        self.write_with_record(self.REL, self.SOFT)
        self.assertEqual(self.check(), {})

    def test_many_lines_do_not_hide_other_violations(self):
        self.write_with_record(self.REL, "一。\n" * 15 + "二。三。\n")
        msg = self.check()["systemMessage"]
        self.assertIn("改行1、行末スペース15", msg)
        self.assertIn("- docs/reports/a.md:16 改行: 三。", msg)
        self.assertIn("ほか5行", msg)
        self.assertEqual(msg.count("- docs/reports/a.md:"), 2)

    def test_fix_mode_leaves_no_warning_after_adding_spaces(self):
        self.write_config({"mode": "fix"})
        self.write_with_record(self.REL, self.SOFT)
        msg = self.check()["systemMessage"]
        self.assertIn("2か所足しました", msg)
        self.assertNotIn("違反", msg)
        self.assertEqual(self.stats()["violations"], {})
        self.assertEqual(self.stats()["fixes_applied"], {"trailing_spaces": 2})
