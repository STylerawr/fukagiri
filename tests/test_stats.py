import json
import os
import stat
import subprocess
import sys

from helpers import ENTRY, HookTestCase
from fukagiri_lib import store

BAD = "一。二。\n"
OK = "一。\n"


class StatsTest(HookTestCase):
    def stats_out(self):
        proc = subprocess.run([sys.executable, ENTRY, "stats"], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env=self.env)
        self.assertEqual(proc.returncode, 0)
        return proc.stdout.decode("utf-8")

    def test_us4_s1_ratio_and_counts(self):
        for n in range(10):
            self.prompt_id = "p%d" % n
            self.write_with_record("docs/reports/r%d.md" % n, BAD if n < 3 else OK)
            self.check()
        out = self.stats_out()
        self.assertIn("検査した文書: 10件", out)
        self.assertIn("違反があった文書: 3件(30.0%)", out)
        self.assertIn("改行: 3件", out)

    def test_us4_s2_no_data(self):
        out = self.stats_out()
        self.assertIn("まだ検査した文書がありません", out)

    def test_stats_has_no_text_or_paths(self):
        self.write_with_record("docs/reports/secret-name.md", "秘密の本文。続き。\n")
        self.check()
        path = os.path.join(self.home, "stats.json")
        with open(path, encoding="utf-8") as f:
            raw = f.read()
        self.assertNotIn("秘密", raw)
        self.assertNotIn("secret-name", raw)
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
        data = json.loads(raw)
        self.assertEqual(data["docs_checked"], 1)

    def test_broken_stats_file(self):
        os.makedirs(self.home)
        with open(os.path.join(self.home, "stats.json"), "w") as f:
            f.write("{bad")
        self.write_with_record("docs/reports/a.md", BAD)
        self.check()
        self.assertIn("検査した文書: 1件", self.stats_out())

    def test_blocks_and_fixes_counted(self):
        self.write_config({"mode": "fix"})
        self.write_with_record("docs/reports/a.md", "# 調査\n\n## 確認方法\n\n```bash\nls nothing\n```\n一。二。\n")
        out = self.check()
        self.assertEqual(out["decision"], "block")
        # 整形と文書の集計は、ターンを閉じる Stop で行う
        self.check(stop_hook_active=True)
        text = self.stats_out()
        self.assertIn("検査した文書: 1件", text)
        self.assertIn("差し戻し: 1回", text)
        self.assertIn("改行の修正: 1件", text)

    def test_concurrent_multiprocess_stats_update(self):
        from helpers import HOOK_DIR
        from fukagiri_lib import stats

        workers = 6
        per_worker = 5
        worker_code = (
            "import os, sys\n"
            "sys.path.insert(0, {!r})\n"
            "from types import SimpleNamespace\n"
            "from fukagiri_lib import store, stats\n"
            "n = int(sys.argv[1])\n"
            "st = store.Store(os.environ)\n"
            "res = SimpleNamespace(docs_checked=1, docs_with_violations=0, blocks=0, "
            "violations={{}}, fixes_applied={{}}, fixes_rejected={{}})\n"
            "for _ in range(n):\n"
            "    stats.update(st, res)\n"
        ).format(HOOK_DIR)

        procs = [
            subprocess.Popen(
                [sys.executable, "-c", worker_code, str(per_worker)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=self.env,
            )
            for _ in range(workers)
        ]
        results = []
        for proc in procs:
            _, err = proc.communicate(timeout=30)
            results.append((proc.returncode, err.decode("utf-8", errors="replace")))
        for code, err in results:
            self.assertEqual(code, 0, err)

        st = store.Store(self.env)
        data = stats.load(st)
        self.assertEqual(data["docs_checked"], workers * per_worker)
        self.assertTrue(os.path.exists(os.path.join(self.home, "stats.json.lock")))

