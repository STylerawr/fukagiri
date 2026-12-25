# Before / After: EvidenceMaker の README

同じ文書を fukagiri の文書ルールで書き直すと、書式の違反は**27件から0件**になりました。  
行の区切りが見えるようになり、注意点や条件を拾い読みできます。

題材は、[EvidenceMaker の README](https://github.com/STylerawr/evidence-maker/blob/aa65baf1d5d55103bda6ace71022d79d5e078920/README.md) です。  
fukagiri の本来の対象は調査レポートや設計案で、README は初期設定では検査しません。  
ここでは、見比べやすい題材として使いました。

全文は、[左右に並べた比較ページ](https://stylerawr.github.io/fukagiri/compare/)で見比べられます。

## 2つの経路

fukagiri が文書を良くする経路は2つあります。  
この比較では、同じ Before に別々に適用しました。  
After は、hook で直した文書の続きではありません。

| 経路 | 働く時期 | 直す主体 | 変わるもの |
|---|---|---|---|
| 検査 hook(`fix` モード) | 書いた後 | スクリプトと Haiku | 改行、行末スペース、長い文の分割 |
| 文書ルール | 書くとき | 文書を書く AI | 箇条書き、表、見出し、順序も含む全体 |

| 経路 | 文書 | 句点の後の改行 | 行末スペース | 80字超の文 | 合計 |
|---|---|---|---|---|---|
| なし | [Before](before.md) | 5 | 19 | 3 | **27** |
| 検査 hook | [整形だけ](formatted.md) | 0 | 0 | 3 | **3** |
| 検査 hook | [整形 + Haiku の分割](haiku.md) | 0 | 0 | 2 | **2** |
| 文書ルール（スキルを利用） | [After](after.md) | 0 | 0 | 0 | **0** |

### 検査 hook で直した場合

- 整形は AI を使わず、改行と行末スペースだけを直します。  
  言葉は変えません。
- Haiku が分割するのは、1行に収まる80字超の文だけです。  
  残った3件のうち、対象は1件です。  
  ほかの2件は文の途中で改行されているため、対象になりません。
- 「整形 + Haiku の分割」は、本物の Haiku の出力です(2026-12-25)。  
  `fix` モードと同じ処理を `docs/compare/haiku.py` から呼びました。

### 文書ルール（スキルを利用）で書き直した場合

- 書く AI が、並列の項目を箇条書きにするなど、構成から変えます。  
  After に Haiku は使っていません。
- 普段は、AI が新しい文書を書くときに文書ルールが働きます。  
  ここでは比較のため、既存の文書を書き直させました。

## 書き直しで変えた点

| 節 | Before | After |
|---|---|---|
| ビルドと実行 | 常駐、初回起動、テストの説明が続く | テストを小見出しに分けた |
| テストモード | 変わる動作を1文で説明 | 2項目の箇条書きにした |
| 既知の制限 | 3つの制限が長い箇条書きに入る | 制限ごとに見出しを付けた |
| ライセンス | 同梱ファイルを1文で説明 | 配布物ごとの箇条書きにした |

## After の作り方

- 書き直したのは、Claude Sonnet 5.6(`claude-sonnet-5-6`、effort は Medium)です。  
  Claude Code のサブエージェントとして、新しい文脈で動かしました。
- `fukagiri-writing` スキルを呼ばせ、次の条件を付けました。
  - 事実、数値、リンク、コマンドを変えず、情報も削らない。
  - 「結論」や「確認方法」の節を足さない。
  - スキルと元の文書以外は読まず、検査スクリプトも実行しない。
- 違反の件数は教えていません。  
  1回目の出力を、手直しせずに載せています。
- 1回だけの結果です。  
  同じ指示でも、書き直すたびに文面は変わります。

## 注意

- 4つの全文にある相対リンクは、元のリポジトリを指すため、ここでは開けません。
- 全文を変えたら、`python3 docs/compare/build.py` で比較ページを作り直してください。
- 検査は書式だけを見ます。  
  意味が保たれているかは、全文を見比べて確かめてください。

## 確認方法

リポジトリのルートで次のコマンドを実行すると、件数を再現できます。

```bash
PYTHONPATH=hook python3 -c '
from collections import Counter
from fukagiri_lib.checks import check_format
for name in ("before", "formatted", "haiku", "after"):
    path = "docs/examples/evidence-maker/{}.md".format(name)
    found = check_format(open(path, encoding="utf-8").read(), 80)
    print(name, len(found), dict(Counter(v.rule for v in found)))'
```

```text
before 27 {'newline': 5, 'trailing_spaces': 19, 'length': 3}
formatted 3 {'length': 3}
haiku 2 {'length': 2}
after 0 {}
```

`newline` は句点の後の改行、`trailing_spaces` は行末スペース、`length` は80字超の文です。
