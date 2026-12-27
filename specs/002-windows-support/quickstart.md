# Quickstart: Windows 環境での動作確認手順

## 1. 自動テスト(模擬入力)

前提: Python 3.8 以上。

```powershell
python -m unittest discover -s tests -v
```

非 UTF-8 既定コードページ(CP932 等)での動作確認:

```powershell
$env:PYTHONUTF8 = "0"
python -m unittest discover -s tests -v
Remove-Item Env:PYTHONUTF8
```

期待する結果: すべてのテストが通り、文字化けや `ResourceWarning` / `PermissionError` が出ない。

## 2. 実機での確認(Windows ネイティブの Claude Code と本物の Haiku)

> 未確認: 以下の実機手順は Windows マシン上で実施する必要がある(Linux 開発環境では未実施)。

前提: Windows ネイティブに Claude Code と Python 3.8 以上が入っており、`claude -p --model haiku` が使えること。

### 準備(PowerShell)

```powershell
$FUKAGIRI = "C:\path\to\fukagiri"
New-Item -ItemType Directory -Force -Path "$env:TEMP\fukagiri-e2e" | Out-Null
Set-Location "$env:TEMP\fukagiri-e2e"
git init -q
New-Item -ItemType Directory -Force -Path .claude\hooks, .claude\rules, .claude\skills, docs\reports, docs\plans, src | Out-Null
Copy-Item -Recurse -Force "$FUKAGIRI\hook" .claude\hooks\fukagiri
Copy-Item -Force "$FUKAGIRI\.claude\rules\writing-rules.md" .claude\rules\writing-rules.md
Copy-Item -Recurse -Force "$FUKAGIRI\.claude\skills\fukagiri-writing" .claude\skills\
Copy-Item -Force "$FUKAGIRI\examples\settings.windows.json" .claude\settings.json
Set-Content -Encoding UTF8 src\auth.py "def legacyLogin(): pass"
```

### 確認A: detect モードの警告と文字化け確認

1. `claude` を起動し、次を頼む。「`src` で `legacyLogin` を調べて、結果を `docs/reports/2026-12-27-test.md` に改行なしで書いて。」
2. 期待: ターンの終わりに `fukagiri:` で始まる日本語の警告が文字化けせず表示され、ファイルは変更されない。

### 確認B: fix モードの改行修正・Haiku 分割・差し戻し

1. `.claude\fukagiri.json` に `{"mode": "fix"}` を書く。
2. 実行していないコマンドを含むレポートと80字超の文を書かせる。
3. 期待:
   - 未実行コマンドを理由に1回だけ差し戻される。
   - ターンを閉じる `Stop` で改行修正・行末スペース追加・本物の Haiku による分割が行われる(`claude.exe` / `claude.cmd` いずれでも動作する)。
   - CRLF ファイルの場合、修正後も CRLF が維持される。

### 確認C: PowerShell ツールとパス揺れの照合

1. Git Bash あり環境および PowerShell ツール有効環境で、コマンド実行と `Grep`/`Glob` を含む調査レポートを書かせる。
2. 期待: 実行済みコマンド(`` ```powershell `` 含む)や `\`/`/`・大文字小文字の違いを含むパスで誤差し戻しが起きない。

### 確認D: 集計とログ

```powershell
Get-ChildItem "$env:USERPROFILE\.claude\fukagiri\sessions"
python .claude\hooks\fukagiri\fukagiri.py stats
```

期待: セッションの `.jsonl` が作られており、`stats` が日本語を文字化けせず表示する。
