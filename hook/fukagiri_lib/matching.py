"""「確認方法」のコマンドと検索条件を、実行履歴と照合する。"""

import hashlib
import os
import re

from . import markdown

SHELL_INFOS = ("bash", "sh", "shell", "zsh", "console")


def normalize(cmd):
    """行継続をつなぎ、空白をまとめる。行頭の $ も除く。"""
    if cmd is None:
        return ""
    text = re.sub(r"\\\r?\n", " ", cmd)
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("$ "):
        text = text[2:].strip()
    return text


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_segments(cmd):
    """引用符と $( ) の外にある &&、||、;、改行でコマンドを分ける。パイプでは分けない。"""
    if not cmd:
        return []
    text = re.sub(r"\\\r?\n", " ", cmd)
    out = []
    buf = []
    quote = None
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(text[i:i + 2])
            i += 2
            continue
        if ch == "$" and i + 1 < n and text[i + 1] == "(":
            depth += 1
            buf.append("$(")
            i += 2
            continue
        if ch == "(" and depth:
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        if depth == 0:
            if text.startswith("&&", i) or text.startswith("||", i):
                out.append("".join(buf))
                buf = []
                i += 2
                continue
            if ch in (";", "\n"):
                out.append("".join(buf))
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return [s for s in (normalize(p) for p in out) if s]


def command_digests(cmd):
    """実行したコマンドの全体と各部分の digest。"""
    full = normalize(cmd)
    items = []
    if full:
        items.append(digest(full))
    for seg in split_segments(cmd):
        d = digest(seg)
        if d not in items:
            items.append(d)
    return items


def _resolve(path, cwd):
    if path in (None, ""):
        return ""
    path = os.path.expanduser(path)
    if not os.path.isabs(path) and cwd:
        path = os.path.join(cwd, path)
    return os.path.normpath(path)


def search_digest(tool, pattern, path, filt, cwd):
    """Grep と Glob の検索条件の digest。パスは cwd を基準に絶対パスにする。"""
    p = _resolve(path, cwd)
    if p and cwd and os.path.normpath(cwd) == p:
        p = ""
    key = "\x00".join([tool, pattern or "", p, filt or ""])
    return digest(key)


# --- 文書の側 ----------------------------------------------------------------------

_TRIPLE = {
    "pattern": re.compile(r"^\s*(?:[-*+]\s+)?パターン\s*[:：]\s*(.+?)\s*$"),
    "path": re.compile(r"^\s*(?:[-*+]\s+)?パス\s*[:：]\s*(.+?)\s*$"),
    "filter": re.compile(r"^\s*(?:[-*+]\s+)?絞り込み\s*[:：]\s*(.+?)\s*$"),
}


def verification_ranges(lines):
    ranges = []
    for sec in markdown.sections(lines):
        if "確認方法" in sec.title:
            if any(a <= sec.start < b for a, b in ranges):
                continue
            ranges.append((sec.start, sec.end))
    return ranges


def has_verification_section(lines):
    return bool(verification_ranges(lines))


def _value(text):
    text = text.strip()
    m = re.match(r"^(`+)(.*?)\1", text)
    if m:
        return m.group(2).strip()
    return text


def _logical_lines(body):
    out = []
    buf = None
    start = 0
    for n, line in enumerate(body):
        if buf is None:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            buf = line
            start = n
        else:
            buf = buf + "\n" + line
        if line.rstrip().endswith("\\"):
            continue
        out.append((start, buf))
        buf = None
    if buf is not None:
        out.append((start, buf))
    return out


def _exec_digests(records):
    s = set()
    for r in records:
        if r.get("tool") == "Bash":
            s.update(r.get("digests") or [])
    return s


def _search_ok(item, records):
    for r in records:
        tool = r.get("tool")
        if tool not in ("Grep", "Glob"):
            continue
        if tool == "Glob" and item.get("filter"):
            continue
        d = search_digest(tool, item.get("pattern"), item.get("path"), item.get("filter"), r.get("cwd"))
        if d in (r.get("digests") or []):
            return True
    return False


def unverified_items(lines, records):
    """(行番号, 内容) の一覧を返す。行番号は1から。"""
    from .redact import redact

    executed = _exec_digests(records)
    out = []
    for start, end in verification_ranges(lines):
        blocks = markdown.code_blocks(lines, start, end)
        in_block = set()
        for b in blocks:
            in_block.update(range(b.start, b.end + 1))
            if b.info not in SHELL_INFOS:
                continue
            whole = normalize("\n".join(b.body))
            if whole and digest(whole) in executed:
                continue
            for offset, cmd in _logical_lines(b.body):
                norm = normalize(cmd)
                if not norm:
                    continue
                if digest(norm) not in executed:
                    out.append((b.start + 2 + offset, redact(norm)))
        i = start
        while i < end:
            if i in in_block:
                i += 1
                continue
            m = _TRIPLE["pattern"].match(lines[i])
            if not m:
                i += 1
                continue
            item = {"pattern": _value(m.group(1)), "path": None, "filter": None}
            line_no = i + 1
            j = i + 1
            while j < end and j not in in_block and lines[j].strip():
                if _TRIPLE["pattern"].match(lines[j]):
                    break
                for key in ("path", "filter"):
                    mm = _TRIPLE[key].match(lines[j])
                    if mm:
                        item[key] = _value(mm.group(1))
                j += 1
            if not _search_ok(item, records):
                label = "パターン: {}".format(item["pattern"])
                if item["path"]:
                    label += " / パス: {}".format(item["path"])
                if item["filter"]:
                    label += " / 絞り込み: {}".format(item["filter"])
                out.append((line_no, redact(label)))
            i = j
    return out
