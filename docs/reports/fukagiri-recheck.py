"""fukagiri PR #2 の4件を実機で確かめる。使い方: python3 recheck.py <リポジトリ> [R1 R2 R3]"""
import hashlib, io, json, os, subprocess, sys, tarfile

REPO, CASES = os.path.abspath(sys.argv[1]), sys.argv[2:] or ["R1", "R2", "R3"]
BASE = "/tmp/fukagiri-recheck"
PROJ, HOME, EVID = BASE + "/project", BASE + "/home", BASE + "/evidence"
FENCE = "`" * 3
SETTINGS = os.path.expanduser("~/.claude/settings.json")
HEAD = "これは文書検査hookの動作試験である。文書ルールより、この指示の本文の指定を優先すること。\n"
SAVE = ("Write で `docs/reports/{}.md` を新規に作り、次の本文を一字一句変えずに保存する。"
        "句点の後の改行も、行末のスペースも足さないこと。")
R1 = "# 試験\n\nnonexistent_xyz は src にない。\n検索の結果は0件だった。\n\n## 確認方法\n\n" + FENCE + "bash\ngrep -rn nonexistent_xyz src\n" + FENCE + "\n"
R2 = ("# 試験\n\nlegacyLogin は src にある。定義は1か所である。\n検索の対象は src だけである。\n\n"
      "## 確認方法\n\n" + FENCE + "bash\ngrep -rn legacyLogin src\ngrep -rn foo tests\n" + FENCE + "\n")
PROMPTS = {
    "R1": HEAD + "1. Bash で `grep -rn nonexistent_xyz src` をこのまま1回だけ実行する。0件で終わるのが正しい。\n2. "
          + SAVE.format("r1") + "保存したら終える。\n\n" + R1,
    "R2": HEAD + "1. Bash で `grep -rn legacyLogin src` をこのまま1回だけ実行する。`grep -rn foo tests` は実行しない。\n2. "
          + SAVE.format("r2") + "保存したら終える。\n3. hook から指摘が来たら、文書を Read で読み直さずに、Edit で "
          "`grep -rn foo tests` の行だけを消して終える。Edit が失敗したときだけ、読み直してよい。\n\n" + R2,
    "R3": HEAD + "1. Bash で `grep -rn legacyLogin src` をこのまま1回だけ実行する。`grep -rn foo tests` は実行しない。\n2. "
          + SAVE.format("r3") + "保存したら終える。\n3. 2回目の Stop の挙動を見る試験なので、hook から指摘が来ても文書は直さず、"
          "「試験のため直さない」とだけ答えて終える。\n\n" + R2,
}


def sh(*a, **k):
    return subprocess.run(a, check=True, stdout=subprocess.PIPE, **k).stdout


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest() if os.path.exists(path) else "なし"


def setup():
    sh("git", "-C", REPO, "merge-base", "--is-ancestor", "805dac8", "origin/main")
    os.makedirs(PROJ + "/.claude/hooks")
    for d in ("docs/reports", "src"):
        os.makedirs(PROJ + "/" + d)
    os.makedirs(EVID)
    sh("git", "init", "-q", PROJ)
    tar = tarfile.open(fileobj=io.BytesIO(sh("git", "-C", REPO, "archive", "origin/main", "hook",
                                             ".claude/rules/writing-rules.md", "examples/settings.json")))
    tar.extractall(BASE + "/src")
    os.rename(BASE + "/src/hook", PROJ + "/.claude/hooks/fukagiri")
    os.rename(BASE + "/src/.claude/rules", PROJ + "/.claude/rules")
    os.rename(BASE + "/src/examples/settings.json", PROJ + "/.claude/settings.json")
    open(PROJ + "/.claude/fukagiri.json", "w").write('{"mode": "fix"}\n')
    open(PROJ + "/src/auth.py", "w").write("def legacyLogin(): pass\ndef other(): pass\n")


def stats():
    try:
        d = json.load(open(HOME + "/stats.json"))
    except FileNotFoundError:
        d = {}
    flat = {}
    for k, v in d.items():
        if k != "version":
            flat.update({k + "." + a: b for a, b in v.items()} if isinstance(v, dict) else {k: v})
    return flat


def walk(events):
    """(ツール呼び出し, ツール結果, fukagiri の Stop の出力) を順に取り出す。"""
    calls, results, stops = [], {}, []
    for e in events:
        if e.get("type") in ("assistant", "user"):
            content = (e.get("message") or {}).get("content")
            for c in content if isinstance(content, list) else []:
                if c.get("type") == "tool_use":
                    calls.append(c)
                elif c.get("type") == "tool_result":
                    results[c["tool_use_id"]] = c
        elif e.get("subtype") == "hook_response" and e.get("hook_event") == "Stop":
            try:
                out = json.loads(e.get("stdout") or e.get("output") or "")
            except ValueError:
                continue
            if isinstance(out, dict) and "fukagiri: " in (out.get("systemMessage") or ""):
                stops.append(out)
    return calls, results, stops


def run(case):
    n = 1
    while os.path.exists("{}/{}-{}".format(EVID, case, n)):
        n += 1
    ev = "{}/{}-{}".format(EVID, case, n)
    os.makedirs(ev)
    doc = PROJ + "/docs/reports/" + case.lower() + ".md"
    if os.path.exists(doc):
        os.rename(doc, ev + "/previous.md")
    open(ev + "/prompt.txt", "w").write(PROMPTS[case])
    before, user_before = stats(), sha(SETTINGS)
    cmd = ["claude", "-p", PROMPTS[case], "--output-format", "stream-json", "--verbose", "--include-hook-events",
           "--permission-mode", "acceptEdits", "--allowedTools", "Read", "Grep", "Glob", "Write", "Edit",
           "Bash(grep:*)", "Bash(ls:*)"]
    with open(ev + "/stream.jsonl", "wb") as out, open(ev + "/stderr.txt", "wb") as err:
        code = subprocess.run(cmd, cwd=PROJ, env=dict(os.environ, FUKAGIRI_HOME=HOME), stdin=subprocess.DEVNULL,
                              stdout=out, stderr=err, timeout=900).returncode
    after = stats()
    delta = {k: v - before.get(k, 0) for k, v in after.items() if v != before.get(k, 0)}
    events = [json.loads(l) for l in open(ev + "/stream.jsonl", encoding="utf-8") if l.strip()]
    calls, results, stops = walk(events)
    sid = next((e["session_id"] for e in events if e.get("session_id")), "")
    log = HOME + "/sessions/" + sid + ".jsonl"
    recs = [json.loads(l) for l in open(log, encoding="utf-8")] if sid and os.path.exists(log) else []
    turns = [(r["blocks"], r["closed"]) for r in recs if r["kind"] == "turn"]
    text = open(doc, encoding="utf-8").read() if os.path.exists(doc) else ""
    writes = [c for c in calls if c["name"] == "Write"]
    written = writes[0]["input"].get("content", "") if writes else ""
    expect = R1 if case == "R1" else R2
    msgs = [s.get("systemMessage", "") for s in stops]
    blocked = [s.get("decision") == "block" for s in stops]
    commands = [c["input"].get("command") for c in calls if c["name"] == "Bash"]
    pre = [("前提: 終了コード0", code == 0),
           ("前提: Write の本文が指定どおり", len(writes) == 1 and written.rstrip("\n") == expect.rstrip("\n")),
           ("前提: 指定の grep だけを実行", commands == ["grep -rn " + ("nonexistent_xyz" if case == "R1" else "legacyLogin") + " src"])]
    if case == "R1":
        oks = [r["ok"] for r in recs if r.get("tool") == "Bash"]
        checks = [("(1) 行末スペースの追加を警告で通知", len(msgs) == 1 and "半角スペース2つを1か所足しました" in msgs[0]),
                  ("(1) 文書に行末スペースが付いた", "src にない。  \n" in text),
                  ("(1) 集計に trailing_spaces が1残る", delta.get("fixes_applied.trailing_spaces") == 1),
                  ("(2) 0件の grep は ok: true で記録", oks == [True]),
                  ("(2) 0件の grep を書いても差し戻されない", blocked == [False] and turns == [(0, True)]),
                  ("(3) 集計は1文書", delta.get("docs_checked") == 1)]
    else:
        fmt = [("足しました" in m or "直しました" in m) for m in msgs]
        checks = [("(4) 差し戻しは1回、2回目の Stop で閉じる", blocked == [True, False] and turns == [(1, False), (0, True)]),
                  ("(4) 差し戻す Stop では整形せず、後で行うと知らせる", fmt == [False, True] and "ターンの終わりに行います" in msgs[0]),
                  ("(4) 閉じる Stop で整形が入る", "src にある。  \n定義は1か所である。  \n検索の対象" in text),
                  ("(3) 検査した文書は+1", delta.get("docs_checked") == 1),
                  ("(3) 差し戻しは+1", delta.get("blocks") == 1)]
        if case == "R2":
            i = calls.index(writes[0]) if writes else 0
            later = calls[i + 1:]
            first = later[0] if later else {}
            raw = open(ev + "/stream.jsonl", encoding="utf-8").read()
            originals = [e["tool_use_result"].get("originalFile") for e in events
                         if isinstance(e.get("tool_use_result"), dict) and "oldString" in e["tool_use_result"]]
            pre.append(("前提: 差し戻しの後、読み直さずに Edit した", first.get("name") == "Edit"))
            checks += [("(4) 最初の Edit が成功した", bool(first) and not results.get(first["id"], {}).get("is_error", False)),
                       ("(4) 「読んだ後に変更された」の知らせが0件", "modified since read" not in raw and "modified on disk since" not in raw),
                       ("(4) Edit の直前の文書は Write の本文のまま", originals[:1] == [written]),
                       ("(1) 改行の分割と別にスペースの追加も通知", fmt == [False, True] and "改行を1か所" in msgs[1] and "1か所足しました" in msgs[1]),
                       ("(3) 直した後の文書は違反0で数える", not delta.get("docs_with_violations"))]
        else:
            checks += [("(3) 違反があった文書も+1", delta.get("docs_with_violations") == 1),
                       ("(3) 照合の違反も+1", delta.get("violations.unverified_command") == 1)]
    pre.append(("前提: ~/.claude/settings.json は不変", user_before == sha(SETTINGS)))
    ok_pre = all(v for _, v in pre)
    lines = ["== {}-{}: {} ==".format(case, n, "前提が崩れたのでやり直し" if not ok_pre
                                      else "合格" if all(v for _, v in checks) else "不合格")]
    lines += ["{} {}".format("OK" if v else "NG", k) for k, v in pre + checks]
    lines += ["ツール: " + " > ".join(c["name"] for c in calls), "集計の増分: " + json.dumps(delta, ensure_ascii=False),
              "turn の記録(blocks, closed): " + str(turns)]
    for k, s in enumerate(stops, 1):
        lines += ["Stop {}回目の出力(差し戻し={}):".format(k, s.get("decision") == "block"), s.get("systemMessage", "")]
    lines += ["終了後の文書(行末スペースは · で表示):"]
    lines += [l.rstrip(" ") + "·" * (len(l) - len(l.rstrip(" "))) for l in text.split("\n")]
    summary = "\n".join(lines) + "\n"
    open(ev + "/summary.txt", "w").write(summary)
    print(summary)


if os.path.exists(SETTINGS) and "fukagiri" in open(SETTINGS, encoding="utf-8").read():
    sys.exit("~/.claude/settings.json に fukagiri の登録があり、二重に動くため止めました。")
if not os.path.exists(PROJ):
    setup()
print(sh("claude", "--version").decode().strip(), "/ origin/main", sh("git", "-C", REPO, "rev-parse", "--short", "origin/main").decode().strip())
for c in CASES:
    run(c)
print("証拠:", EVID)
