"""Haiku による長い文の分割。結果は meaning で検証してから採用する。"""

import json
import os
import shutil
import subprocess
import tempfile

from . import meaning, sentences

PROMPT = """次の番号付きの日本語の文を、それぞれ意味を変えずに{max}字以内の短い文に分けてください。

守ること:
- 数値、コード(`...`)、リンク、[確認N] の参照番号、英単語、太字は、書き換えずにそのまま残す。
- 否定(ない、ず など)、条件(場合、なら、たら など)、推量(だろう、可能性 など)の語を足したり消したりしない。
- 「推測:」「未確認:」の表記はそのまま残す。
- 分けたことで理由や逆接が分からなくなる場合は、「そのため」「ただし」などの接続語を補ってよい。
- 各文は「。」で終える。

次の JSON だけを出力してください。説明は書かないでください。
{{"1": ["分けた文1。", "分けた文2。"], "2": ["..."]}}

文:
{items}
"""


class SplitResult(object):
    def __init__(self):
        self.accepted = {}
        self.rejected = []
        self.error = None


def _parse(stdout):
    text = stdout.strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    a = text.find("{")
    b = text.rfind("}")
    if a == -1 or b <= a:
        raise ValueError("no json")
    return json.loads(text[a:b + 1])


def request_splits(items, cfg, env):
    """claude を呼び、番号ごとの分割案を返す。失敗したら例外を出す。"""
    binary = env.get("FUKAGIRI_CLAUDE_BIN") or "claude"
    child_env = dict(env)
    child_env["FUKAGIRI_INNER"] = "1"
    resolved = shutil.which(binary, path=child_env.get("PATH"))
    if resolved:
        binary = resolved
    prompt = PROMPT.format(max=cfg["max_chars"],
                           items="\n".join("{}. {}".format(n + 1, s) for n, s in enumerate(items)))
    args = [binary, "-p", "--model", cfg["model"], "--tools", "", "--no-session-persistence"]
    workdir = tempfile.mkdtemp(prefix="fukagiri-")
    try:
        proc = subprocess.run(args, input=prompt.encode("utf-8"), stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=workdir, env=child_env,
                              timeout=cfg["timeout_sec"])
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if proc.returncode != 0:
        raise RuntimeError("claude の終了コードが {} でした".format(proc.returncode))
    data = _parse(proc.stdout.decode("utf-8", errors="replace"))
    if not isinstance(data, dict):
        raise ValueError("応答が JSON オブジェクトではありません")
    return data


def split_long_sentences(items, cfg, env):
    res = SplitResult()
    if not items:
        return res
    try:
        data = request_splits(items, cfg, env)
    except subprocess.TimeoutExpired:
        res.error = "制限時間({}秒)を過ぎました".format(cfg["timeout_sec"])
        return res
    except FileNotFoundError:
        res.error = "claude が見つかりません"
        return res
    except Exception as e:
        res.error = "{}: {}".format(type(e).__name__, str(e)[:100])
        return res
    candidates = {}
    for n in range(len(items)):
        pieces = data.get(str(n + 1))
        if not isinstance(pieces, list) or not pieces or not all(isinstance(p, str) and p.strip() for p in pieces):
            res.error = "応答に {} 番の分割がないか、形が不正です".format(n + 1)
            return res
        candidates[n] = [p.strip() for p in pieces]
    for n, pieces in candidates.items():
        original = items[n]
        ok = (len(pieces) >= 2
              and all(sentences.count_chars(p) <= cfg["max_chars"] for p in pieces)
              and all(len(sentences.split_sentences(p)) == 1 for p in pieces)
              and meaning.same_meaning(original, pieces))
        if ok:
            res.accepted[n] = pieces
        else:
            res.rejected.append(n)
    return res
