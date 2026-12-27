"""テストの補助。一時的な FUKAGIRI_HOME とプロジェクトを作り、hook を動かす。"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK_DIR = os.path.join(ROOT, "hook")
ENTRY = os.path.join(HOOK_DIR, "fukagiri.py")
FIXTURES = os.path.join(ROOT, "tests", "fixtures")

if HOOK_DIR not in sys.path:
    sys.path.insert(0, HOOK_DIR)


class HookTestCase(unittest.TestCase):
    """一時ディレクトリに home とプロジェクトを用意するテストの基底。"""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="fukagiri-test-")
        self.home = os.path.join(self.tmp, "home")
        self.project = os.path.join(self.tmp, "project")
        os.makedirs(os.path.join(self.project, "docs", "reports"))
        os.makedirs(os.path.join(self.project, "docs", "plans"))
        os.makedirs(os.path.join(self.project, ".claude"))
        self.env = dict(os.environ)
        for key in list(self.env):
            if key.startswith("FUKAGIRI_"):
                del self.env[key]
        self.env["FUKAGIRI_HOME"] = self.home
        self.env["CLAUDE_PROJECT_DIR"] = self.project
        self.session_id = "sess-1"
        self.prompt_id = "prompt-1"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # --- 準備 ---------------------------------------------------------------

    def write_config(self, data):
        path = os.path.join(self.project, ".claude", "fukagiri.json")
        with open(path, "w", encoding="utf-8") as f:
            if isinstance(data, str):
                f.write(data)
            else:
                json.dump(data, f)
        return path

    def doc_path(self, rel):
        return os.path.normpath(os.path.join(self.project, rel))

    def write_doc(self, rel, text):
        path = self.doc_path(rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return path

    def read_doc(self, rel):
        with open(self.doc_path(rel), encoding="utf-8") as f:
            return f.read()

    # --- hook の入力 -----------------------------------------------------------

    def base_input(self, event):
        data = {
            "session_id": self.session_id,
            "transcript_path": os.path.join(self.tmp, "t.jsonl"),
            "cwd": self.project,
            "permission_mode": "default",
            "hook_event_name": event,
        }
        if self.prompt_id is not None:
            data["prompt_id"] = self.prompt_id
        return data

    def tool_event(self, tool, tool_input, ok=True, cwd=None, error="Exit code 1"):
        data = self.base_input("PostToolUse" if ok else "PostToolUseFailure")
        data["tool_name"] = tool
        data["tool_input"] = tool_input
        data["tool_use_id"] = "toolu_x"
        if cwd is not None:
            data["cwd"] = cwd
        if ok:
            data["tool_response"] = {}
        else:
            data["error"] = error
            data["is_interrupt"] = False
        return data

    def stop_event(self, stop_hook_active=False):
        data = self.base_input("Stop")
        data["stop_hook_active"] = stop_hook_active
        data["last_assistant_message"] = "done"
        data["background_tasks"] = []
        data["session_crons"] = []
        return data

    # --- 実行 -------------------------------------------------------------------

    def run_hook(self, sub, payload, extra_env=None, raw=None):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        stdin = raw if raw is not None else json.dumps(payload)
        proc = subprocess.run(
            [sys.executable, ENTRY, sub],
            input=stdin.encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd=self.project,
            timeout=120,
        )
        out = proc.stdout.decode("utf-8")
        err = proc.stderr.decode("utf-8")
        parsed = None
        if out.strip():
            parsed = json.loads(out)
        return proc.returncode, parsed, err

    def record(self, tool, tool_input, ok=True, cwd=None):
        code, out, err = self.run_hook("record", self.tool_event(tool, tool_input, ok, cwd))
        self.assertEqual(code, 0, err)
        return out

    def write_with_record(self, rel, text):
        path = self.write_doc(rel, text)
        self.record("Write", {"file_path": path, "content": text})
        return path

    def check(self, stop_hook_active=False, extra_env=None):
        code, out, err = self.run_hook("check", self.stop_event(stop_hook_active), extra_env)
        self.assertEqual(code, 0, err)
        return out or {}


def fake_claude(tmp, script_body):
    """偽の claude を作る。script_body は Python のコード。標準入力にプロンプトが来る。"""
    py_path = os.path.join(tmp, "fake_claude.py")
    with open(py_path, "w", encoding="utf-8", newline="\n") as f:
        if os.name != "nt":
            f.write("#!" + sys.executable + "\n")
        f.write("import sys, os, json\n")
        f.write("for _s in (sys.stdin, sys.stdout, sys.stderr):\n")
        f.write("    if hasattr(_s, 'reconfigure'):\n")
        f.write("        _s.reconfigure(encoding='utf-8', errors='replace')\n")
        f.write(script_body)
    if os.name == "nt":
        cmd_path = os.path.join(tmp, "fake_claude.cmd")
        with open(cmd_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write("@echo off\r\n")
            f.write('"{}" "{}" %*\r\n'.format(sys.executable, py_path))
        return cmd_path
    os.chmod(py_path, 0o755)
    return py_path
