"""件数だけの集計。本文、コマンド、パスは持たない。"""

import json
import os
import tempfile

from . import platform_util
from .checks import RULE_LABELS

FIX_KEYS = ("newline", "length", "trailing_spaces")

EMPTY = {
    "version": 1,
    "docs_checked": 0,
    "docs_with_violations": 0,
    "violations": {},
    "blocks": 0,
    "fixes_applied": {},
    "fixes_rejected": {},
}


def _path(st):
    return os.path.join(st.home, "stats.json")


def load(st):
    data = json.loads(json.dumps(EMPTY))
    try:
        with open(_path(st), encoding="utf-8-sig") as f:
            loaded = json.load(f)
    except (OSError, ValueError):
        return data
    if not isinstance(loaded, dict):
        return data
    for key in ("docs_checked", "docs_with_violations", "blocks"):
        if isinstance(loaded.get(key), int):
            data[key] = loaded[key]
    for key in ("violations", "fixes_applied", "fixes_rejected"):
        val = loaded.get(key)
        if isinstance(val, dict):
            data[key] = {k: v for k, v in val.items()
                         if (k in RULE_LABELS or k in FIX_KEYS) and isinstance(v, int)}
    return data


def _add(d, other):
    for k, v in other.items():
        if k in RULE_LABELS or k in FIX_KEYS:
            d[k] = d.get(k, 0) + int(v)


def update(st, result):
    st.ensure()
    path = _path(st)
    with platform_util.file_lock(path + ".lock"):
        data = load(st)
        data["docs_checked"] += result.docs_checked
        data["docs_with_violations"] += result.docs_with_violations
        data["blocks"] += result.blocks
        _add(data["violations"], result.violations)
        _add(data["fixes_applied"], result.fixes_applied)
        _add(data["fixes_rejected"], result.fixes_rejected)
        fd, tmp = tempfile.mkstemp(prefix=".stats-", dir=st.home)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            platform_util.set_posix_mode(tmp, 0o600)
            platform_util.atomic_replace(tmp, path)
        except Exception:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            raise


def render(data):
    if not data["docs_checked"]:
        return "まだ検査した文書がありません。\n"
    ratio = 100.0 * data["docs_with_violations"] / data["docs_checked"]
    lines = [
        "検査した文書: {}件".format(data["docs_checked"]),
        "違反があった文書: {}件({:.1f}%)".format(data["docs_with_violations"], ratio),
        "規則ごとの違反:",
    ]
    for key, label in RULE_LABELS.items():
        lines.append("  {}: {}件".format(label, data["violations"].get(key, 0)))
    lines.append("差し戻し: {}回".format(data["blocks"]))
    if data["fixes_applied"] or data["fixes_rejected"]:
        lines.append("改行の修正: {}件".format(data["fixes_applied"].get("newline", 0)))
        lines.append("行末スペースの追加: {}件".format(data["fixes_applied"].get("trailing_spaces", 0)))
        lines.append("文の分割: {}件(捨てた分割 {}件)".format(
            data["fixes_applied"].get("length", 0), data["fixes_rejected"].get("length", 0)))
    return "\n".join(lines) + "\n"
