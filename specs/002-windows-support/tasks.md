---

description: "Task list for Windows native support (002-windows-support)"
---

# Tasks: Windows ネイティブ環境対応

**Input**: Design documents from `/specs/002-windows-support/`

**Prerequisites**: plan.md, spec.md, contracts/cli-and-hooks.md, quickstart.md

**Tests**: constitution の原則 VII により、テストは必須である。各フェーズのテストを実装の前に書き、失敗を確かめてから実装する。

**Organization**: ユーザーストーリーと依存関係ごとにまとめる。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 別のファイルで、依存がなく並行できる
- **[Story]**: 対応するユーザーストーリー(US1〜US4)

## Phase 1: Foundational (`platform_util.py`)

**⚠️ CRITICAL**: Windows 固有のパス・権限・stdio・置換・予約名の抽象化を先に整備する。

- [X] T001 [P] `tests/test_platform_util.py` に、`configure_stdio`、MSYS パス変換(`/c/...` → `C:\...`)、`normalize_path`、`path_key`(大文字小文字非区別)、`display_relpath`(`/` 区切り)、`sanitize_filename`(Windows 予約名・末尾ドット)、`atomic_replace`(一時的 `PermissionError` リトライ)の単体テストを書く(FR-202、FR-203、FR-206)
- [X] T002 T001 が失敗することを確かめる
- [X] T003 `hook/fukagiri_lib/platform_util.py` を実装する(標準ライブラリのみ、Python 3.8 以上)
- [X] T004 T001 が通ることを確かめる

**Checkpoint**: 基盤ユーティリティのテストがすべて通る

---

## Phase 2: User Story 1 - Windows ネイティブで検査と集計が動く (P1) 🎯 MVP

**Goal**: Windows 環境で `record` / `check`(`detect`) / `stats` が文字化けや `os.fchmod` エラーなしに動き、Windows パス・CRLF・BOM でも正しく判定できる。

- [X] T005 [P] [US1] `tests/test_checks.py` と `tests/test_config.py` に、CRLF 硬改行(`  \r\n`)・CRLF/LF 混在・UTF-8 BOM 付き Markdown(frontmatter 含む)・UTF-8 BOM 付き `fukagiri.json` のテストを追加する(FR-204)
- [X] T006 [P] [US1] `tests/test_store.py`・`tests/test_entry.py`・`tests/test_matching.py` に、Windows 予約名 `session_id`、POSIX 権限スキップ(モック `nt`)、Windows 大文字小文字/MSYS パス照合、クロスプラットフォーム書き込み不能 `FUKAGIRI_HOME` のテストを追加し、旧 `test_windows_native_is_noop` を Windows 動作テストへ置き換える(FR-201、FR-203、FR-206)
- [X] T007 [US1] T005〜T006 が失敗することを確かめる
- [X] T008 [P] [US1] `hook/fukagiri.py` から `os_name == "nt"` ガードを削除し、起動時に `platform_util.configure_stdio()` を呼ぶ(FR-201、FR-202)
- [X] T009 [P] [US1] `hook/fukagiri_lib/store.py` と `hook/fukagiri_lib/stats.py` を `platform_util` 経由へ移行する(`os.fchmod` 除去、`O_BINARY`、`tempfile.mkstemp`、`atomic_replace`、`sanitize_filename`)(FR-206)
- [X] T010 [P] [US1] `hook/fukagiri_lib/config.py` の読み込みを `utf-8-sig` に変更する(FR-204)
- [X] T011 [P] [US1] `hook/fukagiri_lib/checks.py` の行分割で `\r` と先頭 BOM を一貫除去する(FR-204)
- [X] T012 [US1] `hook/fukagiri_lib/hook.py` と `hook/fukagiri_lib/matching.py` のパス解決・配下判定・重複排除・相対パス表示・Grep/Glob 照合を `platform_util` 経由へ移行し、BOM 付き文書と stdin を安全に読む(FR-203、FR-204)
- [X] T013 [US1] Phase 2 までのテストがすべて通ることを確かめる

**Checkpoint**: Windows 相当環境で `record` / `check`(`detect`) / `stats` が動く

---

## Phase 3: User Story 2 - Windows で `fix` モードの自動修正と Haiku 分割が動く (P1)

**Goal**: `fix` モードが CRLF/混在改行・BOM を維持して修正でき、`claude.exe` / `claude.cmd` のどちらでも Haiku 分割を起動できる。

- [X] T014 [P] [US2] `tests/test_fixer.py` と `tests/test_check_fix.py` に、CRLF/LF 混在ファイルの安全な修正、UTF-8 BOM 維持、冪等性のテストを追加する(FR-204)
- [X] T015 [P] [US2] `tests/test_splitter.py` に、`shutil.which` による `.cmd`/実行ファイル解決のテストを追加する(FR-207)
- [X] T016 [US2] T014〜T015 が失敗することを確かめる
- [X] T017 [P] [US2] `hook/fukagiri_lib/fixer.py` と `hook/fukagiri_lib/hook.py` の改行分割・BOM 維持・`_write_if_unchanged`(`set_posix_mode` + `atomic_replace`)を修正する(FR-204、FR-206)
- [X] T018 [P] [US2] `hook/fukagiri_lib/splitter.py` に `shutil.which(binary, path=child_env.get("PATH"))` による実行ファイル解決を追加する(FR-207)
- [X] T019 [US2] Phase 3 までのテストがすべて通ることを確かめる

**Checkpoint**: `fix` モードの自動修正と Haiku 呼び出しが Windows 対応済み

---

## Phase 4: User Story 3 - Windows の `PowerShell` ツールを記録・照合できる (P2)

**Goal**: `PowerShell` ツールによるコマンド実行を記録し、調査ターン判定と「確認方法」の `powershell` / `pwsh` / `ps1` コードブロック照合を行う。

- [X] T020 [P] [US3] `tests/test_record.py`、`tests/test_matching.py`、`tests/test_check_block.py` に、`PowerShell` ツールの記録、調査ターン判定、`powershell`/`pwsh`/`ps1` ブロック照合、バッククォート(`` ` ``)行継続、バックスラッシュを含む Windows パスと `;`/`&&`/`||` の分割、未実行コマンド差し戻しのテストを追加する(FR-205)
- [X] T021 [US3] T020 が失敗することを確かめる
- [X] T022 [P] [US3] `hook/fukagiri_lib/hook.py` の `TOOLS` / `RESEARCH_TOOLS` と `make_exec_record` に `PowerShell` を追加する(FR-205)
- [X] T023 [P] [US3] `hook/fukagiri_lib/matching.py` に `powershell`/`pwsh`/`ps1` ブロック対応、バッククォート行継続、PowerShell 向けコマンド分割・照合を実装する(FR-205)
- [X] T024 [US3] Phase 4 までのテストがすべて通ることを確かめる

**Checkpoint**: `Bash` と `PowerShell` の両ツールで記録・照合が通る

---

## Phase 5: User Story 4 - テスト基盤・CI・設定例・ドキュメント整備 (P2)

**Goal**: 3 OS マトリクス CI で継続検証でき、Windows 利用者が迷わず導入できる設定例とドキュメントを揃える。

- [X] T025 [P] [US4] `tests/helpers.py` の `fake_claude` を Windows で `.cmd` ラッパー生成に対応させ、`tests/test_check_detect.py` の `fake.sh` を `fake_claude` へ統一する(FR-208)
- [X] T026 [P] [US4] `tests/test_store.py`・`tests/test_stats.py`・`tests/test_check_fix.py`・`tests/test_entry.py`・`tests/test_splitter.py`・`tests/test_record.py` の Unix 依存(POSIX 権限アサート、`"/x/b.md"`、最小 `env`、未クローズファイル)をクロスプラットフォーム対応にする(FR-208)
- [X] T027 [P] [US4] `examples/settings.json` の matcher に `PowerShell` を追加し、`examples/settings.windows.json`(`command: "python"`)を新設し、`tests/test_examples.py` に検証テストを追加する(FR-205、FR-207)
- [X] T028 [P] [US4] `.github/workflows/test.yml` を作成する(`ubuntu-latest` / `macos-latest` / `windows-latest` × Python 3.8 / 3.12、Windows は `PYTHONUTF8=0` も実行)(FR-208)
- [X] T029 [P] [US4] `.claude/skills/fukagiri-writing/SKILL.md` に `powershell` コードブロックの案内を追記する(FR-205)
- [X] T030 [US4] `README.md` を更新する(Windows ネイティブ対応、PowerShell 導入手順、`py -3` / Store エイリアス・混在チーム補足、NTFS ACL 制限事項、Windows 実機未確認事項)(FR-206、FR-207、SC-204、SC-205)
- [X] T031 [US4] 全自動テスト(`python3 -m unittest discover -s tests -v`)および `README.md` / `SKILL.md` の `check_format` 0件違反を確認する(SC-201、SC-203、SC-204)
- [X] T032 [US4] ブランチ `002-windows-support` を push し、Pull Request を作成してテスト結果と Windows 実機未確認事項を報告する(constitution 開発の進め方)
