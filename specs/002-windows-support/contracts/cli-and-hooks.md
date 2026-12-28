# Contract: Windows 対応に伴うコマンドと hook の入出力変更点

基本契約は [`specs/001-writing-rules-hook/contracts/cli-and-hooks.md`](../../001-writing-rules-hook/contracts/cli-and-hooks.md) を引き継ぎ、以下を追加・更新する。

## 呼び出し方

### macOS / Linux / WSL2

```text
python3 <hook_dir>/fukagiri.py record
python3 <hook_dir>/fukagiri.py check
python3 <hook_dir>/fukagiri.py stats
```

### Windows

```text
python <hook_dir>\fukagiri.py record
python <hook_dir>\fukagiri.py check
python <hook_dir>\fukagiri.py stats
```

`python` が PATH にない場合や Microsoft Store が開く場合は、`py -3 <hook_dir>\fukagiri.py ...` を使用する。

## settings.json の登録例

- macOS / Linux / WSL2: [`examples/settings.json`](../../../examples/settings.json)
  - `"command": "python3"`
  - `"matcher": "Bash|PowerShell|Grep|Glob|Read|Write|Edit"`
- Windows: [`examples/settings.windows.json`](../../../examples/settings.windows.json)
  - `"command": "python"`
  - `"matcher": "Bash|PowerShell|Grep|Glob|Read|Write|Edit"`
  - `"args": ["${CLAUDE_PROJECT_DIR}/.claude/hooks/fukagiri/fukagiri.py", "<subcommand>"]`

## 文字コード

- `record` / `check` / `stats` の標準入力・標準出力・標準エラー出力は、OS の既定コードページにかかわらず UTF-8 として読み書きする。
- 設定ファイル(`.claude/fukagiri.json`)および対象 Markdown 文書の UTF-8 BOM(`\ufeff`)を受け入れる。

## PowerShell ツールの記録と照合

- `PostToolUse` / `PostToolUseFailure` で `tool_name == "PowerShell"` を受けた場合、`tool_input.command`(未設定時は `tool_input.script`)をコマンドとして記録し、調査ターンとみなす。
- 文書の「確認方法」節にある `powershell` / `pwsh` / `ps1` コードブロックを照合対象とする。
- 行末のバッククォート(`` ` ``)を行継続としてつなぎ、`;`・`&&`・`||`・改行で区切った部分一致を許す(パイプ `|` は全体一致)。

## ログの保存先と権限

- Windows の既定保存先は `%USERPROFILE%\.claude\fukagiri\` である。
- POSIX ではディレクトリ 700・ファイル 600 を設定する。
- Windows では `chmod` / `fchmod` を行わず、保存先フォルダの既定 NTFS ACL を継承する(制限事項)。

## 環境変数

- `FUKAGIRI_TEST_OS_NAME` は Windows 対象外ガードの撤廃に伴い削除する。
- その他の環境変数(`FUKAGIRI_INNER`, `FUKAGIRI_CONFIG`, `FUKAGIRI_HOME`, `FUKAGIRI_CLAUDE_BIN`, `FUKAGIRI_TEST_RAISE`)は従来通り維持する。
