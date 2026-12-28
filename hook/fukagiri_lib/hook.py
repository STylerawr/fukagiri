"""record / check / stats の処理本体。"""

import hashlib
import json
import os
import tempfile

from . import checks, config, matching, platform_util, redact, store

TOOLS = ("Bash", "PowerShell", "Grep", "Glob", "Read", "Write", "Edit")
RESEARCH_TOOLS = ("Bash", "PowerShell", "Grep", "Glob", "Read")
WRITE_TOOLS = ("Write", "Edit")


def _read_input(stream):
    raw = stream.read().lstrip("\ufeff")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("hook input is not an object")
    return data


def _project_dir(data, env):
    raw = env.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    return platform_util.from_msys_path(raw)


def _abs(path, cwd):
    if not path:
        return None
    return platform_util.normalize_path(path, cwd or os.getcwd())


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
    if tool in ("Bash", "PowerShell"):
        cmd = ti.get("command") or ti.get("script") or ""
        rec["command"] = redact.redact(cmd)
        shell = "powershell" if tool == "PowerShell" else "bash"
        rec["digests"] = matching.command_digests(cmd, shell=shell)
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
    return platform_util.is_under(path, base)


def target_docs(records, project_dir, cfg):
    seen = []
    seen_keys = set()
    for r in records:
        if r.get("tool") not in WRITE_TOOLS:
            continue
        path = r.get("file_path")
        if not path or not str(path).lower().endswith(".md"):
            continue
        key = platform_util.path_key(path)
        if key in seen_keys:
            continue
        for d in cfg["target_dirs"]:
            if _under(path, os.path.join(project_dir, d)):
                seen.append(path)
                seen_keys.add(key)
                break
    return seen


def is_research_turn(records):
    return any(r.get("tool") in RESEARCH_TOOLS for r in records)


def _rel(path, project_dir):
    return platform_util.display_relpath(path, project_dir)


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
    # 行末スペースは件数が多くなりやすいので、ほかの違反を隠さないよう1行にまとめる
    spaces = [v.line for v in violations if v.rule == "trailing_spaces"]
    violations = [v for v in violations if v.rule != "trailing_spaces"]
    out = []
    for v in violations[:limit]:
        out.append("- {}:{} {}: {}".format(rel, v.line, checks.RULE_LABELS[v.rule], v.detail))
    if len(violations) > limit:
        out.append("- ほか{}件".format(len(violations) - limit))
    if spaces:
        rest = "、ほか{}行".format(len(spaces) - limit) if len(spaces) > limit else ""
        out.append("- {}:{} {}: 半角スペース2つがなく、改行として表示されません({}行目{})".format(
            rel, spaces[0], checks.RULE_LABELS["trailing_spaces"],
            "、".join(str(n) for n in spaces[:limit]), rest))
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
    blocks_so_far = st.blocks_in_turn(sid, seq, None if stop_active else prompt_id, records=all_records)
    docs = target_docs(records, project_dir, cfg)

    messages = ["fukagiri: " + w for w in warnings]
    research = is_research_turn(records)

    # 1回目: 文書を読み、「確認方法」を照合する。照合は整形の影響を受けない。
    loaded = []
    reasons = []
    for path in docs:
        rel = _rel(path, project_dir)
        try:
            text, digest = _read_doc(path)
        except FileNotFoundError:
            messages.append("fukagiri: {} が見つからないため飛ばしました".format(rel))
            continue
        except (OSError, UnicodeDecodeError) as e:
            messages.append("fukagiri: {} を読めないため飛ばしました({})".format(rel, type(e).__name__))
            continue
        verification = checks.check_verification(text, records, research)
        blocking = [v for v in verification if v.rule in checks.BLOCKING_RULES]
        if blocking:
            reasons.extend(_detail_lines(rel, blocking, limit=20))
        loaded.append((path, rel, text, digest, verification))

    will_block = bool(reasons) and cfg["mode"] == "fix" and blocks_so_far == 0

    # 2回目: 整形の修正と形式の検査。差し戻す Stop では整形を書き込まない。
    result = CheckResult()
    pending = []
    for path, rel, text, digest, verification in loaded:
        if cfg["mode"] == "fix" and not will_block:
            text, fix_msgs, fix = _apply_fixes(path, rel, text, digest, cfg, env, result)
            messages.extend(fix_msgs)
            if fix is not None:
                pending.append(fix)
        violations = checks.check_format(text, cfg["max_chars"], cfg["trailing_spaces"]) + verification
        violations.sort(key=lambda v: (v.line, v.rule))
        result.docs_checked += 1
        if violations:
            result.docs_with_violations += 1
            for v in violations:
                result.violations[v.rule] = result.violations.get(v.rule, 0) + 1
            messages.append("fukagiri: " + _summary(rel, violations))
            messages.extend(_detail_lines(rel, violations))

    # 修正の書き込みは、すべての文書の検査が終わってから行う
    for fix in pending:
        messages.extend(_commit_fix(fix, result))

    out = {}
    if will_block:
        out["decision"] = "block"
        out["reason"] = ("fukagiri: 文書の「確認方法」に次の問題があります。直してから終えてください。\n"
                         + "\n".join(reasons)
                         + "\n- 調査したターンの文書には「確認方法」の節を置き、結論を支えた確認を書いてください。"
                         "\n- 「確認方法」には、このターンで実行したコマンドと検索条件だけを、実行履歴から写してください。"
                         "実行していない確認は載せないでください。")
        messages.append("fukagiri: 確認方法の問題で差し戻しました(このターン1回目)。")
        if cfg["mode"] == "fix":
            messages.append("fukagiri: 改行などの整形は、ターンの終わりに行います。")
        # 文書の集計は、ターンを閉じる Stop で1回だけ数える
        result.docs_checked = 0
        result.docs_with_violations = 0
        result.violations = {}
        result.blocks += 1
        _record_turn(st, sid, seq, prompt_id, blocks=1, closed=False)
    else:
        if reasons and cfg["mode"] == "fix":
            messages.append("fukagiri: このターンは差し戻し済みのため、警告だけにします。")
        _record_turn(st, sid, seq, prompt_id)
    try:
        st.cleanup(cfg["log_retention_days"])
    except Exception:
        pass
    if result.docs_checked or result.blocks:
        _update_stats(st, result, messages)
    if messages:
        out["systemMessage"] = "\n".join(messages)
    return out or None


class CheckResult(object):
    def __init__(self):
        self.docs_checked = 0
        self.docs_with_violations = 0
        self.violations = {}
        self.blocks = 0
        self.fixes_applied = {}
        self.fixes_rejected = {}


def _long_single_lines(lines, max_chars):
    """1行で完結し、上限を超える文の (行番号, 本文) を返す。"""
    from . import sentences
    out = []
    for para in checks.paragraphs(lines):
        if len(para) != 1:
            continue
        idx = para[0]
        _, content = sentences.split_prefix(lines[idx])
        body = content.strip()
        if len(sentences.split_sentences(body)) != 1:
            continue
        if sentences.count_chars(body) > max_chars:
            out.append((idx, body))
    return out


def _write_if_unchanged(path, expected_digest, new_text):
    with open(path, "rb") as f:
        current = hashlib.sha256(f.read()).hexdigest()
    if current != expected_digest:
        return False
    mode = os.stat(path).st_mode & 0o7777
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".fukagiri-", dir=d)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(new_text.encode("utf-8"))
        platform_util.set_posix_mode(tmp, mode)
        with open(path, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != expected_digest:
                os.remove(tmp)
                return False
        platform_util.atomic_replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise
    return True


def _apply_fixes(path, rel, text, digest, cfg, env, result):
    """fix モードの修正案。(検査に使う本文, メッセージ, 書き込み待ちの修正) を返す。"""
    from . import fixer, splitter

    msgs = []
    ts = cfg["trailing_spaces"]
    new, newline_count, space_count = fixer.fix_newlines_counted(text, ts)
    body, has_bom = platform_util.strip_bom(new)
    nl = "\r\n" if "\r\n" in body else "\n"
    lines = platform_util.split_lines(body)
    long_items = _long_single_lines(lines, cfg["max_chars"])
    split_count = 0
    if long_items:
        res = splitter.split_long_sentences([b for _, b in long_items], cfg, env)
        if res.error:
            msgs.append("fukagiri: {} の長い文を分割できませんでした({})。改行の修正は残します。".format(rel, res.error))
        for n in sorted(res.accepted, reverse=True):
            idx = long_items[n][0]
            lines[idx:idx + 1] = fixer.replace_line(lines, idx, res.accepted[n], ts)
            split_count += 1
        if res.rejected:
            result.fixes_rejected["length"] = result.fixes_rejected.get("length", 0) + len(res.rejected)
            msgs.append("fukagiri: {} の分割{}件は、意味が変わった可能性があるため捨てました。".format(
                rel, len(res.rejected)))
        new = ("\ufeff" if has_bom else "") + nl.join(lines)
    if new == text:
        return text, msgs, None
    return new, msgs, PendingFix(path, rel, digest, new, newline_count, split_count, space_count)


class PendingFix(object):
    def __init__(self, path, rel, digest, text, newline_count, split_count, space_count=0):
        self.space_count = space_count
        self.path = path
        self.rel = rel
        self.digest = digest
        self.text = text
        self.newline_count = newline_count
        self.split_count = split_count


def _commit_fix(fix, result):
    msgs = []
    if not _write_if_unchanged(fix.path, fix.digest, fix.text):
        msgs.append("fukagiri: {} は検査中に変更されたため、上書きしませんでした。".format(fix.rel))
        return msgs
    if fix.newline_count:
        result.fixes_applied["newline"] = result.fixes_applied.get("newline", 0) + fix.newline_count
        msgs.append("fukagiri: {} の改行を{}か所直しました。".format(fix.rel, fix.newline_count))
    if fix.space_count:
        result.fixes_applied["trailing_spaces"] = (result.fixes_applied.get("trailing_spaces", 0)
                                                   + fix.space_count)
        msgs.append("fukagiri: {} の行末に半角スペース2つを{}か所足しました(改行として表示するため)。".format(
            fix.rel, fix.space_count))
    if fix.split_count:
        result.fixes_applied["length"] = result.fixes_applied.get("length", 0) + fix.split_count
        msgs.append("fukagiri: {} の長い文を{}件分割しました。".format(fix.rel, fix.split_count))
    return msgs


def _update_stats(st, result, messages):
    try:
        from . import stats
        stats.update(st, result)
    except ImportError:
        pass
    except Exception as e:
        messages.append("fukagiri: 集計を更新できませんでした({})".format(type(e).__name__))


def _record_turn(st, sid, seq, prompt_id, blocks=0, closed=True):
    try:
        st.append(sid, {"kind": "turn", "ts": _now(), "turn_seq": seq, "prompt_id": prompt_id,
                        "blocks": blocks, "closed": closed})
    except OSError:
        pass


# --- stats ----------------------------------------------------------------------


def run_stats(out, env):
    from . import stats
    out.write(stats.render(stats.load(store.Store(env))))
