# EvidenceMaker

EvidenceMaker は、Windows と macOS 向けの常駐ツールである。  
キーまたはマウスボタン1つでアクティブウィンドウを撮影し、撮影セッションの画像を PDF に出力する。  
画面の表示は英語が既定で、日本語に切り替えられる。

- 仕様と設計: [specs/001-evidence-capture-tool/](specs/001-evidence-capture-tool/)
- 画面のイメージ: [UI モックアップ](https://stylerawr.github.io/evidence-maker/mockups/html/index.html)

モックアップは日本語表示で描いたもので、実際の画面の見た目とは完全には一致しない。

## 動作要件

- Windows 10（1809 以降）/ 11、または macOS 14 以降。
- tkinter を使える Python 3.10 以降（`python -c "import tkinter"` が成功すること）。  
  Mac の python.org 版インストーラには tkinter が含まれる。

## ビルドと実行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Mac: source .venv/bin/activate
pip install .                          # 開発用: pip install -e ".[dev]"
python -m evidencemaker                # Windows でコンソールを出さない場合: pythonw -m evidencemaker
```

Windows では、ショートカットからコンソールウィンドウなしで起動できる。  
そのショートカットのリンク先は `C:\path\to\evidence-maker\.venv\Scripts\pythonw.exe -m evidencemaker` とする。

アプリはタスクトレイ（Windows）またはメニューバー（Mac）に常駐する。  
初回起動時は初期設定の画面が開くので、撮影キーを登録して保存する。  
同時に起動できるのは1つだけである。

### テスト

ロジック層のテストは `pytest tests/unit` で実行する。  
Windows では、管理者として起動したターミナルで実行すること。  
シンボリックリンクを作るテストが1つあり、Windows では管理者権限がないと作成できないためである。

OS に依存する挙動は、[quickstart.md](specs/001-evidence-capture-tool/quickstart.md) のシナリオに沿って手動で確認する。

Windows の自動確認には、`tools\win_scenarios.py` と、デスクトップを操作するエージェント向けの確認手順書がある。  
[quickstart.md](specs/001-evidence-capture-tool/quickstart.md) の「Automated checks on Windows (test mode)」を参照。

### テストモード

環境変数 `EVIDENCEMAKER_TEST_MODE=1` を設定すると、アプリの動作が次のように変わる。

- ソフトウェアが合成したキーとクリックも受け付ける（Windows）。
- 各 PNG の保存時刻を、設定フォルダの `timing.log` に記録する。

自動確認のためだけのモードであり、通常の利用では設定しないこと。

## Mac の権限

EvidenceMaker には、「システム設定」→「プライバシーとセキュリティ」で次の2つの権限が必要である。

- **画面収録**：ウィンドウを撮影するために使う。
- **アクセシビリティ**：撮影キーを検知し、そのキーが他のアプリに届かないようにするために使う。

venv から実行する場合、macOS は起動元のアプリ（ターミナルなど）または Python の実行ファイルに権限を与える。  
許可した後は、EvidenceMaker を終了して起動し直す。  
設定画面には現在の状態が表示され、該当する項目を開くボタンもある。

macOS や Python の更新後などに、状態が「未許可」のままになることがある。  
このように権限を再取得する場合は、次の手順で行う。

1. 両方の一覧から、該当の項目を「−」ボタンで削除する。
2. 「+」ボタンで追加し直し、スイッチを入れる。
3. アプリを再起動する。

## 既知の制限

### Windows の管理者権限アプリ

管理者として実行中のアプリが前面にある間は、キーの押下を検知できない。  
そのため撮影されず、通知も出ない。  
これは OS の制限である。

### マウス専用ソフト

マウスメーカーのドライバーなどのユーティリティは、サイドボタンを変換してから EvidenceMaker に渡すことがある。  
変換先は、「戻る」やキーの組み合わせである。

サイドボタンを登録できない、または撮影できない場合は、ユーティリティ側の設定を変える。  
そのボタンを「既定」や「何もしない」に設定し、サイドボタンのまま届くようにする。

Windows では、このようなユーティリティが再送したサイドボタンと中ボタンは受け付ける。  
ただし、ソフトウェアが合成したキーは無視する。  
そのため、ボタンに F13 などのキーを割り当てる方法は、マウス自体がそのキーを送る場合にしか使えない。  
本体のオンボードメモリを使う場合などが該当する。

### A3 の PDF の印刷（1ページ3枚）

A4 用紙に印刷するには「用紙に合わせる」が必要になり、画像と文字が約71%に縮小される。  
主に A4 で印刷する PDF では、1ページの枚数を2枚にすること。

## ファイル

撮影した画像は、保存先の下に `<案件>/<HHMMSS>/NNNN_HHMMSS.png` として保存される。  
保存先の既定は `Documents/EvidenceMaker` である。

設定とエラーログ（`errors.log`）は、ユーザーごとの設定フォルダに保存される。  
詳しくは [settings-schema.md](specs/001-evidence-capture-tool/contracts/settings-schema.md) を参照。

## ライセンス

EvidenceMaker は MIT License（[LICENSE](LICENSE)）で公開する。  
下表の依存ライブラリのライセンス全文は [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) にある。  
全文は「バージョン情報」画面にも表示される。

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
