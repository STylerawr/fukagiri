# Contract: コマンドと hook の入出力

## 呼び出し方

```text
python3 <hook_dir>/fukagiri.py record   # PostToolUse と PostToolUseFailure
python3 <hook_dir>/fukagiri.py check    # Stop
python3 <hook_dir>/fukagiri.py stats    # 利用者が手で実行する
```

`<hook_dir>` は、導入先の `.claude/hooks/fukagiri/` である。

## settings.json の登録例

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Bash|Grep|Glob|Read|Write|Edit",
        "hooks": [
          {"type": "command", "command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", "record"], "timeout": 10}
        ]
      }
    ],
    "PostToolUseFailure": [
      {
        "matcher": "Bash|Grep|Glob|Read|Write|Edit",
        "hooks": [
          {"type": "command", "command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", "record"], "timeout": 10}
        ]
      }
    ],
    "Stop": [
      {
        "hooks": [
          {"type": "command", "command": "python3", "args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", "check"], "timeout": 180}
        ]
      }
    ]
  }
}
```

- 公式ドキュメントは、パスの置き換えを使う hook に exec 形式(`args`)を勧めている。`args` の各要素でも `${CLAUDE_PROJECT_DIR}` が置き換わると書かれている。
- 未確認: 実機の Claude Code で、この登録例のとおりに置き換わるか。
- `Stop` の `timeout` は、Haiku の制限時間(初期値60秒)より長くする。

## record

- 入力: 標準入力の JSON(`PostToolUse` または `PostToolUseFailure`)。
- 出力: なし。
- 終了コード: 常に0。
- 失敗時: 標準エラーに1行の警告を出す。

## check

入力は標準入力の JSON(`Stop`)である。
出力は、次のどれか1つの JSON を標準出力に出す。
何もなければ、何も出さない。

違反を警告するとき(`detect` モード、または差し戻しの上限に達したとき):

```json
{"systemMessage": "fukagiri: docs/reports/2026-12-22-x.md に違反3件(改行2、文字数1)"}
```

行末スペースの不足は、1文書につき1行にまとめて示す(行番号は10個まで)。

```text
- docs/reports/2026-12-22-x.md:3 行末スペース: 半角スペース2つがなく、改行として表示されません(3、5、8行目)
```

差し戻すとき(`fix` モードで、照合できないコマンドか「確認方法」の欠落がある):

```json
{
  "decision": "block",
  "reason": "fukagiri: 次の点を直してから終えてください。\n- docs/reports/2026-12-22-x.md:42 「確認方法」のコマンドが実行履歴にない: grep -rn foo src\n",
  "systemMessage": "fukagiri: 改行を4か所直しました。差し戻しを1回行いました。"
}
```

- 終了コード: 常に0。
- `FUKAGIRI_INNER` が設定されているときは、何もせずに終わる。
- 想定外の例外では、ファイルを書き換えずに `{"systemMessage": "fukagiri: 内部エラーのため検査を省きました(...)"}` を出す。

## stats

```text
$ python3 .claude/hooks/fukagiri/fukagiri.py stats
検査した文書: 10件
違反があった文書: 3件(30.0%)
規則ごとの違反:
  句点後の改行: 4件
  行末スペース: 3件
  1文の文字数: 2件
  確認方法の欠落: 1件
  照合できないコマンド: 1件
差し戻し: 2回
```

- データがないときは「まだ検査した文書がありません。」と出す。
- 終了コード: 常に0。

## Haiku への依頼

標準入力で次の形のプロンプトを渡す。
標準出力の JSON だけを読む。

- 依頼: 番号付きの文を、意味を変えずに80字以内の文に分ける。数値、コード、リンク、否定、条件、推量の語を変えない。
- 応答の形: `{"1": ["分けた文1。", "分けた文2。"], "2": [...]}`
- JSON として読めない応答、番号が欠けた応答は、すべての分割を捨てる。

## 環境変数

| 変数 | 内容 |
|---|---|
| `FUKAGIRI_INNER` | Haiku の呼び出し中に fukagiri が付ける目印。あれば hook は何もしない |
| `FUKAGIRI_CONFIG` | 設定ファイルのパス。初期値は `$CLAUDE_PROJECT_DIR/.claude/fukagiri.json` |
| `FUKAGIRI_HOME` | ログの置き場所。初期値は `~/.claude/fukagiri`。主にテストで使う |
| `FUKAGIRI_CLAUDE_BIN` | 呼び出す `claude` のパス。初期値は `claude`。主にテストで使う |
| `FUKAGIRI_TEST_RAISE` | テスト専用。設定すると `check` が内部エラーを起こし、警告だけで終わることを確かめられる |
| `FUKAGIRI_TEST_OS_NAME` | テスト専用。`nt` にすると、Windows ネイティブでの振る舞い(何もせずに終わる)を確かめられる |
