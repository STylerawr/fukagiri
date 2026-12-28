"""設定ファイルの読み込み。欠けた項目と不正な値には初期値を使い、警告を返す。"""

import copy
import json
import os

DEFAULTS = {
    "mode": "detect",
    "target_dirs": ["docs/reports", "docs/plans"],
    "max_chars": 80,
    "trailing_spaces": True,
    "model": "haiku",
    "timeout_sec": 60,
    "log_retention_days": 7,
}


def _positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _valid(key, value):
    if key == "mode":
        return value in ("detect", "fix")
    if key == "target_dirs":
        return (isinstance(value, list) and len(value) > 0
                and all(isinstance(v, str) and v.strip() for v in value))
    if key in ("max_chars", "timeout_sec", "log_retention_days"):
        return _positive_int(value)
    if key == "trailing_spaces":
        return isinstance(value, bool)
    if key == "model":
        return isinstance(value, str) and bool(value.strip())
    return False


def config_path(project_dir, env):
    path = env.get("FUKAGIRI_CONFIG")
    if path:
        return path
    return os.path.join(project_dir, ".claude", "fukagiri.json")


def load_config(project_dir, env):
    """(設定, 警告の一覧) を返す。例外は出さない。"""
    cfg = copy.deepcopy(DEFAULTS)
    warnings = []
    path = config_path(project_dir, env)
    if not os.path.exists(path):
        return cfg, warnings
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        warnings.append("設定ファイルを読めないため初期値を使います({}: {})".format(
            os.path.basename(path), type(e).__name__))
        return cfg, warnings
    if not isinstance(data, dict):
        warnings.append("設定ファイルがオブジェクトでないため初期値を使います")
        return cfg, warnings
    for key, value in data.items():
        if key not in DEFAULTS:
            warnings.append("未知の設定項目 {} を無視します".format(key))
            continue
        if _valid(key, value):
            cfg[key] = value
        else:
            warnings.append("設定 {} の値が不正なため初期値を使います".format(key))
    return cfg, warnings
