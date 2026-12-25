# Research: 文書ルールと検査hook(fukagiri)

**Date**: 2026-12-22

hookの仕様は、Claude Code 公式ドキュメント「Hooks reference」の 2026-12-22 時点の版で確かめた。
取得元は `https://code.claude.com/docs/en/hooks.md` である。
手元の Claude Code は `2.1.355` である。

## R1. ターンの区切り

- Decision: 共通入力の `prompt_id` をターンの識別子に使う。`prompt_id` がない場合は、直前の `Stop` 以降の記録を同じターンとみなす。
- Rationale: `prompt_id` は「処理中の利用者の入力」を表す UUID と書かれている。`Stop` の差し戻しで作業が続いても、同じ入力の処理なので同じ値になると考えられる。
- 実機で確認(2026-12-23、Claude Code 2.1.357): 差し戻し後の続きでも `prompt_id` は変わらなかった。
- Alternatives considered: transcript の解析。transcript は非同期に書かれ、最新のターンを含まないことがあると公式ドキュメントにあるため、採らない。

## R2. 差し戻しの方法と回数の制限

- Decision: `Stop` で `{"decision": "block", "reason": "..."}` を標準出力に出し、終了コード0で終わる。差し戻しの回数は、ターンごとに記録ファイルへ書く。`stop_hook_active` が `true` で、そのターンの回数が1以上なら、差し戻さずに `systemMessage` で警告する。
- Rationale: `decision: "block"` は Claude が止まるのを防ぎ、`reason` を Claude に渡すと公式ドキュメントにある。終了コード2でも差し戻せるが、JSON の方が警告文と分けて出せる。
- Alternatives considered: `stop_hook_active` だけで判定する方法。これだけでは、差し戻し後にツールを使ってから再び止まった場合を区別できないため、回数の記録と併用する。

## R3. 記録するイベントと項目

- Decision: `PostToolUse` と `PostToolUseFailure` に、照合と対象判定に使う6つのツールを登録する。
  - `Bash`: `tool_input.command`、`cwd`
  - `Grep`: `pattern`、`path`、`glob`、`type`
  - `Glob`: `pattern`、`path`
  - `Read`: `file_path`
  - `Write`、`Edit`: `file_path`
- Rationale: `PostToolUseFailure` は、実行を始めたツールが失敗したときに呼ばれる。Bash では、終了したコマンドの `error` の1行目が `Exit code N` になると書かれている。
- 実機で確認(2026-12-23): `grep` の0件(終了コード1)は `PostToolUseFailure` ではなく `PostToolUse` に届き、`ok: true` で記録された。照合は `ok` を使わないので、判定には影響しない。`ok` は「ツールが成功したか」を表し、「見つかったか」ではない。
- Alternatives considered: `PreToolUse` での記録。実行されなかったコマンドも記録してしまうため、採らない。

## R4. サブエージェントのコマンド

- Decision: サブエージェントの記録も、同じセッションの記録として扱う。入力の `agent_id` と `agent_type` は記録に残す。
- Rationale: 設定ファイルの hook はサブエージェントの中でも動き、`PostToolUse` などに `agent_id` が付くと公式ドキュメントにある。
- 実機で確認(2026-12-23): サブエージェントの `session_id` と `prompt_id` は親と同じで、コマンドは親のターンの記録に入り、照合も通った。

## R5. プランモードの計画

- Decision: v1 では検査しない。
- Rationale: プランモードの計画は `ExitPlanMode` が書くファイルで、置き場所は `planFilePath` で渡される。例では `.../plans/refactor-auth.md` であり、`docs/plans/` の下ではない。そのため、対象フォルダの規則に当てはまらない。
- 未確認: 実際の `planFilePath` の場所。対象フォルダの下に置かれる設定がある場合は、v2 で `ExitPlanMode` の `PostToolUse` を対象に加える。

## R6. Haiku の呼び出しと再帰の防止

- Decision: `claude -p --model haiku --tools "" --no-session-persistence` を `subprocess` で呼ぶ。プロンプトは標準入力で渡す。環境変数 `FUKAGIRI_INNER=1` を付け、作業ディレクトリは一時ディレクトリにする。hook は `FUKAGIRI_INNER` があれば何もせずに終わる。
- Rationale: 内側の `claude` も hook を読むため、目印がないと再帰する。一時ディレクトリで動かすと、利用者のプロジェクトの `CLAUDE.md` や `.claude/rules/` を読まない。
- Alternatives considered: `--bare`。hook を読まなくなるが、OAuth の認証情報を読まないとヘルプにあるため、サブスクリプションの利用者が使えなくなる。採らない。
- 確認できたこと: この開発環境では `claude` が未ログインで、本物の Haiku を呼べなかった。受け入れ条件の実機確認は、依頼者の環境で `quickstart.md` の手順で行う。

## R7. 照合の正規化

- Decision: 次の順で比べる。
  1. 行末の `\` と改行をつなぎ、連続する空白を1つにし、前後の空白を除く。
  2. 文書の1行が、実行したコマンドの全体と一致すれば通す。
  3. 実行したコマンドを、引用符と `$( )` の外にある `&&`、`||`、`;`、改行で分け、どれかと一致すれば通す(FR-038)。
  4. 文書のコードブロック全体が、複数行の実行コマンドと一致すれば、ブロックごと通す。
- Rationale: 依頼者の決定(FR-038)に合わせ、パイプの省略は通さない。ヒアドキュメントのような複数行のコマンドは4で扱う。
- 空行と `#` で始まる行は照合しない。行頭の `$ ` は取り除く。

## R8. Grep と Glob の3行表記

- Decision: 「確認方法」の中で、`パターン:`、`パス:`、`絞り込み:` の行がまとまっている箇所を1件として読む。Grep は `pattern`、`path`、`glob` または `type` と比べる。Glob は `pattern` と `path` と比べ、`絞り込み` があれば一致しないとする。
- パスは、記録時の `cwd` を基準に絶対パスにしてから比べる。省いた行は「指定しなかった」とみなす。

## R9. ログの置き場所と形式

- Decision: `~/.claude/fukagiri/` に置く。ディレクトリは700、ファイルは600にする。
  - `sessions/<session_id>.jsonl`: 実行記録とターンの状態。1行1件。
  - `stats.json`: 件数だけの集計。
- Rationale: 引き継ぎ書は名前を変えてよいとしている。プロジェクト名にそろえる。JSON Lines は追記だけで書け、壊れた行があっても飛ばせる。
- 保持日数を過ぎた `sessions/*.jsonl` は、`Stop` のたびに消す。

## R10. 設定ファイル

- Decision: プロジェクトの `.claude/fukagiri.json` を読む。環境変数 `FUKAGIRI_CONFIG` があれば、そのパスを読む。形式は JSON とする。
- Rationale: 標準ライブラリで読めるのは JSON である。TOML は 3.11 からなので、3.8 では使えない。

## R11. 文書ルールの読み込み

- Decision: 入口の数行を `.claude/rules/writing-rules.md` に、書き方の本体をスキル `.claude/skills/fukagiri-writing/SKILL.md` に置く(2026-12-24 に変更)。
- 変更前: 全文を `.claude/rules/writing-rules.md` に置いていた。自動で読まれることだけを理由にし、スキルとは比べていなかった。
- Rationale: 公式ドキュメント(2026-12-24 時点)の次の記述に基づく。
  - 「memory」: `paths` のない rules は起動時に読み込まれる。いつも文脈に要るわけではない指示には、スキルを使う。
  - 「skills」: 普段は説明文だけが文脈に入り、本文は呼ばれたときに入る。
  - 「features-overview」: 説明が曖昧だと、Claude が役立つスキルを見落とすことがある。
- 入口を残す理由: hook は `docs/reports/` と `docs/plans/` の文書だけを検査する。保存先までスキルに移すと、スキルが呼ばれなかったときに文書が別の場所へ置かれ、検査も働かない。
- 失うもの: 書き方の全文が必ず読まれる確実さ。hook は、結論を先に書くことや根拠の付け方を検査しない。
- Alternatives considered:
  - スキルだけにする。上の「入口を残す理由」により採らない。
  - `paths` 付きの rules にする。Read、Write、Edit が一致するファイルを扱ったときに読み込まれる。推測: 新しい文書の Write では本文がもう書かれているため、最初の版に間に合わない。
  - スキルを読むまで `PreToolUse` で Write を止める。違反を見つけたときだけ止めるという constitution の原則Iに反するため、採らない。
- 未確認: 本物のモデルが、入口の指示に従ってスキルを呼ぶ割合。quickstart.md の確認Dで測る。

## R12. Python 3.8 での確認

- Decision: テストは開発環境の Python 3.13 と、`uv` で入れた Python 3.8 の両方で動かす。
- Rationale: 3.9 以降の機能(`str.removeprefix`、`list[str]` の型表記など)を誤って使うのを防ぐ。
