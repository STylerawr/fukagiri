# Implementation Plan: 文書ルールと検査hook(fukagiri)

**Branch**: `001-writing-rules-hook` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

`docs/reports/` と `docs/plans/` に書かれた `.md` を、ターンの終わりに検査する Claude Code の hook を作る。
ツールの実行は `PostToolUse` と `PostToolUseFailure` で記録し、`Stop` で検査する。
判定はすべて Python 標準ライブラリのスクリプトで行い、Haiku は `fix` モードの文の分割だけに使う。
Haiku の分割は、意味を担う要素を照合してから採用する。

## 判断してほしいこと

- **実機での確認**: この開発環境の `claude` は未ログインで、本物の Haiku を呼べなかった。受け入れ条件の実機確認は、`quickstart.md` の手順2を依頼者の環境で行う必要がある。実装と自動テストは、ここで最後まで進める。
- **Windows ネイティブ**: v1 の対象外に決めた(2026-12-22)。README に書く。
- **プランモードの計画**: v1 では検査しない(research.md の R5)。計画ファイルが対象フォルダの外に置かれるためである。

## Technical Context

**Language/Version**: Python 3.8 以上(開発環境は 3.13、3.8 でもテストする)

**Primary Dependencies**: なし(標準ライブラリのみ)。分割のときだけ `claude` CLI を呼ぶ。

**Storage**: `~/.claude/fukagiri/` の JSON Lines と JSON(data-model.md)

**Testing**: `unittest`(`python3 -m unittest discover -s tests`)

**Target Platform**: Claude Code を動かす macOS、Linux、WSL2。Windows ネイティブは v1 の対象外とし、起動されても終了コード0で終わるだけを保証する(FR-062)。

**Project Type**: CLI(Claude Code の command hook)

**Performance Goals**: `detect` モードで、対象文書1件の検査が1秒未満(SC-006)

**Constraints**: hook は常に終了コード0で終わる。`record` は10秒以内に終わる。

**Scale/Scope**: 1ターンの対象文書は数件、1文書は数百行を想定する。

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 計画での扱い | 判定 |
|---|---|---|
| I. 作業を止めない | 入口で例外をすべて捕まえ、警告して0で終わる。差し戻しは検査が正常に終わったときだけ。 | 適合 |
| II. 機械で判定する | 4つの検査はすべてスクリプトで行う。Haiku は `fix` の分割だけで、長い文をまとめて1回呼ぶ。 | 適合 |
| III. AIの修正を検証する | `meaning.py` で意味を担う要素を数え、1つでも違えば捨てる。 | 適合 |
| IV. 架空の確認を書かせない | 照合の規則は R7 と R8。実機で確認していない動作は「未確認:」と書いた。 | 適合 |
| V. 秘密をログに残さない | 書く前に `redact.py` で伏せる。照合用には digest だけを持つ。権限は700と600。 | 適合 |
| VI. 外部ライブラリなし | 標準ライブラリのみ。3.8 でもテストする。 | 適合 |
| VII. テストを先に書く | tasks では、各機能のテストを実装の前に置く。 | 適合 |

Phase 1 の設計の後にも見直し、違反はなかった。

## Project Structure

### Documentation (this feature)

```text
specs/001-writing-rules-hook/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/cli-and-hooks.md
└── tasks.md             # /speckit-tasks で作る
```

### Source Code (repository root)

```text
.claude/rules/writing-rules.md   # 文書ルールの入口(対象、保存先、スキルを呼ぶ指示)。毎回読まれる
.claude/skills/fukagiri-writing/ # 文書ルールの本体(付録の内容)。文書を書くときに読まれる
hook/                            # 導入先の .claude/hooks/fukagiri/ にそのまま写す
├── fukagiri.py                  # 入口。record / check / stats を振り分け、例外を捕まえる
└── fukagiri_lib/
    ├── config.py                # 設定の読み込みと初期値
    ├── store.py                 # セッションの記録、ターンの状態、保持期間、権限
    ├── redact.py                # 秘密情報を伏せる
    ├── markdown.py              # 検査の対象外(frontmatter、見出し、表、コード、HTMLコメント)を見分ける
    ├── sentences.py             # 文の区切りと文字数
    ├── matching.py              # 「確認方法」の取り出しと実行履歴との照合
    ├── checks.py                # 4つの検査と違反の一覧
    ├── fixer.py                 # 改行の修正(2回実行しても同じ)
    ├── meaning.py               # 意味を担う要素の抽出と比較
    ├── splitter.py              # Haiku の呼び出しと分割の採否
    └── stats.py                 # 集計と表示
examples/
├── settings.json                # settings.json の登録例
└── fukagiri.json                # 設定ファイルの例
tests/
├── test_*.py                    # 機能ごとのテスト
└── fixtures/                    # 文書と hook 入力の例
README.md
```

**Structure Decision**: 導入先にそのまま写せるよう、hook の一式を `hook/` にまとめる。
入口の `fukagiri.py` は、自分のディレクトリを `sys.path` に加えてから `fukagiri_lib` を読む。
そのため、導入先でパッケージのインストールは要らない。

## 処理の流れ

### record

1. `FUKAGIRI_INNER` があれば終わる。
2. 標準入力の JSON を読む。読めなければ警告して終わる。
3. 対象の6つのツールなら、必要な項目を取り出し、伏せ、digest を作り、セッションのファイルに1行追記する。

### check

1. `FUKAGIRI_INNER` があれば終わる。
2. 設定を読み、セッションのファイルからそのターンの記録を集める(data-model.md のターンの状態)。
3. 対象文書を決める。なければ、ターンを閉じて終わる。
4. 各文書を検査する。調査したターンなら「確認方法」の有無も見る(FR-037)。
5. `detect` なら、違反を `systemMessage` にまとめて終わる。
6. `fix` なら、次の順に進める。
   1. 改行をスクリプトで直す。
   2. 長い文があれば Haiku を1回呼び、分割を検証して採否を決める。
   3. ファイルが検査の開始時から変わっていなければ、一時ファイルに書いて置き換える。
   4. 照合できないコマンドか「確認方法」の欠落があり、そのターンの差し戻しが0回なら、差し戻す。
7. 集計を更新し、保持期間を過ぎたログを消す。

## テストの方針

- 受け入れシナリオごとに1つ以上のテストを書く。テスト名に `us1_` などの印を付ける。
- hook の入力は、公式ドキュメントの例に合わせた JSON の fixture を使う。
- Haiku は、`FUKAGIRI_CLAUDE_BIN` で差し替えた偽の実行ファイルで模擬する。成功、意味の変わる分割、失敗、時間切れを用意する。
- 権限、壊れた設定、書き込めないログ、検査中のファイルの変更も、テストで再現する。
- ログの置き場所は `FUKAGIRI_HOME` で差し替え、テストが利用者の `~/.claude` に触れないようにする。

## リスクと対策

| リスク | 対策 |
|---|---|
| hook の入力項目が公式ドキュメントと違う | 欠けた項目は空として扱い、警告して続ける。実機の確認で差を見つける |
| 差し戻し後に `prompt_id` が変わる | `stop_hook_active` が真なら、直前のターンの差し戻し回数を引き継ぐ |
| 正規化の違いで、実行したコマンドが照合されない | 空白と行継続だけを正規化する。誤検知の例をテストに足す |
| Haiku が遅い | `timeout_sec` で打ち切り、改行の修正だけを残す |

## Complexity Tracking

違反がないため、記入しない。
