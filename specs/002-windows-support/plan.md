# Implementation Plan: Windows ネイティブ環境対応

**Branch**: `002-windows-support` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

`fukagiri` の対象環境を macOS / Linux / WSL2 から Windows ネイティブ環境へ拡張する。
OS 依存の処理(標準入出力の UTF-8 化、パス正規化・MSYS パス変換・`normcase`、POSIX 限定の権限操作、リトライ付きアトミック置換、予約ファイル名対策)を `hook/fukagiri_lib/platform_util.py` に集約し、CRLF/混在改行・UTF-8 BOM・`claude.cmd` 解決・`PowerShell` ツール照合に対応する。
あわせてテスト基盤の Unix 依存を解消し、GitHub Actions による 3 OS マトリクス CI と Windows 用設定例・導入手順を整備する。

## Technical Context

**Language/Version**: Python 3.8 以上(標準ライブラリのみ)

**Primary Dependencies**: なし(外部ライブラリ不使用)。文の分割時のみ `claude` CLI(`.exe` / `.cmd`)を呼ぶ。

**Storage**: `~/.claude/fukagiri/`(Windows では `%USERPROFILE%\.claude\fukagiri\`)配下の JSON Lines と JSON。

**Testing**: `unittest`(`python -m unittest discover -s tests -v`)および GitHub Actions(`ubuntu-latest` / `macos-latest` / `windows-latest` × Python 3.8 / 3.12)。

**Target Platform**: macOS、Linux、WSL2、Windows ネイティブ(Git Bash / PowerShell)。

**Project Type**: CLI(Claude Code の command hook)

**Performance Goals**: `detect` モードで対象文書1件あたり1秒未満を維持する。Windows で毎回の `record` 時に外部コマンド(`icacls` 等)を起動しない。

**Constraints**: hook は常に終了コード0で終わる。外部ライブラリを追加しない。POSIX の既存挙動と権限(700/600)を壊さない。

## Constitution Check

*GATE: Must pass before implementation.*

| 原則 | 計画での扱い | 判定 |
|---|---|---|
| I. 作業を止めない | Windows の `os.fchmod` や CP932 エンコードによるクラッシュを解消し、ロック時の失敗も警告+終了コード0に収める。`icacls` 等の壊れやすい外部コマンドを呼ばない。 | 適合 |
| II. 機械で判定する | パス正規化、改行/BOM、PowerShell 照合はすべてスクリプトで行う。AI 呼び出しは増やさない。 | 適合 |
| III. AIの修正を検証する | 既存の `meaning.py` 検証をそのまま維持する。 | 適合 |
| IV. 架空の確認を書かせない | `PowerShell` ツールも照合対象に広げ、Windows 実機で未確認の事項は「未確認:」と明記する。 | 適合 |
| V. 秘密をログに残さない | 伏せ字(`redact.py`)と保持期間削除を維持する。POSIX は 700/600 を維持し、Windows は `%USERPROFILE%` の既定 ACL に委ねる制限事項を明記する(2026-12-27 依頼者合意)。 | 適合 |
| VI. 外部ライブラリなし | すべて Python 3.8 以上の標準ライブラリのみ(`os`, `ntpath`, `shutil`, `tempfile`, `time` 等)で実装する。 | 適合 |
| VII. テストを先に書く | `tasks.md` で各フェーズのテスト作成・失敗確認を実装の前に配置する。 | 適合 |

## Project Structure

### Documentation (this feature)

```text
specs/002-windows-support/
├── spec.md
├── plan.md
├── contracts/cli-and-hooks.md
├── quickstart.md
└── tasks.md
```

### Source Code Changes (repository root)

```text
.github/workflows/test.yml              # 新規: ubuntu / macos / windows マトリクス CI
.claude/skills/fukagiri-writing/SKILL.md # 更新: powershell コードブロックの案内追記
examples/
├── settings.json                       # 更新: matcher に PowerShell を追加
└── settings.windows.json               # 新規: Windows 用設定例(command: python)
hook/
├── fukagiri.py                         # 更新: nt ガード撤廃、UTF-8 stdio 設定
└── fukagiri_lib/
    ├── platform_util.py                # 新規: stdio、パス、権限、置換、予約名ユーティリティ
    ├── config.py                       # 更新: UTF-8 BOM 対応(utf-8-sig)
    ├── store.py                        # 更新: platform_util 利用(os.fchmod 除去、予約名対策)
    ├── stats.py                        # 更新: mkstemp + atomic_replace
    ├── hook.py                         # 更新: パス正規化、BOM/混在改行、PowerShell 記録
    ├── checks.py                       # 更新: \r 除去の統一
    ├── fixer.py                        # 更新: 混在改行の安全な分割
    ├── matching.py                     # 更新: normcase/MSYS パス、PowerShell 照合
    └── splitter.py                     # 更新: shutil.which による claude.cmd/.exe 解決
tests/
├── helpers.py                          # 更新: Windows 用 fake_claude.cmd ラッパー
├── test_platform_util.py               # 新規: Windows パス・予約名・置換・stdio の単体テスト
└── test_*.py                           # 更新: Unix 依存の解消と Windows/PowerShell/CRLF/BOM テスト追加
README.md                               # 更新: Windows 導入手順、制限事項、未確認事項
```

## 設計の詳細

### 1. `platform_util.py` の責務

- `configure_stdio(stdin, stdout, stderr)`: `reconfigure` を持つテキストストリームに対し `encoding="utf-8", errors="replace"` を適用する(出力は `strict` 相当でも可だが、安全のため `errors="replace"` で例外を防ぐ)。
- `from_msys_path(path, is_windows=None)`: Windows で `/c/Users/...` または `/c` の形式を `C:\Users\...` / `C:\` に変換する(`^/([A-Za-z])(?:/(.*))?$`)。既に UNC パス(`//...`)や通常の Windows パスなら変換しない。
- `normalize_path(path, cwd, is_windows=None)`: `expanduser` → MSYS 変換 → 相対なら `cwd` 結合 → `normpath`。
- `path_key(path, is_windows=None)`: 比較・重複排除用の正規化キー(`normcase(realpath(...))`、テスト時は `ntpath` モジュール指定も可能にする)。
- `display_relpath(path, base)`: `realpath` で正規化した上で `relpath` を求め、`os.sep` と `\\` を `/` に統一する。別ドライブで `ValueError` の場合は元のパスを返す。
- `ensure_private_dir(path)`: `os.makedirs(path, mode=0o700, exist_ok=True)`。POSIX のみ `os.chmod(path, 0o700)`。
- `open_private_append(path)`: `os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_BINARY", 0)` で開く。POSIX のみ `os.fchmod(fd, 0o600)`。
- `set_posix_mode(path, mode)`: POSIX のみ `os.chmod(path, mode)`。
- `atomic_replace(tmp, dst, retries=3, delay=0.05)`: `os.replace(tmp, dst)` を実行し、Windows で `PermissionError` が出た場合のみ短時間待ってリトライする。
- `sanitize_filename(name)`: 記号置換・先頭ドット除去に加え、末尾ドット/空白の除去と Windows 予約名(`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`9`, `LPT1`–`9`)への接頭辞 `_` 付与を行う。

### 2. CRLF・混在改行・UTF-8 BOM の扱い

- 検査側(`checks.py`): `text.replace("\r\n", "\n").replace("\r", "\n").split("\n")` で行配列を作る(先頭 BOM は検査用文字列から外す)。これにより `paragraphs()` の `endswith("  ")`、`markdown.py` の見出し/frontmatter 判定が CRLF/BOM でも確実に動く。
- 修正側(`fixer.py`・`hook.py`): 優先改行コード `nl = "\r\n" if "\r\n" in text else "\n"` と BOM の有無 `has_bom = text.startswith("\ufeff")` を記録し、本文本体を LF 統一して処理した後、`nl` と元の BOM を復元する。

### 3. `PowerShell` ツールの記録と照合

- `hook.py`: `TOOLS` と `RESEARCH_TOOLS` に `"PowerShell"` を追加し、`tool in ("Bash", "PowerShell")` で `command = ti.get("command") or ti.get("script") or ""` を記録する。
- `matching.py`:
  - `SHELL_INFOS` を `("bash", "sh", "shell", "zsh", "console", "powershell", "pwsh", "ps1")` とする。
  - PowerShell 用の正規化・分割モード(`powershell=True`):
    - 行継続はバッククォート(`` ` ``) + 改行も空白1つへつなぐ(`_logical_lines` でも行末 `` ` `` を継続扱い)。
    - 先頭プロンプトの除去は `$ ` に加えて `PS> ` も許容する。
    - `split_segments` で `\` をエスケープ文字扱いしない(Windows パスの末尾 `\` の直後に `;` や引用符が来ても壊れない)。代わりに PowerShell のエスケープ文字 `` ` `` を扱う。
  - `command_digests(cmd, shell="bash")` で `PowerShell` ツールは `shell="powershell"` として digest を生成し、文書側の `powershell`/`pwsh`/`ps1` ブロックも同じ規則で照合する。

### 4. `splitter.py` の実行ファイル解決

- `resolved = shutil.which(binary, path=child_env.get("PATH"))` を行い、見つかった場合は `args[0] = resolved` として `subprocess.run` を呼ぶ。
- 見つからない場合は元の `binary` のまま呼び、従来通り `FileNotFoundError` を捕捉してエラーメッセージにする。

### 5. CI(`.github/workflows/test.yml`)

- `on: [push, pull_request]`
- マトリクス:
  - `os`: `[ubuntu-latest, macos-latest, windows-latest]`
  - `python-version`: `["3.8", "3.12"]`
- Windows ジョブでは通常のテストに加えて `PYTHONUTF8=0` での実行ステップを含め、既定コードページ環境でも文字化け・例外が起きないことを継続検証する。
