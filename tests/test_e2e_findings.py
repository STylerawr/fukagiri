"""実機確認(2026-12-23)で見つかった問題の再現テスト。"""

import json
import os

from helpers import HookTestCase, fake_claude

REPORT_EXTRA = """# 調査

一。二。

## 確認方法

```bash
grep -rn foo tests
```
"""

LONG = ("認証の処理は 3 個の画面から呼ばれており、画面ごとに担当者が分かれているので、"
        "変更の連絡を 12 名の担当者へ送り、返事を 5 日のうちに集めてから共有する計画である。")


class FindingsTest(HookTestCase):
    def setUp(self):
        super().setUp()
        self.write_config({"mode": "fix"})

    def stats(self):
        with open(os.path.join(self.home, "stats.json"), encoding="utf-8") as f:
            return json.load(f)

    # 問題1: 行末スペースだけの修正も通知し、集計に残す
    def test_trailing_space_only_fix_is_reported(self):
        self.write_with_record("docs/reports/a.md", "一。\n二。\n")
        out = self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。  \n二。\n")
        self.assertIn("行末", out["systemMessage"])
        self.assertEqual(self.stats()["fixes_applied"].get("trailing_spaces"), 1)

    def test_trailing_spaces_counted_with_newline_split(self):
        self.write_with_record("docs/reports/a.md", "一。二。\n三。\n")
        out = self.check()
        self.assertEqual(self.read_doc("docs/reports/a.md"), "一。  \n二。  \n三。\n")
        self.assertIn("改行を1か所", out["systemMessage"])
        self.assertIn("行末", out["systemMessage"])

    # 問題4: 差し戻す Stop では整形を書き込まない
    def test_blocking_stop_does_not_write_formatting(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        out = self.check()
        self.assertEqual(out["decision"], "block")
        self.assertEqual(self.read_doc("docs/reports/r.md"), REPORT_EXTRA)
        self.assertIn("ターンの終わり", out["systemMessage"])
        # ターンを閉じる Stop で整形する
        self.check(stop_hook_active=True)
        self.assertIn("一。  \n二。\n", self.read_doc("docs/reports/r.md"))

    def test_blocking_stop_does_not_call_ai(self):
        marker = os.path.join(self.tmp, "called")
        body = "with open(%r, 'w') as _f:\n    _f.write('x')\nprint('{}')\n" % marker
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA + LONG + "\n")
        out = self.check(extra_env={"FUKAGIRI_CLAUDE_BIN": fake_claude(self.tmp, body)})
        self.assertEqual(out["decision"], "block")
        self.assertFalse(os.path.exists(marker))

    # 問題3: 差し戻しの後の Stop で二重に数えない
    def test_doc_counted_once_per_turn(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        self.check(stop_hook_active=True)
        st = self.stats()
        self.assertEqual(st["docs_checked"], 1)
        self.assertEqual(st["docs_with_violations"], 1)
        self.assertEqual(st["blocks"], 1)

    def test_blocked_then_fixed_counts_final_state(self):
        self.write_with_record("docs/reports/r.md", REPORT_EXTRA)
        self.assertEqual(self.check()["decision"], "block")
        self.record("Bash", {"command": "grep -rn foo tests"})
        self.check(stop_hook_active=True)
        st = self.stats()
        self.assertEqual(st["docs_checked"], 1)
        self.assertEqual(st["blocks"], 1)
        self.assertEqual(st["violations"].get("unverified_command", 0), 0)
