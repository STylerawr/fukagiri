"""record / check / stats の処理本体。"""

import hashlib
import json
import os

from . import checks, config, matching, redact, store

TOOLS = ("Bash", "Grep", "Glob", "Read", "Write", "Edit")
RESEARCH_TOOLS = ("Bash", "Grep", "Glob", "Read")
WRITE_TOOLS = ("Write", "Edit")


def _read_input(stream):
    raw = stream.read()
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("hook input is not an object")
    return data


def _project_dir(data, env):
    return env.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()


def _abs(path, cwd):
    if not path:
        return None
    path = os.path.expanduser(str(path))
    if not os.path.isabs(path):
        path = os.path.join(cwd or os.getcwd(), path)
    return os.path.normpath(path)


# --- record ---------------------------------------------------------------------


def make_exec_record(data, turn_seq):
    tool = data.get("tool_name")
    ti = data.get("tool_input") or {}
    if not isinstance(ti, dict):
        ti = {}
    cwd = data.get("cwd") or ""
    rec = {
        "kind": "exec",
        "ts": _now(),
        "prompt_id": data.get("prompt_id"),
        "turn_seq": turn_seq,
        "tool": tool,
        "ok": data.get("hook_event_name") != "PostToolUseFailure",
        "cwd": cwd,
        "agent_id": data.get("agent_id"),
    }
    if tool == "Bash":
        cmd = ti.get("command") or ""
        rec["command"] = redact.redact(cmd)
        rec["digests"] = matching.command_digests(cmd)
    elif tool in ("Grep", "Glob"):
        pattern = ti.get("pattern")
        path = ti.get("path")
        rec["pattern"] = redact.redact(pattern)
        rec["path"] = redact.redact(path)
        if tool == "Grep":
            rec["glob"] = redact.redact(ti.get("glob"))
            rec["type"] = ti.get("type")
            filters = [f for f in (ti.get("glob"), ti.get("type")) if f] or [None]
        else:
            filters = [None]
        digests = [matching.search_digest(tool, pattern, path, f, cwd) for f in filters]
        rec["digests"] = digests
    elif tool in ("Read", "Write", "Edit"):
        rec["file_path"] = _abs(ti.get("file_path"), cwd)
    return rec


def _now():
    import datetime
    return datetime.datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def run_record(stream, env):
    try:
        data = _read_input(stream)
    except Exception as e:
        raise RecordInputError(type(e).__name__)
    if data.get("tool_name") not in TOOLS:
        return
    st = store.Store(env)
    sid = data.get("session_id")
    seq = st.current_turn_seq(sid)
    st.append(sid, make_exec_record(data, seq))


class RecordInputError(Exception):
    pass


# --- check ----------------------------------------------------------------------


def _under(path, base):
    try:
        path = os.path.realpath(path)
        base = os.path.realpath(base)
        return os.path.commonpath([path, base]) == base
    except ValueError:
        return False


def target_docs(records, project_dir, cfg):
    seen = []
    for r in records:
        if r.get("tool") not in WRITE_TOOLS:
            continue
        path = r.get("file_path")
        if not path or not path.endswith(".md") or path in seen:
            continue
        for d in cfg["target_dirs"]:
            if _under(path, os.path.join(project_dir, d)):
                seen.append(path)
                break
    return seen


def is_research_turn(records):
    return any(r.get("tool") in RESEARCH_TOOLS for r in records)


def _rel(path, project_dir):
    try:
        return os.path.relpath(path, project_dir)
    except ValueError:
        return path


def _read_doc(path):
    with open(path, "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8")
    return text, hashlib.sha256(raw).hexdigest()


def _summary(rel, violations):
    counts = {}
    for v in violations:
        counts[v.rule] = counts.get(v.rule, 0) + 1
    parts = ["{}{}".format(checks.RULE_LABELS[k], counts[k]) for k in checks.RULE_LABELS if k in counts]
    return "{} に違反{}件({})".format(rel, len(violations), "、".join(parts))


def _detail_lines(rel, violations, limit=10):
    out = []
    for v in violations[:limit]:
        out.append("- {}:{} {}: {}".format(rel, v.line, checks.RULE_LABELS[v.rule], v.detail))
    if len(violations) > limit:
        out.append("- ほか{}件".format(len(violations) - limit))
    return out


def run_check(stream, env):
    if env.get("FUKAGIRI_TEST_RAISE"):
        raise RuntimeError("test")
    try:
        data = _read_input(stream)
    except Exception as e:
        return {"systemMessage": "fukagiri: hook の入力を読めないため検査を省きました({})".format(type(e).__name__)}
    project_dir = _project_dir(data, env)
    cfg, warnings = config.load_config(project_dir, env)
    st = store.Store(env)
    sid = data.get("session_id")
    prompt_id = data.get("prompt_id")
    stop_active = bool(data.get("stop_hook_active"))
    all_records = st.read(sid)
    seq = st.current_turn_seq(sid, all_records)
    records = st.turn_records(sid, prompt_id, strict_prompt=not stop_active, records=all_records)
    docs = target_docs(records, project_dir, cfg)

    messages = ["fukagiri: " + w for w in warnings]
    if docs:
        research = is_research_turn(records)
        for path in docs:
            rel = _rel(path, project_dir)
            try:
                text, _ = _read_doc(path)
            except FileNotFoundError:
                continue
            except (OSError, UnicodeDecodeError) as e:
                messages.append("fukagiri: {} を読めないため飛ばしました({})".format(rel, type(e).__name__))
                continue
            violations = checks.check_format(text, cfg["max_chars"])
            if violations:
                messages.append("fukagiri: " + _summary(rel, violations))
                messages.extend(_detail_lines(rel, violations))

    _close_turn(st, sid, seq, prompt_id)
    try:
        st.cleanup(cfg["log_retention_days"])
    except Exception:
        pass
    if messages:
        return {"systemMessage": "\n".join(messages)}
    return None


def _close_turn(st, sid, seq, prompt_id, blocks=0, closed=True):
    try:
        st.append(sid, {"kind": "turn", "ts": _now(), "turn_seq": seq, "prompt_id": prompt_id,
                        "blocks": blocks, "closed": closed})
    except OSError:
        pass


# --- stats ----------------------------------------------------------------------


def run_stats(out, env):
    from . import stats
    out.write(stats.render(stats.load(store.Store(env))))
