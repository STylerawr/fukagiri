# fukagiri

AIエージェントが書く文書の読む負荷を下げる、Claude Code 用の「文書ルール + 検査hook」です。
名前の fukagiri は「負荷斬り」で、負荷を斬るという意味です。

調査レポートや実装プランは、1文が長く改行がないと拾い読みしにくくなります。
また、レビュー担当者は、結論を支える確認を自分で再実行したいと考えます。
fukagiri は、文書ルールを Claude に読ませ、ターンの終わりに書かれた文書を検査します。

## できること

| 検査 | `detect`(初期値) | `fix` |
|---|---|---|
| 句点の後で改行しているか | 警告 | スクリプトが修正 |
| 1文が80字以内か | 警告 | Haiku が分割し、意味が変わっていなければ採用 |
| 調査したターンに「確認方法」があるか | 警告 | 元のAIへ差し戻し |
| 「確認方法」のコマンドが実行履歴にあるか | 警告 | 元のAIへ差し戻し |

- 検査するのは、`docs/reports/` と `docs/plans/` の `.md` のうち、そのターンで書いたファイルだけです。
- チャットの返答は検査しません。
- 差し戻しは1ターンに1回までです。
- hook が壊れても、作業は止めません。警告を出して終了コード0で終わります。

## 対象の環境

- macOS、Linux、WSL2 で動きます。
- Python 3.8 以上が要ります。外部ライブラリは使いません。
- Windows ネイティブは対象外です。起動されても何もせずに終わり、作業は止めません。

## 導入

導入先のプロジェクトのルートで、次を行います。
`<fukagiri>` は、このリポジトリを置いた場所です。

1. hook と文書ルールを写します。

   ```bash
   mkdir -p .claude/hooks .claude/rules
   cp -r <fukagiri>/hook .claude/hooks/fukagiri
   cp <fukagiri>/.claude/rules/writing-rules.md .claude/rules/writing-rules.md
   ```

2. `.claude/settings.json` に hook を登録します。
   登録例は [`examples/settings.json`](examples/settings.json) です。
   既に `hooks` がある場合は、3つのイベントの項目を足してください。

3. 必要なら、`.claude/fukagiri.json` に設定を書きます。
   例は [`examples/fukagiri.json`](examples/fukagiri.json) です。
   ファイルがなければ、すべて初期値で動きます。

4. Claude Code を起動し直します。

`fix` モードの分割では、`claude -p --model haiku` を呼びます。
そのため、`claude` が `PATH` にあり、ログイン済みである必要があります。

## 設定

`.claude/fukagiri.json` に JSON で書きます。
環境変数 `FUKAGIRI_CONFIG` で別のパスを指定できます。

| 項目 | 初期値 | 内容 |
|---|---|---|
| `mode` | `"detect"` | `detect` は警告だけ、`fix` は修正と差し戻しも行う |
| `target_dirs` | `["docs/reports", "docs/plans"]` | 検査するフォルダ(プロジェクトからの相対パス) |
| `max_chars` | `80` | 1文の文字数の上限 |
| `trailing_spaces` | `true` | 改行に行末の半角スペース2つを付けるか |
| `model` | `"haiku"` | 分割に使うモデル |
| `timeout_sec` | `60` | 分割の制限時間(秒) |
| `log_retention_days` | `7` | セッションのログを残す日数 |

設定が壊れている、または値が不正な場合は、その項目に初期値を使い、警告を出します。

## 文字数と改行の数え方

- frontmatter、見出し、表、コードブロック、HTMLコメントは検査しません。
- インラインコードと括弧の中の句点では、文を分けません。
- 文字数は、URL と `[確認N]` を除いて数えます。インラインコードは最大10字として数えます。
- 改行の修正は、2回実行しても結果が変わりません。

## 実行履歴との照合

「確認方法」の見出しの節だけを照合します。
テスト手順など、ほかの節のコマンドは照合しません。

- `bash` のコードブロックの各コマンドを照合します。行末の `\` の行継続はつなげます。
- 実行したコマンドの全体か、`&&`、`||`、`;` で区切った部分と一致すれば通します。
- パイプ(`|`)でつないだコマンドは、全体が一致する必要があります。
- Grep と Glob は「パターン / パス / 絞り込み」の3行で照合します。
- 終了コードが0でないコマンドも、実行済みとして扱います。
- 照合するのは、そのターンで実行したものだけです。前のターンで実行したコマンドを書くと、差し戻されます。

## 集計

```bash
python3 .claude/hooks/fukagiri/fukagiri.py stats
```

検査した文書の数、違反があった文書の割合、規則ごとの件数を表示します。

## ログと秘密情報

- ログは `~/.claude/fukagiri/` に置きます。ディレクトリは700、ファイルは600です。
- コマンドと検索条件は、token、password、secret、APIキー、Bearer、URL内の認証情報、主要な鍵の接頭辞を `***` に置き換えてから書きます。
- 照合のために、置き換える前の値の SHA-256 だけを残します。
- セッションのログは保持日数を過ぎると消します。集計 `stats.json` には件数だけを残します。

## 既知の制限と未確認の事項

- 未確認: 実際の Claude Code と本物の Haiku での動作。開発環境では `claude` が未ログインで、確認できていません。手順は [`specs/001-writing-rules-hook/quickstart.md`](specs/001-writing-rules-hook/quickstart.md) にあります。
- 未確認: サブエージェントが実行したコマンドが、親のターンの記録に入るか。
- 未確認: `grep` の0件のような失敗が `PostToolUseFailure` に届くか。公式ドキュメントでは届くと読めます。
- プランモードの計画ファイルは、対象フォルダの外にあるため検査しません。
- シェルで直接書いた文書は検査しません。
- 結論の妥当性や、実行結果の写し間違いは判定しません。

## 開発

```bash
python3 -m unittest discover -s tests -v
```

仕様と計画は `specs/001-writing-rules-hook/` にあります。
GitHub Spec Kit の手順で作っています。

## ライセンス

MIT ライセンスです。
詳しくは [`LICENSE`](LICENSE) を見てください。
