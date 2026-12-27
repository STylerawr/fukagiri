from helpers import HookTestCase

REPORT_OK = """# 調査: legacyLogin

`legacyLogin` は使われていない[確認1]。

## 確認方法

**[確認1] 参照箇所**

```bash
grep -rn legacyLogin src
```

- 結果: 0件
"""

REPORT_EXTRA = REPORT_OK.replace("grep -rn legacyLogin src", "grep -rn legacyLogin src\ngrep -rn foo tests")

REPORT_NO_SECTION = "# 調査\n\n`legacyLogin` は使われていない。\n"


class BlockTest(HookTestCase):
    def setUp(self):
        super().setUp()
        self.write_config({"mode": "fix"})

    def test_us2_s1_all_executed(self):
        self.record("Bash", {"command": "grep -rn legacyLogin src"})
        self.write_with_record("docs/reports/r.md", REPORT_OK)
        self.assertNotIn("decision", self.check())

    def test_us2_s1_and_segment(self):
        self.record("Bash", {"command": "cd /x && grep -rn legacyLogin src"})
        self.write_with_record("docs/reports/r.md", REPORT_OK)
        self.assertNotIn("decision", self.check())

    def test_us2_s2_missing_command_blocks(self):
        self.record("Bash", {"command": "grep -rn legacyLogin src"})
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        out = self.check()
        self.assertEqual(out["decision"], "block")
        self.assertIn("grep -rn foo tests", out["reason"])
        self.assertIn("docs/reports/r.md", out["reason"])

    def test_us2_s3_failed_command_counts(self):
        self.record("Bash", {"command": "grep -rn legacyLogin src"}, ok=False)
        self.write_with_record("docs/reports/r.md", REPORT_OK)
        self.assertNotIn("decision", self.check())

    def test_us2_s4_research_turn_without_section_blocks(self):
        self.record("Grep", {"pattern": "legacyLogin"})
        self.write_with_record("docs/reports/r.md", REPORT_NO_SECTION)
        out = self.check()
        self.assertEqual(out["decision"], "block")
        self.assertIn("確認方法", out["reason"])

    def test_research_tools(self):
        for tool, ti in [("Bash", {"command": "ls"}), ("Glob", {"pattern": "*"}),
                         ("Read", {"file_path": "/x"})]:
            self.prompt_id = "p-" + tool
            self.record(tool, ti)
            self.write_with_record("docs/reports/r.md", REPORT_NO_SECTION)
            self.assertEqual(self.check().get("decision"), "block", tool)

    def test_us2_s5_no_research_no_section_ok(self):
        self.write_with_record("docs/reports/r.md", REPORT_NO_SECTION)
        self.assertNotIn("decision", self.check())

    def test_us2_s6_second_stop_in_same_turn_warns_only(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        out = self.check(stop_hook_active=True)
        self.assertNotIn("decision", out)
        self.assertIn("grep -rn foo tests", out["systemMessage"])

    def test_us2_s6_even_after_more_tools(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        self.record("Read", {"file_path": self.doc_path("docs/reports/r.md")})
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertNotIn("decision", self.check(stop_hook_active=False))

    def test_us2_s7_next_turn_blocks_again(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        self.check(stop_hook_active=True)
        self.prompt_id = "prompt-2"
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")

    def test_interrupted_turn_does_not_eat_next_block(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        # 利用者が中断し、Stop が来ないまま次の入力になった
        self.prompt_id = "prompt-2"
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")

    def test_us2_s9_pipe_part_blocks(self):
        self.record("Bash", {"command": "grep -rn legacyLogin src | wc -l"})
        self.write_with_record("docs/reports/r.md", REPORT_OK)
        self.assertEqual(self.check()["decision"], "block")

    def test_detect_mode_never_blocks(self):
        self.write_config({"mode": "detect"})
        self.record("Grep", {"pattern": "x"})
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        out = self.check()
        self.assertNotIn("decision", out)
        self.assertIn("照合できないコマンド", out["systemMessage"])

    def test_previous_turn_commands_do_not_count(self):
        self.record("Bash", {"command": "grep -rn legacyLogin src"})
        self.check()
        self.prompt_id = "prompt-2"
        self.write_with_record("docs/reports/r.md", REPORT_OK)
        self.assertEqual(self.check()["decision"], "block")

    def test_secret_in_reason_is_masked(self):
        rep = REPORT_OK.replace("grep -rn legacyLogin src", "curl -H 'Authorization: Bearer SECRETVALUE1' x")
        self.write_with_record("docs/reports/r.md", rep)
        out = self.check()
        self.assertNotIn("SECRETVALUE1", out["reason"])

    def test_powershell_is_research_turn_and_verifies_commands(self):
        self.record("PowerShell", {"command": "Get-ChildItem C:\\src"})
        self.write_with_record("docs/reports/r.md", REPORT_NO_SECTION)
        self.assertEqual(self.check().get("decision"), "block")

        self.prompt_id = "prompt-ps-ok"
        ps_doc = "# 調査\n\n確認した[確認1]。\n\n## 確認方法\n\n```powershell\nGet-ChildItem C:\\src\n```\n"
        self.record("PowerShell", {"command": "cd C:\\repo; Get-ChildItem C:\\src"})
        self.write_with_record("docs/reports/r2.md", ps_doc)
        self.assertNotIn("decision", self.check())

        self.prompt_id = "prompt-ps-miss"
        self.write_with_record("docs/reports/r3.md", ps_doc)
        self.assertEqual(self.check().get("decision"), "block")

