# EvidenceMaker

EvidenceMaker は、撮影した画面を PDF にまとめる、Windows と macOS 向けの常駐ツールである。  
キーまたはマウスボタン1つで、アクティブウィンドウを撮影できる。

- 画面の表示：英語が既定で、日本語に切り替えられる。
- 仕様と設計：[specs/001-evidence-capture-tool/](specs/001-evidence-capture-tool/)
- 画面のイメージ：[UI モックアップ](https://stylerawr.github.io/evidence-maker/mockups/html/index.html)  
  日本語表示で描いたもので、実際の画面の見た目とは完全には一致しない。

## 動作要件

- Windows 10（1809 以降）/ 11、または macOS 14 以降
- tkinter を使える Python 3.10 以降  
  `python -c "import tkinter"` が成功すれば使える。  
  Mac の python.org 版インストーラには tkinter が含まれる。

## ビルドと実行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac: source .venv/bin/activate
pip install .                          # 開発用: pip install -e ".[dev]"
python -m evidencemaker                # Windows でコンソールを出さない場合: pythonw -m evidencemaker
```

- アプリは、タスクトレイ（Windows）またはメニューバー（Mac）に常駐する。
- 初回起動時は初期設定の画面が開く。  
  撮影キーを登録して保存する。
- 同時に起動できるのは1つだけである。

Windows では、ショートカットを作るとコンソールウィンドウなしで起動できる。  
リンク先は次のとおりにする。

```text
C:\path\to\evidence-maker\.venv\Scripts\pythonw.exe -m evidencemaker
```

### テスト

| 対象 | 確認方法 |
| --- | --- |
| ロジック層 | `pytest tests/unit` を実行する |
| OS に依存する挙動 | [quickstart.md](specs/001-evidence-capture-tool/quickstart.md) のシナリオに沿って手動で確認する |
| Windows の自動確認 | `tools\win_scenarios.py` と、デスクトップを操作するエージェント向けの確認手順書を使う |

- Windows では、`pytest` を**管理者として起動したターミナル**で実行する。  
  シンボリックリンクを作るテストが1つあり、管理者権限がないと作成できないためである。
- Windows の自動確認は、`quickstart.md` の「Automated checks on Windows (test mode)」を参照。

### テストモード

自動確認のためだけのモードである。  
**通常の利用では設定しないこと。**

環境変数 `EVIDENCEMAKER_TEST_MODE=1` を設定すると、次の動作が加わる。

- ソフトウェアが合成したキーとクリックも受け付ける（Windows）。
- 各 PNG の保存時刻を、設定フォルダの `timing.log` に記録する。

## Mac の権限

「システム設定」→「プライバシーとセキュリティ」で、次の2つの権限が必要である。

- **画面収録**：ウィンドウを撮影するために使う。
- **アクセシビリティ**：撮影キーを検知し、そのキーが他のアプリに届かないようにするために使う。

許可した後は、EvidenceMaker を終了して起動し直す。  
設定画面には現在の状態が表示され、該当する項目を開くボタンもある。

venv から実行する場合、macOS は次のどちらかに権限を与える。

- 起動元のアプリ（ターミナルなど）
- Python の実行ファイル

### 権限を再取得する場合

macOS や Python の更新後や、状態が「未許可」のままになる場合などは、次の手順で行う。

1. 両方の一覧から、該当の項目を「−」ボタンで削除する。
2. 「+」ボタンで追加し直し、スイッチを入れる。
3. アプリを再起動する。

## 既知の制限

### Windows の管理者権限アプリ

管理者として実行中のアプリが前面にある間は、キーの押下を検知できない。  
そのため撮影されず、通知も出ない。  
これは OS の制限である。

### マウス専用ソフト

サイドボタンを登録できない、または撮影できない場合がある。  
マウスメーカーのドライバーなどのユーティリティが、ボタンを変換してから渡すことがあるためである。  
変換先は、「戻る」やキーの組み合わせである。

- 対処：ユーティリティ側で、そのボタンを「既定」や「何もしない」に設定する。  
  サイドボタンのまま届くようにするためである。
- Windows で受け付けるもの：ユーティリティが再送したサイドボタンと中ボタン
- Windows で無視するもの：ソフトウェアが合成したキー
- F13 などのキーの割り当て：マウス自体がそのキーを送る場合だけ使える。  
  本体のオンボードメモリを使う場合などである。

### A3 の PDF の印刷（1ページ3枚）

A4 用紙に印刷するには「用紙に合わせる」が必要になり、画像と文字が約71%に縮小される。  
主に A4 で印刷する PDF では、1ページの枚数を2枚にすること。

## ファイル

| 種類 | 保存先 |
| --- | --- |
| 撮影した画像 | 保存先の下の `<案件>/<HHMMSS>/NNNN_HHMMSS.png` |
| 設定とエラーログ（`errors.log`） | ユーザーごとの設定フォルダ |

画像の保存先は、既定では `Documents/EvidenceMaker` である。  
詳しくは [settings-schema.md](specs/001-evidence-capture-tool/contracts/settings-schema.md) を参照。

## ライセンス

EvidenceMaker は MIT License（[LICENSE](LICENSE)）で公開する。  
下表の依存ライブラリのライセンス全文は [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) にある。  
「バージョン情報」画面にも表示される。

| パッケージ | ライセンス | 使用する OS |
| --- | --- | --- |
| Pillow | MIT-CMU | 両方 |
| ReportLab | BSD | 両方 |
| charset-normalizer | MIT | 両方 |
| pywin32 | PSF / BSD-style | Windows |
| pyobjc-core と pyobjc の各フレームワーク（Cocoa、CoreMedia、Quartz、ScreenCaptureKit） | MIT | Mac |
| rumps | BSD-3-Clause | Mac |

2つの配布物には、別の条件のファイルが含まれる。  
EvidenceMaker はこれらを import も使用もしない。

- pywin32：`adodbapi`（LGPL 2.1）
- ReportLab：DarkGarden フォント（フォント例外付き GPL v2 以降）
