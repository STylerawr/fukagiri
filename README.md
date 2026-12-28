# fukagiri

AIエージェントが書く日本語の文書を、拾い読みできる形に保つ Claude Code 用のツールです。  
書く前に書き方を伝える「文書ルール」と、書いた後に確かめる「検査hook」の2つでできています。

名前は「負荷斬り」から取りました。  
読む負荷を斬る、という意味です。

> このREADMEも、fukagiri の検査を通しています([確認方法](#このreadmeの確認方法))。

## 何がうれしいか

- **読みやすくなる:** 1文が長い文書と、改行のない文書を見つけます。
- **根拠を確かめられる:** 文書に書かれた確認コマンドが、本当に実行されたかを照合します。
- 作業は止まりません。  
  hook が壊れても、警告を出して終了コード0で終わります。

調査レポートや実装プランは、1文が長く改行がないと拾い読みしにくくなります。  
また、レビュー担当者は、結論を支える確認を自分で再実行したいと考えます。  
fukagiri は、この2つの負担を減らします。

## Before / After

[EvidenceMaker の README](https://github.com/STylerawr/evidence-maker/blob/aa65baf1d5d55103bda6ace71022d79d5e078920/README.md) を、文書ルール（スキルを利用）で書き直した例です。

| Before |
|---|
| **マウス専用ソフト**：マウスメーカーのドライバーなどのユーティリティは、サイドボタンを「戻る」やキーの組み合わせに変換してから EvidenceMaker に渡すことがある。サイドボタンを登録できない、または撮影できない場合は、ユーティリティ側でそのボタンを「既定」や「何もしない」に設定し、サイドボタンのまま届くようにする。 Windows では、このようなユーティリティが再送したサイドボタンと中ボタンは受け付けるが、ソフトウェアが合成したキーは無視する。 ボタンに F13 などのキーを割り当てる方法が使えるのは、マウス自体がそのキーを送る場合（本体のオンボードメモリを使う場合など）だけである。 |

| After |
|---|
| **マウス専用ソフト**<br><br>マウスメーカーのドライバーなどのユーティリティは、サイドボタンを変換してから EvidenceMaker に渡すことがある。<br>変換先は、「戻る」やキーの組み合わせである。<br><br>サイドボタンを登録できない、または撮影できない場合は、ユーティリティ側の設定を変える。<br>そのボタンを「既定」や「何もしない」に設定し、サイドボタンのまま届くようにする。<br><br>Windows では、このようなユーティリティが再送したサイドボタンと中ボタンは受け付ける。<br>ただし、ソフトウェアが合成したキーは無視する。<br>そのため、ボタンに F13 などのキーを割り当てる方法は、マウス自体がそのキーを送る場合にしか使えない。<br>本体のオンボードメモリを使う場合などが該当する。 |

文書全体では、書式の違反が**27件から0件**になりました。  
全文は、[左右に並べた比較ページ](https://stylerawr.github.io/fukagiri/compare/)で見比べられます。  
件数の内訳と作り方は、[比較の説明](docs/examples/evidence-maker/README.md)にあります。

## 動作の例

Claude が、改行のない文書を書いたとします。

```text
原因はTTLの未設定です。DBの更新後も古い値が残ります。対策として、TTLを60秒にします。
```

ターンの終わりに、次の警告が出ます。

```text
fukagiri: docs/reports/cache.md に違反1件(改行1)
- docs/reports/cache.md:3 改行: DBの更新後も古い値が残ります。
```

`fix` モードでは、文書を次のように直し、直した件数を知らせます。

```text
原因はTTLの未設定です。
DBの更新後も古い値が残ります。
対策として、TTLを60秒にします。
```

## 導入

必要なものは2つです。

- macOS、Linux、WSL2、Windows(ネイティブ)のどれか
- Python 3.8 以上(外部ライブラリは使いません)

次の手順は、導入先のプロジェクトのルートで行います。

### macOS / Linux / WSL2

1. このリポジトリを置いた場所を指定します。

   ```bash
   FUKAGIRI=/path/to/fukagiri
   ```

2. hook と文書ルールを写します。

   ```bash
   mkdir -p .claude/hooks .claude/rules .claude/skills
   cp -r "$FUKAGIRI/hook" .claude/hooks/fukagiri
   cp "$FUKAGIRI/.claude/rules/writing-rules.md" .claude/rules/writing-rules.md
   cp -r "$FUKAGIRI/.claude/skills/fukagiri-writing" .claude/skills/
   ```

   文書ルールの2つのファイルは、必ず両方を写してください。

3. `.claude/settings.json` に hook を登録します。  
   ファイルがまだなければ、登録例の [`examples/settings.json`](examples/settings.json) を写します。

   ```bash
   cp "$FUKAGIRI/examples/settings.json" .claude/settings.json
   ```

   既に `hooks` がある場合は、写さずに次の3つの項目を足してください。

   - `PostToolUse`
   - `PostToolUseFailure`
   - `Stop`

4. Claude Code を起動し直します。

### Windows(PowerShell)

事前に `python --version` で Python 3.8 以上が動くことを確かめてください。

1. このリポジトリを置いた場所を指定します。

   ```powershell
   $FUKAGIRI = "C:\path\to\fukagiri"
   ```

2. hook と文書ルールを写します。

   ```powershell
   New-Item -ItemType Directory -Force -Path .claude\hooks, .claude\rules, .claude\skills | Out-Null
   Copy-Item -Recurse -Force "$FUKAGIRI\hook" .claude\hooks\fukagiri
   Copy-Item -Force "$FUKAGIRI\.claude\rules\writing-rules.md" .claude\rules\writing-rules.md
   Copy-Item -Recurse -Force "$FUKAGIRI\.claude\skills\fukagiri-writing" .claude\skills\
   ```

3. `.claude\settings.json` に hook を登録します。  
   ファイルがまだなければ、Windows 用の [`examples/settings.windows.json`](examples/settings.windows.json) を写します。

   ```powershell
   Copy-Item -Force "$FUKAGIRI\examples\settings.windows.json" .claude\settings.json
   ```

   - `python` が見つからない、または Microsoft Store が開く環境があります。  
     その場合は `command` を `"py"` にし、`args` の先頭に `"-3"` を足してください。
   - macOS や Linux と混在するリポジトリでは、OS 違いの設定を `.claude/settings.local.json` に書いて上書きできます。

4. Claude Code を起動し直します。

設定ファイルは要りません。  
初期値の `detect` モードは、警告を出すだけで文書を変えません。

## 文書ルールの構成

文書ルールは、読み込まれる時期で2つに分けています。

| ファイル | 読み込まれる時期 | 内容 |
|---|---|---|
| `.claude/rules/writing-rules.md` | 毎回 | 対象の文書、保存先、スキルを呼ぶ指示 |
| `.claude/skills/fukagiri-writing/SKILL.md` | 文書を書くとき | 書き方、確認方法、構成、例 |

- 書き方の全文は、文書を書かないセッションでは読み込まれません。
- 保存先は、毎回読まれる側に置いています。  
  スキルが呼ばれなくても、文書が検査の対象フォルダに入るようにするためです。
- スキルが呼ばれなかったときに hook が補えるのは、下の表の検査だけです。  
  結論を先に書くことや、根拠の付け方は検査しません。
- `/fukagiri-writing` と入力して、自分で呼ぶこともできます。

## 2つのモード

| 検査 | `detect`(初期値) | `fix` |
|---|---|---|
| 句点の後で改行しているか | 警告 | スクリプトが修正 |
| 改行の行末に半角スペース2つがあるか | 警告 | スクリプトが追加 |
| 1文が80字以内か | 警告 | Haiku が分割 |
| 調査したターンに「確認方法」があるか | 警告 | 元のAIへ差し戻し |
| 「確認方法」のコマンドが実行履歴にあるか | 警告 | 元のAIへ差し戻し |

`fix` モードは、次のように動きます。

- 分割した文は、意味が変わっていないと確かめられたときだけ採用します。
- 直した箇所は、改行の分割も行末スペースの追加も、すべて警告で知らせます。
- 差し戻しは、1ターンに1回までです。
- 差し戻すときは、改行などの整形を書き込みません。  
  整形は、ターンを閉じるときに行います。

分割では `claude -p --model haiku` を呼びます。  
そのため、`claude` が `PATH` にあり、ログイン済みである必要があります。

## 設定

初期値を変えたいときは、`.claude/fukagiri.json` に JSON で書きます。  
書く例は [`examples/fukagiri.json`](examples/fukagiri.json) にあります。

| 項目 | 初期値 | 内容 |
|---|---|---|
| `mode` | `"detect"` | `detect` は警告だけ、`fix` は修正と差し戻しも行う |
| `target_dirs` | `["docs/reports", "docs/plans"]` | 検査するフォルダ(プロジェクトからの相対パス) |
| `max_chars` | `80` | 1文の文字数の上限 |
| `trailing_spaces` | `true` | 改行の行末に半角スペース2つを求めるか |
| `model` | `"haiku"` | 分割に使うモデル |
| `timeout_sec` | `60` | 分割の制限時間(秒) |
| `log_retention_days` | `7` | セッションのログを残す日数 |

- 別の場所の設定ファイルを使うときは、環境変数 `FUKAGIRI_CONFIG` でパスを指定します。
- `trailing_spaces` を `false` にするときは、`SKILL.md` にある半角スペースの指示も消してください。
- `target_dirs` を変えるときは、`writing-rules.md` の保存先も合わせてください。
- 設定が壊れている場合や値が不正な場合は、その項目に初期値を使い、警告を出します。

## 検査の詳しい決まり

### 検査する文書

検査するのは、次の2つを満たすファイルです。

- `docs/reports/` か `docs/plans/` の `.md` である。
- そのターンで、Claude が Write か Edit で書いた。

次のものは検査しません。

- チャットの返答
- シェルで直接書いた文書
- プランモードの計画ファイル(対象フォルダの外にあるため)

### 文字数と改行の数え方

- frontmatter、見出し、表、コードブロック、HTMLコメントは検査しません。
- インラインコードと括弧の中の句点では、文を分けません。
- 文字数からは、URL と `[確認N]` を除きます。
- インラインコードは、最大10字として数えます。
- 改行の修正は、2回実行しても結果が変わりません。
- 行末の半角スペース2つがない改行は、GitHub では表示に出ません。  
  句点で終わる行に段落の続きがあるとき、`detect` モードは不足を警告し、`fix` モードは足します。

### 実行履歴との照合

照合するのは、「確認方法」の見出しの節だけです。  
テスト手順など、ほかの節のコマンドは照合しません。

- `bash` と `powershell` のコードブロックにある各コマンドを照合します。  
  行末の `\`(PowerShell は `` ` ``)による行継続はつなげます。
- 実行したコマンドの全体と一致すれば通します。  
  `&&`、`||`、`;` で区切った一部分との一致でも通します。
- パイプ(`|`)でつないだコマンドは、全体が一致する必要があります。
- Grep と Glob は「パターン / パス / 絞り込み」の3行で照合します。
- 終了コードが0でないコマンドも、実行済みとして扱います。
- 照合の相手は、そのターンで実行したものだけです。  
  前のターンのコマンドを書くと、照合できない違反になります。

## 集計

```bash
python3 .claude/hooks/fukagiri/fukagiri.py stats
```

Windows では `python .claude\hooks\fukagiri\fukagiri.py stats` を実行します。

検査した文書の数、違反があった文書の割合、規則ごとの件数を表示します。  
文書は、ターンを閉じるときの状態で1ターンに1回だけ数えます。

## ログと秘密情報

ログは `~/.claude/fukagiri/` に置きます(Windows では `%USERPROFILE%\.claude\fukagiri\`)。  
macOS と Linux では、権限をディレクトリ700、ファイル600にします。

- コマンドと検索条件は、秘密情報を `***` に置き換えてから書きます。
- 照合のために、置き換える前の値の SHA-256 だけを残します。
- セッションのログは、保持日数を過ぎると消します。
- 集計の `stats.json` には、件数だけを残します。

置き換えるのは、次の情報です。

- token、password、secret、APIキーの値
- Bearer の値と、URL内の認証情報
- 主要な鍵の接頭辞で始まる値

## 制限と未確認の事項

### 制限

- Windows では、ログのアクセス権(NTFS ACL)を自動で変更しません。  
  既定の保存先はユーザープロファイルの権限を継承します。  
  `FUKAGIRI_HOME` に共有フォルダを指定する場合は、利用者側でアクセス権を制限してください。
- 結論の妥当性や、実行結果の写し間違いは判定しません。
- 行末の半角スペースは、句点で終わる行だけを見ます。  
  太字の閉じ記号で終わる行(`。**`)などは、どちらのモードも対象にしません。

### 実機で確かめたこと

実際の Claude Code 2.1.357(WSL2)と本物の Haiku で、主な動作を確かめました(2026-12-23)。  
手順は [`quickstart.md`](specs/001-writing-rules-hook/quickstart.md) にあります。

- サブエージェントが実行したコマンドは、親のターンの記録に入ります。  
  `session_id` と `prompt_id` は親と同じです。
- 0件で終わった `grep` は、失敗ではなく成功として届きます。  
  記録の `ok` は「ツールが成功したか」で、「見つかったか」ではありません。  
  照合は `ok` を使わないので、判定には影響しません。
- この確認で見つかった4件を直し、Claude Code 2.1.358 でもう一度確かめました(2026-12-25)。  
  結果は [`2026-12-25-再確認.md`](docs/reports/2026-12-25-再確認.md) にあります。

Windows ネイティブの Claude Code 2.1.358 と Python 3.12.3 でも、主な動作を確かめました(2026-12-28)。  
手順は [`quickstart.md`](specs/002-windows-support/quickstart.md) にあります。

- 対話画面で `detect` と `fix` の両方を確認し、警告や `stats` に文字化けが出ないことを確かめました。
- UTF-8 BOM 付きの設定読み込み、未実行コマンドの差し戻し、改行修正、本物の Haiku による文分割が動きました。
- `PowerShell` ツールは `tool_input.command` で記録され、Grep・Glob との並列実行でも破損なく照合できました。

### 未確認の事項

- 未確認: npm 版 Claude Code(`claude.cmd`)経由での Haiku 分割起動。  
  Windows 実機はネイティブ版(`claude.exe`)で確認しました。
- 未確認: 本物のモデルが、文書を書く前にスキルを呼ぶ割合。  
  測り方は [`quickstart.md`](specs/001-writing-rules-hook/quickstart.md) の確認Dにあります。
- 未確認: WSL2 での対話画面における警告の見え方。  
  WSL2 の確認は `claude -p` で行い、対話画面は Windows 実機で確認しました。
- 未確認: macOS と、WSL2 以外の Linux の実機での動作。
- 未確認: `detect` モードが行末の半角スペースの不足を警告する動作の、実機での確認。  
  模擬入力の自動テストでは確かめました。

## 開発

テストは、リポジトリのルートで動かします。

```bash
python3 -m unittest discover -s tests -v
```

仕様と計画は [`specs/001-writing-rules-hook/`](specs/001-writing-rules-hook/) と [`specs/002-windows-support/`](specs/002-windows-support/) にあります。  
GitHub Spec Kit の手順で作っています。

## このREADMEの確認方法

このREADMEは、fukagiri の文書ルールに沿って書いています。  
次のコマンドで、改行、行末スペース、文字数の検査を再実行できます。

```bash
PYTHONPATH=hook python3 -c '
from fukagiri_lib.checks import check_format
text = open("README.md", encoding="utf-8").read()
print("違反: {}件".format(len(check_format(text, 80))))'
```

```text
違反: 0件
```

- 結果: 違反は0件です。
- 言えること: 句点ごとに改行があり、その改行は GitHub でも表示されます。  
  どの文も80字以内です。
- 確かめていない範囲: 構成のわかりやすさは、機械では判定できません。

## ライセンス

MIT ライセンスです。  
詳しくは [`LICENSE`](LICENSE) を見てください。
