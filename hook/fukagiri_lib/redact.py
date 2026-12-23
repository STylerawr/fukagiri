"""ログに書く前に秘密情報を *** に置き換える。"""

import re

_KEYWORD = r"(?:token|passwd|password|pwd|secret|api[_-]?key|apikey|access[_-]?key|private[_-]?key|credential)"

_PATTERNS = [
    # 鍵の接頭辞
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"), "***"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_\-]+"), "***"),
    (re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{16,}"), "***"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{10,}"), "***"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]+"), "***"),
    (re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]+"), "***"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "***"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"), "***"),
    (re.compile(r"\bglpat-[A-Za-z0-9_\-]+"), "***"),
    # URL 内の認証情報
    (re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*://)[^/\s:@]+:[^/\s@]+@"), r"\1***:***@"),
    # Bearer と Basic
    (re.compile(r"(?i)\b(bearer|basic)(\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1\2***"),
    # 代入(KEY=value、key: value)
    (re.compile(r"(?i)([A-Za-z0-9_\-]*" + _KEYWORD + r"[A-Za-z0-9_\-]*)(\s*[=:]\s*)([\"']?)([^\s\"'&;|]+)(\3)"),
     r"\1\2\3***\5"),
    # フラグ(--password value)
    (re.compile(r"(?i)(\s--?[A-Za-z0-9_\-]*" + _KEYWORD + r"[A-Za-z0-9_\-]*)(\s+)([\"']?)([^\s\"'-][^\s\"']*)(\3)"),
     r"\1\2\3***\5"),
]


def redact(text):
    if text is None:
        return None
    out = str(text)
    for pattern, repl in _PATTERNS:
        out = pattern.sub(repl, out)
    return out
