# Feature Specification: Windows ネイティブ環境対応

**Feature Branch**: `002-windows-support`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Windows環境でも動作するように改修を計画してください。"

## Clarifications

### Session 2026-12-27

- Q: Windows でログディレクトリのアクセス権を `chmod`/`icacls` で制限しますか? → A: 案B。POSIX では従来通り `700`/`600` を強制し、Windows では POSIX 権限処理をスキップして `%USERPROFILE%` の既定 NTFS ACL に委ねる。制限事項として `README.md` と仕様に明記する(FR-206)。
- Q: `.claude/settings.json` の起動コマンドはどうしますか? → A: 案A(壊れにくさ優先)。exec 形式(`command` + `args`)を維持し、macOS/Linux/WSL2 用の `examples/settings.json`(`python3`)と Windows 用の `examples/settings.windows.json`(`python`)を併設する。README に `py -3` や混在チームでの `.claude/settings.local.json` 上書きを案内する(FR-207)。
- Q: Windows の `PowerShell` ツールも対応対象に含めますか? → A: 案A。`Bash` に加えて `PowerShell` ツールも記録、調査ターン判定、コマンド照合の対象に含める(FR-205)。
- Q: CI(GitHub Actions)も今回の改修に含めますか? → A: 含める。`.github/workflows/test.yml` で `ubuntu-latest` / `macos-latest` / `windows-latest` のマトリクス実行を追加する(FR-208)。

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Windows ネイティブで検査と集計が動く(Priority: P1)

Windows ネイティブ環境で Claude Code を使う利用者は、WSL2 を使わずに fukagiri の `record`、`check`(`detect` モード)、`stats` を動かせる。
日本語を含む文書や警告メッセージ、コマンド履歴が CP932 環境でも文字化けや例外なく処理され、Windows のパス形式(`\` 区切り、ドライブ文字の大小差、MSYS `/c/...` 形式)や CRLF 改行でも対象文書の判定と形式検査が正しく動く。

**Why this priority**: v1 では `os.name == "nt"` で即終了しており(`FR-062`)、`os.fchmod` と CP932 の問題で Windows ネイティブでは一切動作しないため、最小実用機能(MVP)として最優先とする。

**Independent Test**: Windows 相当のパス、CRLF 改行、UTF-8 BOM、非 UTF-8 既定コードページ(`PYTHONUTF8=0`)の環境で `record` / `check` / `stats` を実行し、終了コード0で正しい JSON と集計出力が返ることを確かめる。

**Acceptance Scenarios**:

1. **Given** Windows 環境で `mode` が `detect`、**When** `docs/reports/` 配下に違反を含む日本語 Markdown を Write/Edit してターンを終える、**Then** 早期終了せず違反警告が UTF-8 の JSON で出力され、相対パス表示は `/` 区切りで揃う。
2. **Given** `CLAUDE_PROJECT_DIR` と `tool_input.file_path` でドライブ文字やフォルダ名の大文字小文字が異なる、または MSYS 形式(`/c/...`)と Win32 形式(`C:\...`)が混在する、**When** 対象文書判定および Grep/Glob パス照合を行う、**Then** 同一パスとして正しく一致する。
3. **Given** 対象文書が CRLF(`\r\n`)または CRLF/LF 混在、あるいは UTF-8 BOM 付きである、**When** `check_format` と `check_verification` を実行する、**Then** 行末スペース2つの硬改行(`  \r\n`)や frontmatter が誤判定されない。
4. **Given** Windows 環境で `record` や `stats` を実行する、**When** セッションログと集計ファイルを読み書きする、**Then** `os.fchmod` 等の POSIX 専用 API で失敗せず、終了コード0で記録と集計が完了する。

---

### User Story 2 - Windows で `fix` モードの自動修正と Haiku 分割が動く(Priority: P1)

Windows 環境で `mode: "fix"` を設定した利用者は、句点後の改行修正、行末スペース追加、Haiku による長い文の分割、および差し戻しを POSIX 環境と同様に使える。
npm 版(`claude.cmd`)・ネイティブ版(`claude.exe`)のどちらの `claude` CLI でも起動でき、修正後のファイルは元の改行コード(CRLF/LF)と UTF-8 BOM を維持する。

**Why this priority**: `fix` モードの `claude.cmd` 解決失敗と混在改行破損は、Windows での実用性を大きく損なうため P1 とする。

**Independent Test**: Windows 向け `fake_claude.cmd` ラッパーと CRLF / 混在改行 / BOM 付きファイルを使い、`fix` モードの改行修正・分割・上書き保護が通ることを確かめる。

**Acceptance Scenarios**:

1. **Given** `claude` が `PATH` 上に `.cmd` または `.exe` として置かれている、**When** `fix` モードで80字超の文を分割する、**Then** `shutil.which` で実行ファイルが解決され、正常に分割が適用される。
2. **Given** CRLF と LF が混在した文書、または UTF-8 BOM 付きの文書、**When** `fix` モードで改行修正を行う、**Then** 元の優先改行コードと BOM が維持され、2回実行しても結果が変わらない。
3. **Given** 一時ファイルからの `os.replace` 時に一時的なファイルロック(`PermissionError`)が起きる、**When** 短いリトライ後にロックが解除される、**Then** 書き込みが成功する(解除されない場合も警告して終了コード0で終わる)。

---

### User Story 3 - Windows の `PowerShell` ツールを記録・照合できる(Priority: P2)

Git for Windows を使わない、または PowerShell ツールを有効にした Windows 環境の利用者は、Claude Code が `PowerShell` ツールで実行した調査コマンドを `Bash` と同様に記録・照合できる。

**Why this priority**: 2026 年時点の Claude Code は Windows で `PowerShell` ツールを標準の代替シェルとして使用するため、調査ターン判定と「確認方法」照合の抜けを防ぐ必要がある。

**Independent Test**: `PowerShell` ツールの模擬 `PostToolUse` / `PostToolUseFailure` 記録と、```` ```powershell ```` ブロックを含む文書で、照合成功と未実行コマンドの差し戻しを確かめる。

**Acceptance Scenarios**:

1. **Given** `PowerShell` ツールを1回以上実行したターンで、「確認方法」のない文書を書く、**When** `fix` モードでターンを終える、**Then** 調査ターンと判定され「確認方法の欠落」で差し戻される。
2. **Given** `PowerShell` ツールで実行したコマンドを「確認方法」の `powershell` / `pwsh` / `ps1` コードブロックに記載した、**When** 照合する、**Then** 実行済みとして通る(バッククォート `` ` `` による行継続、および `\` を含む Windows パスと `;` / `&&` / `||` の組み合わせを含む)。
3. **Given** `PowerShell` ツールで実行していないコマンドを `powershell` ブロックに記載した、**When** `fix` モードでターンを終える、**Then** 照合できないコマンドとして差し戻される。

---

### User Story 4 - Windows 向け設定例・導入手順・CI で継続検証できる(Priority: P2)

Windows 利用者は `examples/settings.windows.json` と `README.md` の PowerShell 手順に従って導入でき、開発者は GitHub Actions CI の `ubuntu` / `macos` / `windows` マトリクスで全自動テストが通ることを継続確認できる。

**Why this priority**: Windows 固有の回帰(テスト基盤の Unix 依存、CP932、パス処理)は CI なしでは再発しやすいため、導入手順とセットで整備する。

**Independent Test**: `tests/` 全件が Linux / macOS / Windows の Python 3.8 と最新版でパスし、`examples/settings.windows.json` と `README.md` が形式検査・設定テストを通ることを確かめる。

**Acceptance Scenarios**:

1. **Given** `examples/settings.windows.json` と `examples/settings.json`、**When** `tests/test_examples.py` を実行する、**Then** 両方とも有効な JSON で、`PowerShell` を含む matcher と正しい起動コマンド(`python3` / `python`)を持つ。
2. **Given** `.github/workflows/test.yml`、**When** PR または push で実行される、**Then** `ubuntu-latest` / `macos-latest` / `windows-latest` × Python 3.8 / 最新版で `unittest` が実行される。
3. **Given** `README.md`、**When** `check_format` を実行する、**Then** 違反は0件であり、Windows の導入手順・`py -3` の補足・NTFS ACL の制限事項・実機未確認事項が明記されている。

---

### Edge Cases

- `session_id` に Windows 予約デバイス名(`CON`、`NUL`、`PRN`、`AUX`、`COM1`–`9`、`LPT1`–`9`)や末尾ドットが含まれても、安全なファイル名へ変換して書き込める。
- `FUKAGIRI_HOME` が書き込み不能(例: 同名の通常ファイルが存在する)な場合、POSIX・Windows いずれでも警告のみで終了コード0で終わる。
- 対象文書とプロジェクトディレクトリが異なるドライブ(`C:\` と `D:\`)にある場合、`_under` は対象外(`False`)、`_rel` は例外を出さず元のパスを返す。
- 設定ファイル(`.claude/fukagiri.json`)に UTF-8 BOM が付いている場合も正常に読み込める。
- 読み取り専用の対象文書やロック中ファイルへの書き込みに失敗しても、一時ファイルを残さず警告して終了コード0で終わる。
- `PowerShell` ツールの `tool_input` キーは `command` を主とし、万一異なる場合や未確認の挙動は実機確認まで「未確認:」と明記する。

## Requirements *(mandatory)*

### Functional Requirements

- **FR-201**: `hook/fukagiri.py` の `os.name == "nt"` による無処理終了(旧 FR-062 の Windows 対象外ガード)を撤廃し、Windows ネイティブ環境でも `record` / `check` / `stats` を実行しなければならない。
- **FR-202**: `hook/fukagiri.py` は起動時に標準入力・標準出力・標準エラー出力のエンコーディングを UTF-8 に設定し、Windows の非 UTF-8 既定コードページ(CP932 等)でも文字化けや `UnicodeEncodeError` / `UnicodeDecodeError` を起こしてはならない。
- **FR-203**: パスの正規化・配下判定(`_under`)・重複排除(`target_docs`)・Grep/Glob 照合(`search_digest`)は、Windows の大文字小文字非区別(`normcase`)、区切り文字(`\`/`/`)、拡張子大文字(`.MD`)、および Git Bash/MSYS 形式のドライブパス(`/c/...`)を吸収しなければならない。警告メッセージ内の相対パス表示は `/` 区切りに統一する。
- **FR-204**: 改行検査・行末スペース検査・段落判定・改行修正は、CRLF(`\r\n`)および CRLF/LF 混在ファイル、UTF-8 BOM 付きファイルで誤判定や破損を起こさず、修正時に元の優先改行コードと BOM を維持しなければならない。設定ファイルの読み込みは UTF-8 BOM に対応しなければならない。
- **FR-205**: `PowerShell` ツールを `TOOLS`、`RESEARCH_TOOLS`、および `settings.json` の matcher に追加し、`PostToolUse` / `PostToolUseFailure` でコマンドを記録して「確認方法」の `powershell` / `pwsh` / `ps1` コードブロックと照合しなければならない。PowerShell の行継続(`` ` ``)とバックスラッシュを含む Windows パスを正しく扱わなければならない。
- **FR-206**: `store.py`・`stats.py`・`hook.py` の `os.chmod` / `os.fchmod` は POSIX 環境のみで実行し、Windows ではスキップしなければならない。Windows でのファイル追記は `O_BINARY` を併用し、並列ツール実行時の行破損や集計ロストを防ぐため、`store.append` と `stats.update` はサイドカーロックファイル(`.lock`、Windows は `msvcrt.locking`・POSIX は `fcntl.flock`)で排他制御しなければならない。`stats.py` の一時ファイルはユニーク名(`tempfile.mkstemp`)、差し替えは短いリトライ付き `os.replace` とする。Windows では NTFS ACL を自動変更しない旨を制限事項として `README.md` と仕様に明記する。
- **FR-207**: `splitter.py` は `shutil.which` で `claude` 実行ファイル(`.exe` / `.cmd`)を解決して起動しなければならない。また、Windows 用の設定例 `examples/settings.windows.json`(`"command": "python"`)を併設し、`examples/settings.json`(`"command": "python3"`)とともに exec 形式(`args`)を維持しなければならない。
- **FR-208**: `tests/` の Unix 依存(`fake_claude` の shebang 直接実行、`fake.sh`、`chmod` による書き込み禁止、POSIX 権限ビットの無条件アサート、`"/x/b.md"`、未クローズファイル、最小 `env`)を解消し、GitHub Actions(`.github/workflows/test.yml`)で `ubuntu-latest` / `macos-latest` / `windows-latest` × Python 3.8 / 最新版の自動テストを実行できなければならない。
- **FR-209**: 既存原則(外部ライブラリ不使用・Python 3.8 以上・終了コード常に0・秘密情報の伏せ字・POSIX の 700/600 権限)をすべて維持しなければならない。

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-201**: `python -m unittest discover -s tests -v` が `ubuntu-latest`、`macos-latest`、`windows-latest` の Python 3.8 と最新版で全件パスする。
- **SC-202**: Windows CI において `PYTHONUTF8=0` を指定した実行でも、日本語を含む全テストが文字化け・例外なしでパスする。
- **SC-203**: POSIX 環境での既存テスト(権限 700/600、モード維持、全受け入れシナリオ)に回帰がない。
- **SC-204**: `README.md` と `.claude/skills/fukagiri-writing/SKILL.md` が `check_format` で違反0件を維持する。
- **SC-205**: Windows 実機での Claude Code 連携確認手順を `quickstart.md` に整備し、未実施の実機確認項目には「未確認:」を明記する。

## Assumptions

- Windows 利用者は Python 3.8 以上をインストール済みであり、`python`(または `py -3`)で起動できる。
- Windows の既定ログ保存先 `%USERPROFILE%\.claude\fukagiri` はユーザープロファイル既定の NTFS ACL を継承している。
- 実機での確認(Windows ネイティブの Claude Code における Git Bash / PowerShell ツールの入力 JSON、`claude.cmd` への引数渡し、`PYTHONUTF8=0` での対話画面表示)は Linux の開発環境では実行できないため、実装報告時は「未確認:」として区別して記載する(Constitution 原則 IV)。
