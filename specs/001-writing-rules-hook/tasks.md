---

description: "Task list for fukagiri v1"
---

# Tasks: 文書ルールと検査hook(fukagiri)

**Input**: Design documents from `/specs/001-writing-rules-hook/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli-and-hooks.md, quickstart.md

**Tests**: constitution の原則 VII により、テストは必須である。各機能のテストを実装の前に書き、失敗を確かめてから実装する。

**Organization**: ユーザーストーリーごとにまとめる。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 別のファイルで、依存がなく並行できる
- **[Story]**: 対応するユーザーストーリー(US1〜US5)

## Phase 1: Setup

- [X] T001 plan.md の構成でディレクトリを作る(`hook/fukagiri_lib/`、`tests/fixtures/`、`examples/`)
- [X] T002 [P] `.claude/rules/writing-rules.md` に、引き継ぎ書の付録の文書ルールを置く(FR-001)
- [X] T003 [P] `tests/helpers.py` に、一時ディレクトリの `FUKAGIRI_HOME` とプロジェクトを作り、hook を標準入力つきで動かす補助を書く

---

## Phase 2: Foundational

**⚠️ CRITICAL**: ユーザーストーリーの作業は、この段階が終わってから始める

- [X] T004 [P] `tests/test_config.py` に、初期値、欠けた項目、不正な値、壊れた JSON、`FUKAGIRI_CONFIG` のテストを書く(data-model.md の Config.mode、Config.target_dirs、Config.max_chars、Config.trailing_spaces、Config.model、Config.timeout_sec、Config.log_retention_days、FR-070、FR-071)
- [X] T005 [P] `tests/test_redact.py` に、token、password、secret、APIキー、Bearer、URL内の認証情報、鍵の接頭辞を伏せるテストを書く(FR-081)
- [X] T006 [P] `tests/test_store.py` に、記録の追記、ターンの区切り(`prompt_id` と `turn_seq`)、差し戻し回数、権限700と600、保持期間での削除、壊れた行の読み飛ばしのテストを書く(data-model.md の ExecRecord.prompt_id、ExecRecord.turn_seq、ExecRecord.ok、ExecRecord.digest、TurnState.blocks、TurnState.closed、FR-010〜FR-012、FR-080、FR-082)
- [X] T007 [P] `tests/test_markdown.py` に、frontmatter、見出し、表、コードブロック、HTMLコメントを対象外と判定するテストを書く(FR-035)
- [X] T008 [P] `tests/test_sentences.py` に、句点での区切り(インラインコードと括弧の中では区切らない)と文字数の数え方(URL と `[確認N]` を除き、インラインコードは最大10字)のテストを書く(FR-036)
- [X] T009 T004〜T008 が失敗することを確かめる
- [X] T010 [P] `hook/fukagiri_lib/config.py` を実装する
- [X] T011 [P] `hook/fukagiri_lib/redact.py` を実装する
- [X] T012 [P] `hook/fukagiri_lib/store.py` を実装する(`FUKAGIRI_HOME`、JSON Lines、権限、保持期間)
- [X] T013 [P] `hook/fukagiri_lib/markdown.py` を実装する
- [X] T014 [P] `hook/fukagiri_lib/sentences.py` を実装する
- [X] T015 `tests/test_entry.py` に、入口が `FUKAGIRI_INNER` で何もせず、壊れた入力や内部の例外でも終了コード0で警告だけを出すテストを書く(FR-045、FR-060、FR-061、FR-062)
- [X] T016 `hook/fukagiri.py` の入口を実装する(`record` / `check` / `stats` の振り分け、例外の捕捉)

**Checkpoint**: 基盤のテストがすべて通る

---

## Phase 3: User Story 1 - 書いた文書の違反を知る (P1) 🎯 MVP

**Goal**: `detect` モードで、そのターンに書いた対象文書の違反を警告する

**Independent Test**: 模擬入力で記録と検査を流し、警告が出てファイルが変わらないことを確かめる

- [X] T017 [P] [US1] `tests/test_record.py` に、6つのツールの `PostToolUse` と `PostToolUseFailure` を記録するテストを書く。失敗したコマンドも記録されること、対象外のツールは記録されないこと(FR-010、FR-011)
- [X] T018 [P] [US1] `tests/test_checks.py` に、句点後の改行と文字数の違反を見つけるテストを書く(FR-030、FR-031)
- [X] T019 [P] [US1] `tests/test_check_detect.py` に、us1 の受け入れシナリオ1〜4のテストを書く(FR-020〜FR-022、FR-040、FR-041)
- [X] T020 [US1] T017〜T019 が失敗することを確かめる
- [X] T021 [US1] `hook/fukagiri_lib/store.py` に、ツール入力から ExecRecord を作る処理を足す
- [X] T022 [US1] `hook/fukagiri_lib/checks.py` に、改行と文字数の検査を実装する
- [X] T023 [US1] `hook/fukagiri.py` の `check` に、対象文書の決定と `detect` の警告(`systemMessage`)を実装する

**Checkpoint**: `detect` モードが単独で使える

---

## Phase 4: User Story 2 - 架空の確認を差し戻す (P1)

**Goal**: `fix` モードで、「確認方法」の欠落と照合できないコマンドを差し戻す

**Independent Test**: 模擬の実行履歴と文書で、差し戻しの有無と理由を確かめる

- [X] T024 [P] [US2] `tests/test_matching.py` に、「確認方法」の節の取り出し、`bash` ブロックの行継続と複数コマンド、`&&`・`||`・`;` の区切り、パイプの扱い、ヒアドキュメントのブロック一致、Grep と Glob の3行表記の照合のテストを書く(FR-033、FR-034、FR-038)
- [X] T025 [P] [US2] `tests/test_check_block.py` に、us2 の受け入れシナリオ1〜9と、調査したターンの判定のテストを書く(FR-032、FR-037、FR-049、FR-050)
- [X] T026 [US2] T024〜T025 が失敗することを確かめる
- [X] T027 [US2] `hook/fukagiri_lib/matching.py` を実装する(research.md の R7、R8)
- [X] T028 [US2] `hook/fukagiri_lib/checks.py` に、「確認方法」の欠落と照合の検査を足す
- [X] T029 [US2] `hook/fukagiri.py` の `check` に、差し戻し(`decision: "block"`)と1ターン1回の制限を実装する(data-model.md の TurnState.blocks、TurnState.closed)

**Checkpoint**: US1 と US2 がそれぞれ単独で通る

---

## Phase 5: User Story 3 - 形式の違反を自動で直す (P2)

**Goal**: `fix` モードで、改行をスクリプトで直し、長い文を Haiku で分ける

**Independent Test**: 偽の `claude` で、採用、却下、失敗、時間切れを確かめる

- [X] T030 [P] [US3] `tests/test_fixer.py` に、改行の修正、行末スペース、箇条書きの字下げ、2回実行して同じになることのテストを書く(FR-042、FR-043)
- [X] T031 [P] [US3] `tests/test_meaning.py` に、数値、コード、リンク、参照番号、否定、条件、推量、英単語、太字、「推測:」「未確認:」の変化を見つけるテストを書く(FR-046)
- [X] T032 [P] [US3] `tests/test_splitter.py` に、偽の `claude` で、採用、意味の変わる分割の却下、壊れた応答、失敗、時間切れ、`FUKAGIRI_INNER` と一時ディレクトリでの呼び出しのテストを書く(FR-044、FR-045、FR-047)
- [X] T033 [P] [US3] `tests/test_check_fix.py` に、us3 の受け入れシナリオ1〜6と、検査中のファイルの変更のテストを書く(FR-048)
- [X] T034 [US3] T030〜T033 が失敗することを確かめる
- [X] T035 [P] [US3] `hook/fukagiri_lib/fixer.py` を実装する
- [X] T036 [P] [US3] `hook/fukagiri_lib/meaning.py` を実装する
- [X] T037 [US3] `hook/fukagiri_lib/splitter.py` を実装する(research.md の R6、contracts の「Haiku への依頼」)
- [X] T038 [US3] `hook/fukagiri.py` の `check` に、`fix` の修正と、変更の検出つきの書き込みを足す

---

## Phase 6: User Story 4 - 違反の傾向を見る (P3)

- [X] T039 [P] [US4] `tests/test_stats.py` に、us4 の受け入れシナリオ1〜2と、集計に本文やコマンドが残らないことのテストを書く(FR-090、data-model.md の Stats)
- [X] T040 [US4] T039 が失敗することを確かめる
- [X] T041 [US4] `hook/fukagiri_lib/stats.py` を実装し、`check` から集計を更新する

---

## Phase 7: User Story 5 - 導入して実機で使う (P2)

- [X] T042 [P] [US5] `examples/settings.json` と `examples/fukagiri.json` を置く(FR-002、contracts の登録例)
- [X] T043 [P] [US5] `tests/test_examples.py` に、例のファイルが JSON として読め、登録例のコマンドが入口を指すことのテストを書く
- [X] T044 [US5] `README.md` に、導入手順、設定項目、モードの違い、対象環境(Windows ネイティブは対象外)、実機で未確認の事項を書く(FR-003、FR-062)
- [X] T045 [US5] quickstart.md の手順1を実行し、結果を残す
- [X] T046 [US5] quickstart.md の手順2(実機)を、実行できたかどうかとともに報告する。依頼者の WSL2 環境で 2026-12-23 に実行した

---

## Phase 8: Polish

- [X] T047 Python 3.8 でテストを動かす(research.md の R12)
- [X] T048 [P] `detect` モードの検査時間を、数百行の文書で測る(SC-006)
- [X] T049 [P] fukagiri 自身の検査を、このリポジトリの `docs/reports/` の文書で試す(任意)

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 → US2 → US3 → US4 → US5 → Polish の順に進める。
- US2 は US1 の記録と対象文書の決定を使う。
- US3 は US2 と別のファイルが多いが、`check` の流れを共有するため US2 の後にする。
- 各段階のテストは、同じ段階の実装より前に書く。

## Parallel Example

```text
Phase 2 のテスト: T004、T005、T006、T007、T008 は別ファイルなので並行できる。
Phase 2 の実装: T010〜T014 も並行できる。
```

## Implementation Strategy

1. Phase 1 と 2 を終え、基盤を固める。
2. US1 で `detect` モードを動かし、ここで一度コミットする(MVP)。
3. US2 で差し戻しを足し、US3 で修正を足す。
4. US4、US5、Polish の順に仕上げる。

## Phase 9: Convergence

- [X] T050 fix モードの修正を、すべての文書の検査が終わってから書き込み、途中の例外では何も書き込まないようにする per spec Edge Cases「検査の途中で例外」(partial)
- [X] T051 削除された対象文書を飛ばすときに警告を出す per spec Edge Cases「対象文書が削除された」(partial)
- [X] T052 US5 の受け入れシナリオ3(再帰の防止)に対応するテストに `us5_` の印を付ける per quickstart 手順1、US5/AC3 (partial)
- [X] T053 テスト専用の環境変数 `FUKAGIRI_TEST_RAISE` と `FUKAGIRI_TEST_OS_NAME` を contracts に書く per plan: テストの方針 (unrequested)
- [X] T054 spec の Edge Cases「照合は置き換え前の値で、そのプロセスの中だけで行う」を、data-model の digest の設計に合わせて直す per data-model ExecRecord.digest (contradicts)

## Phase 10: 実機確認の指摘(2026-12-23)

- [X] T055 行末スペースだけの修正も通知し、集計の `fixes_applied.trailing_spaces` に残す per 実機確認 問題1 (partial)
- [X] T056 0件の `grep` の説明を、実機の結果(`PostToolUse`、`ok: true`)に合わせて直す per 実機確認 問題2 (contradicts)
- [X] T057 文書の集計を、ターンを閉じる Stop で1回だけ数える per FR-090、実機確認 問題3 (contradicts)
- [X] T058 差し戻す Stop では整形を書き込まず、Haiku も呼ばない per 実機確認 問題4 (partial)

## Phase 11: detect モードの行末スペース(2026-12-24)

- [X] T059 [US1] 行末の半角スペース2つがない改行を `detect` モードで警告し、集計の `violations.trailing_spaces` に数える per FR-030a、US1/AC5 (missing)
- [X] T060 README の制限の記述を、T059 の動作に合わせて直す per FR-003 (contradicts)
- [X] T061 文書ルールに行末の半角スペース2つの指示を足し、良い例にも付ける per FR-001、FR-030a (missing)

## Phase 12: 文書ルールの分割(2026-12-24)

- [X] T062 `tests/test_examples.py` に、入口の短さ、保存先と検査対象の一致、スキルの frontmatter、重複のなさ、導入手順のテストを足す per FR-001、FR-001a (missing)
- [X] T063 書き方の本体を `.claude/skills/fukagiri-writing/SKILL.md` へ移し、`.claude/rules/writing-rules.md` を入口だけにする per FR-001、FR-001a (missing)
- [X] T064 README と quickstart の導入手順にスキルを足し、呼ばれる割合の測り方を確認Dに書く per FR-003 (partial)
