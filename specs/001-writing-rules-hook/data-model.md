# Data Model: 文書ルールと検査hook(fukagiri)

## 実行記録(ExecRecord)

`~/.claude/fukagiri/sessions/<session_id>.jsonl` の1行。
`kind` が `exec` の行である。

| 項目 | 型 | 内容 |
|---|---|---|
| `kind` | 文字列 | `exec` |
| `ts` | 文字列 | 記録した時刻(ISO 8601、UTC) |
| `prompt_id` | 文字列か null | ターンの識別子 |
| `turn_seq` | 整数 | `prompt_id` がないときに使う、ターンの通し番号 |
| `tool` | 文字列 | `Bash`、`Grep`、`Glob`、`Read`、`Write`、`Edit` のどれか |
| `ok` | 真偽値 | `PostToolUse` なら真、`PostToolUseFailure` なら偽 |
| `cwd` | 文字列 | 実行時の作業ディレクトリ |
| `command` | 文字列 | Bash のコマンド(秘密情報を伏せた後) |
| `pattern`、`path`、`glob`、`type` | 文字列か null | Grep と Glob の検索条件(伏せた後) |
| `file_path` | 文字列か null | 読み書きしたファイルの絶対パス |
| `agent_id` | 文字列か null | サブエージェントの識別子 |

秘密情報を伏せると、照合に使えない値になる。
そのため照合では、伏せる前の値の SHA-256 を `digest` として別に持つ。
伏せた値と digest だけを書き、元の値は書かない。

- `digest`: 正規化したコマンド全体と、`&&`・`||`・`;` で分けた各部分の SHA-256 の一覧。
- Grep と Glob は、正規化した `pattern`、`path`、`glob`、`type` を連結した値の SHA-256 を持つ。

推測: digest から元の秘密情報を戻すのは現実的でない。
ただし、短い値は総当たりで戻せる。
そのため digest は記録ファイルと同じ600の権限で守る。

## ターンの状態(TurnState)

同じファイルの `kind` が `turn` の行である。
`Stop` のたびに1行追記する。

| 項目 | 型 | 内容 |
|---|---|---|
| `kind` | 文字列 | `turn` |
| `prompt_id` | 文字列か null | ターンの識別子 |
| `turn_seq` | 整数 | ターンの通し番号 |
| `blocks` | 整数 | このターンで差し戻した回数 |
| `closed` | 真偽値 | 差し戻さずに終わったら真。次の記録は新しいターンになる |

状態の移り方:

1. 最初の実行記録で、ターンが始まる(`blocks` は0)。
2. `Stop` で差し戻すと、`blocks` が1になり、`closed` は偽のままである。
3. 同じターンの次の `Stop` では、`blocks` が1以上なので差し戻さない。`closed` を真にする。
4. 差し戻さずに `Stop` が終わると、`closed` を真にする。
5. `closed` の後の記録は、新しいターンになる。`prompt_id` が変わった場合も新しいターンになる。

## 対象文書(TargetDoc)

`Stop` の時点で求める。
保存はしない。

- そのターンの `Write` と `Edit` の記録の `file_path` のうち、対象フォルダの下にある `.md`。
- 同じパスは1回だけ数える。
- 検査を始めたときの内容の SHA-256 と更新時刻を持つ。書き込む直前に比べ、違えば書き込まない。

## 違反(Violation)

| 項目 | 型 | 内容 |
|---|---|---|
| `rule` | 文字列 | `newline`、`trailing_spaces`、`length`、`verification_missing`、`unverified_command` のどれか |
| `path` | 文字列 | 文書のパス(プロジェクトからの相対パス) |
| `line` | 整数 | 行番号(1から) |
| `detail` | 文字列 | 文の先頭20字、または照合できなかったコマンド(伏せた後) |

## 設定(Config)

`.claude/fukagiri.json`。
欠けた項目と不正な項目には初期値を使う。

| 項目 | 型 | 初期値 | 内容 |
|---|---|---|---|
| `mode` | `detect` か `fix` | `detect` | 動作のモード |
| `target_dirs` | 文字列の配列 | `["docs/reports", "docs/plans"]` | プロジェクトからの相対パス |
| `max_chars` | 整数(1以上) | `80` | 1文の文字数の上限 |
| `trailing_spaces` | 真偽値 | `true` | 改行の行末に半角スペース2つを求めるか(`detect` は警告、`fix` は追加) |
| `model` | 文字列 | `haiku` | 分割に使うモデル |
| `timeout_sec` | 整数(1以上) | `60` | Haiku の呼び出しの制限時間 |
| `log_retention_days` | 整数(1以上) | `7` | セッションのログの保持日数 |

## 集計(Stats)

`~/.claude/fukagiri/stats.json`。
本文、コマンド、パスは持たない。

```json
{
  "version": 1,
  "docs_checked": 10,
  "docs_with_violations": 3,
  "violations": {"newline": 4, "trailing_spaces": 3, "length": 2, "verification_missing": 1, "unverified_command": 1},
  "blocks": 2,
  "fixes_applied": {"newline": 4, "length": 1},
  "fixes_rejected": {"length": 1}
}
```
