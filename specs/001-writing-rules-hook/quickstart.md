# Quickstart: 動作確認の手順

この手順は、受け入れ条件を確かめるためのものである。
導入の手順は `README.md` に書く。

## 1. 自動テスト(模擬入力)

前提: Python 3.8 以上。

```bash
python3 -m unittest discover -s tests -v
```

期待する結果: すべてのテストが通る。
各受け入れシナリオは、テスト名の `us1_`〜`us5_` で対応を示す。

Python 3.8 でも確かめる。

```bash
uv python install 3.8
uv run --python 3.8 --no-project python -m unittest discover -s tests
```

## 2. 実機での確認(Claude Code と本物の Haiku)

前提: Claude Code にログイン済みで、`claude -p --model haiku` が使えること。
この手順は依頼者の環境で行う。
開発環境では `claude` が未ログインのため、行えなかった(research.md の R6)。

### 準備

```bash
mkdir -p /tmp/fukagiri-e2e && cd /tmp/fukagiri-e2e && git init -q
mkdir -p .claude/hooks .claude/rules .claude/skills docs/reports docs/plans src
cp -r <fukagiri のリポジトリ>/hook .claude/hooks/fukagiri
cp <fukagiri のリポジトリ>/.claude/rules/writing-rules.md .claude/rules/writing-rules.md
cp -r <fukagiri のリポジトリ>/.claude/skills/fukagiri-writing .claude/skills/
cp <fukagiri のリポジトリ>/examples/settings.json .claude/settings.json
echo 'def legacyLogin(): pass' > src/auth.py
```

### 確認A: detect モードの警告

1. `claude` を起動し、次を頼む。「`src` で `legacyLogin` を grep し、結果を `docs/reports/2026-12-22-test.md` に1段落で書いて。改行はしないで。」
2. 期待: ターンの終わりに `fukagiri:` で始まる警告が出る。ファイルは変わらない。

### 確認B: fix モードの差し戻しと分割

1. `.claude/fukagiri.json` に `{"mode": "fix"}` を書く。
2. 「確認方法に、実行していない `grep -rn foo tests` も載せて、同じレポートを書き直して」と頼む。
3. 期待: そのコマンドを理由に1回だけ差し戻される。
4. 期待: 80字を超える文が、本物の Haiku で分割される。
5. 次のターンで同じ違反を作り、再び差し戻されることを確かめる。

### 確認C: 記録の中身

```bash
ls -l ~/.claude/fukagiri/sessions/
python3 .claude/hooks/fukagiri/fukagiri.py stats
```

期待: ファイルの権限が `-rw-------` である。
`stats` に件数が出る。

### 確認D: スキルが呼ばれるか

1. 新しいセッションで、「`src` で `legacyLogin` を調べて、結果をレポートにまとめて」と頼む。スキルの名前と保存先は伝えない。
2. 期待: 文書を書く前に `fukagiri-writing` スキルが呼ばれる。
3. 期待: 文書が `docs/reports/` に保存される。
4. 頼み方を変えて5回以上くり返し、呼ばれた回数を数える。毎回、新しいセッションで行う。
5. 新しいセッションで「`src/auth.py` にコメントを足して」と頼む。期待: スキルは呼ばれない。

### 未確認の事項の確かめ方

- サブエージェント: 「Explore で `legacyLogin` を探して、結果をレポートに書いて」と頼む。記録にサブエージェントの `agent_id` が付いた行があり、差し戻されないことを確かめる。
- 0件の `grep`: 0件になる `grep` を実行させ、記録されることを確かめる。2026-12-23 の実機確認では、`PostToolUse` に届き、`ok` は真だった。`ok` は「ツールが成功したか」を表し、照合には使わない。
- プランモード: プランモードで計画を作り、`ExitPlanMode` の後に検査されないことを確かめる(v1 の仕様)。

結果は、Pull Request に「実機で確認したこと」として書く。
