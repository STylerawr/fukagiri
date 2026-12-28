"""セッションごとの記録(JSON Lines)とターンの状態。POSIX では権限 700/600。"""

import json
import os
import time

from . import platform_util


def default_home(env):
    home = env.get("FUKAGIRI_HOME")
    if home:
        return home
    return os.path.join(os.path.expanduser("~"), ".claude", "fukagiri")


def _ensure_dir(path):
    platform_util.ensure_private_dir(path)


class Store(object):
    def __init__(self, env):
        self.home = default_home(env)
        self.sessions_dir = os.path.join(self.home, "sessions")

    def ensure(self):
        _ensure_dir(self.home)
        _ensure_dir(self.sessions_dir)

    def session_path(self, session_id):
        safe = platform_util.sanitize_filename(session_id)
        return os.path.join(self.sessions_dir, safe + ".jsonl")

    def append(self, session_id, obj):
        self.ensure()
        path = self.session_path(session_id)
        payload = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        with platform_util.file_lock(path + ".lock"):
            fd = platform_util.open_private_append(path)
            try:
                view = memoryview(payload)
                while view:
                    written = os.write(fd, view)
                    view = view[written:]
            finally:
                os.close(fd)

    def read(self, session_id):
        path = self.session_path(session_id)
        records = []
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(obj, dict):
                        records.append(obj)
        except OSError:
            pass
        return records

    # --- ターン -----------------------------------------------------------------

    @staticmethod
    def _closed_count(records):
        return sum(1 for r in records if r.get("kind") == "turn" and r.get("closed"))

    def current_turn_seq(self, session_id, records=None):
        if records is None:
            records = self.read(session_id)
        return self._closed_count(records)

    def blocks_in_turn(self, session_id, turn_seq, prompt_id, records=None):
        if records is None:
            records = self.read(session_id)
        total = 0
        for r in records:
            if r.get("kind") != "turn" or r.get("turn_seq") != turn_seq:
                continue
            rp = r.get("prompt_id")
            if prompt_id and rp and rp != prompt_id:
                continue
            total += int(r.get("blocks") or 0)
        return total

    def turn_records(self, session_id, prompt_id, strict_prompt=True, records=None):
        """現在のターンの実行記録。strict_prompt なら prompt_id が違う記録を除く。"""
        if records is None:
            records = self.read(session_id)
        seq = self._closed_count(records)
        out = []
        for r in records:
            if r.get("kind") != "exec" or r.get("turn_seq") != seq:
                continue
            rp = r.get("prompt_id")
            if strict_prompt and prompt_id and rp and rp != prompt_id:
                continue
            out.append(r)
        return out

    # --- 保持期間 -----------------------------------------------------------------

    def cleanup(self, days, now=None):
        now = time.time() if now is None else now
        limit = now - days * 86400
        removed = 0
        try:
            names = os.listdir(self.sessions_dir)
        except OSError:
            return 0
        for name in names:
            if not name.endswith(".jsonl"):
                continue
            path = os.path.join(self.sessions_dir, name)
            try:
                if os.stat(path).st_mtime < limit:
                    os.remove(path)
                    removed += 1
                    try:
                        os.remove(path + ".lock")
                    except OSError:
                        pass
            except OSError:
                continue
        return removed
