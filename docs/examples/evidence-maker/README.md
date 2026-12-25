# Before / After: EvidenceMaker の README

同じ文書を fukagiri の文書ルールで書き直すと、書式の違反は**27件から0件**になりました。  
行の区切りが見えるようになり、注意点や条件を拾い読みできます。

題材は、[EvidenceMaker の README](https://github.com/STylerawr/evidence-maker/blob/aa65baf1d5d55103bda6ace71022d79d5e078920/README.md) です。  
fukagiri の本来の対象は調査レポートや設計案で、README は初期設定では検査しません。  
ここでは、見比べやすい題材として使いました。

全文は、[左右に並べた比較ページ](https://stylerawr.github.io/fukagiri/compare/)で見比べられます。

## 3つの段階

| 段階 | 全文 | 句点の後の改行 | 行末スペース | 80字超の文 | 合計 |
|---|---|---|---|---|---|
| Before(元の文書) | [`before.md`](before.md) | 5 | 19 | 3 | **27** |
| スクリプトの整形だけ | [`formatted.md`](formatted.md) | 0 | 0 | 3 | **3** |
| After(文書ルールで書き直し) | [`after.md`](after.md) | 0 | 0 | 0 | **0** |

- スクリプトの整形は、`fix` モードの処理のうち、AI を使わない部分です。  
  改行と行末スペースだけを直し、言葉は変えません。
- `fix` モードは、残った80字超の文を Haiku で分割しようとします。  
  この比較では Haiku を動かしていません。
- 構成まで変わるのは、文書ルールに沿って書き直したときだけです。

## 書き直しで変えた点

| 節 | Before | After |
|---|---|---|
| ビルドと実行 | 常駐、初回起動、テストの説明が段落で続く | 箇条書きと、確認方法の表に分けた |
| テストモード | 「通常は設定しない」が最後にある | 先頭に移した |
| Mac の権限 | 再取得の手順が同じ節に続く | 小見出しを付けた |
| 既知の制限 | 3つの制限が長い箇条書きに入る | 制限ごとに見出しを付け、対処と条件を分けた |
| ファイル | 保存先を文章で説明 | 表にした |

## After の作り方

- 書き直したのは、Claude Code 上の Claude Opus 5.6(`claude-opus-5-6`)です。
- `fukagiri-writing` スキルを読み込み、元の事実を変えずに全文を書き直させました。
- 検査の内容を知った状態で書いています。  
  何も指示しないときの平均的な効果を示すものではありません。

## 注意

- 3つの全文にある相対リンクは、元のリポジトリを指すため、ここでは開けません。
- 全文を変えたら、`python3 docs/compare/build.py` で比較ページを作り直してください。
- 検査は書式だけを見ます。  
  意味が保たれているかは、全文を見比べて確かめてください。

## 確認方法

リポジトリのルートで次のコマンドを実行すると、件数を再現できます。

```bash
PYTHONPATH=hook python3 -c '
from collections import Counter
from fukagiri_lib.checks import check_format
for name in ("before", "formatted", "after"):
    path = "docs/examples/evidence-maker/{}.md".format(name)
    found = check_format(open(path, encoding="utf-8").read(), 80)
    print(name, len(found), dict(Counter(v.rule for v in found)))'
```

```text
before 27 {'newline': 5, 'trailing_spaces': 19, 'length': 3}
formatted 3 {'length': 3}
after 0 {}
```

`newline` は句点の後の改行、`trailing_spaces` は行末スペース、`length` は80字超の文です。
