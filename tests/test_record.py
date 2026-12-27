import json
import os

from helpers import HookTestCase
from fukagiri_lib import store


class RecordTest(HookTestCase):
    def records(self):
        return [r for r in store.Store(self.env).read(self.session_id) if r.get("kind") == "exec"]

    def test_us1_records_six_tools(self):
        p_a = os.path.join(self.tmp, "x", "a.py")
        p_b = os.path.join(self.tmp, "x", "b.md")
        p_c = os.path.join(self.tmp, "x", "c.md")
        self.record("Bash", {"command": "grep -rn foo src"})
        self.record("Grep", {"pattern": "foo", "path": "src", "glob": "*.py"})
        self.record("Glob", {"pattern": "**/*.md"})
        self.record("Read", {"file_path": p_a})
        self.record("Write", {"file_path": p_b, "content": "c"})
        self.record("Edit", {"file_path": p_c, "old_string": "a", "new_string": "b"})
        self.record("WebFetch", {"url": "https://example.com"})
        recs = self.records()
        self.assertEqual([r["tool"] for r in recs], ["Bash", "Grep", "Glob", "Read", "Write", "Edit"])
        self.assertTrue(all(r["ok"] for r in recs))
        self.assertTrue(all(r["prompt_id"] == "prompt-1" for r in recs))
        self.assertTrue(all(r["turn_seq"] == 0 for r in recs))
        self.assertEqual(recs[0]["command"], "grep -rn foo src")
        self.assertTrue(recs[0]["digests"])
        self.assertEqual(recs[1]["glob"], "*.py")
        self.assertEqual(recs[4]["file_path"], os.path.normpath(p_b))
        self.assertNotIn("content", json.dumps(recs[4]))

    def test_us2_failed_command_is_recorded(self):
        self.record("Bash", {"command": "grep -rn nothing src"}, ok=False)
        recs = self.records()
        self.assertEqual(len(recs), 1)
        self.assertFalse(recs[0]["ok"])

    def test_secret_is_not_written(self):
        self.record("Bash", {"command": "curl -H 'Authorization: Bearer abcdefSECRET' https://x"})
        with open(store.Store(self.env).session_path(self.session_id), encoding="utf-8") as f:
            raw = f.read()
        self.assertNotIn("abcdefSECRET", raw)

    def test_relative_file_path_is_resolved(self):
        self.record("Write", {"file_path": "docs/reports/a.md", "content": "x"})
        recs = self.records()
        self.assertEqual(recs[0]["file_path"], self.doc_path("docs/reports/a.md"))

    def test_agent_id_is_kept(self):
        ev = self.tool_event("Bash", {"command": "ls"})
        ev["agent_id"] = "agent-9"
        ev["agent_type"] = "Explore"
        self.run_hook("record", ev)
        self.assertEqual(self.records()[0]["agent_id"], "agent-9")

    def test_records_powershell_tool(self):
        self.record("PowerShell", {"command": "Get-ChildItem C:\\src\\; git status"})
        self.record("PowerShell", {"command": "Select-String -Path C:\\src\\*.py -Pattern foo"}, ok=False)
        recs = self.records()
        self.assertEqual([r["tool"] for r in recs], ["PowerShell", "PowerShell"])
        self.assertTrue(recs[0]["ok"])
        self.assertFalse(recs[1]["ok"])
        self.assertTrue(recs[0]["digests"])

