# affected-checks-for-unity

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · **日本語**

変更が届く Unity のテストだけを実行します。スクリプト、シーン、プレハブ、データファイルをたどります。

```
$ affected-checks run
1 changed, 1 of 3 test classes picked
  DoorPlayTests: Assets/Play/DoorPlayTests.cs <- Assets/Code/Door.cs
PlayMode: running
PlayMode: ok, 1 passed
```

- **テストクラス単位で選びます。** アセンブリ全体ではなく、変更に届くテストクラスだけを実行します。
- **データも見ます。** `StreamingAssets` の JSON ファイル、プレハブ、シーンを変えると、それを読むテストを実行します。
- **理由を示します。** 選んだクラスごとに、テストから変更したファイルまでの経路を表示します。
- **判断できないときは全部実行します。** パッケージ、プロジェクト設定、アセンブリ定義の変更や、ファイルの削除では、
  すべてのテストを選びます。
- **壊れたプロジェクトは失敗にします。** コンパイルできないスクリプトがある、結果がない、テストが一つも動かなかった
  場合は、理由とともに失敗とします。

## インストール

Python 3.11 以上と git が必要です。Unity プロジェクトには何も追加しません。

```
pip install affected-checks-for-unity
```

## 使い方

エディターでプロジェクトを閉じ、Unity プロジェクトのフォルダーで実行します。

```
affected-checks list                         # コミット前の変更が届くテストとその理由
affected-checks run                          # そのテストを実行
affected-checks run --since origin/main      # このブランチが main から分かれてからの変更すべて
affected-checks run --all                    # すべてのテスト
affected-checks run --compare                # すべて実行し、見落とすはずだったテストを確認
affected-checks run -- -nographics           # -- より後ろは Unity に渡します
```

エディターは `--unity`、環境変数 `UNITY_EDITOR`、Unity Hub の標準フォルダーの順に探します。結果とログは
`affected-checks-results/` に保存されるので、`.gitignore` に加えてください。終了コードは、すべて成功したときだけ 0 です。

### CI で使う

ブランチを main と比べられるように、履歴をすべて取得します。

```yaml
- uses: actions/checkout@v5
  with:
    fetch-depth: 0
- run: pip install affected-checks-for-unity
- run: affected-checks run --since origin/${{ github.base_ref }}
```

ランナーには、ライセンス認証済みの Unity が必要です。ほかのツールで Unity を起動する場合は、
`affected-checks list --json` がテストモードごとに出力する `filter` を `-testFilter` に渡してください。`null` は
実行するテストがないこと、空文字列はすべて実行することを表します。

## 選び方

ファイルを読むだけで、Unity は起動しません。

| 起点 | 届く先 |
|---|---|
| スクリプト | そこで使う名前を宣言したスクリプトと、その派生クラス |
| シーンやプレハブなどのアセット | GUID で参照しているもの（スクリプトを含む） |
| 文字列に `"Assets/…"` を含むスクリプト | そのパス以下のファイル |
| `StreamingAssets`、`Resources`、`AssetDatabase`、Addressables、シーンの読み込みを使うスクリプト | その方法で読み込める可能性のあるすべてのファイル |

名前は単語として比べるため、必要より多く選ぶことがあります。

## 見落とすもの

- `Assets`、`Packages`、`ProjectSettings` の外にあるファイルは対象外です。ただし、プロジェクトが `file:` パッケージを
  使う場合は除きます。
- 別のファイルに書かれたパスなど、上記以外の方法で組み立てたパスで読み込む `Assets` 内のデータファイル。
- シェーダーが `#include` するファイル。

毎晩など、ときどき `--compare` で実行してください。すべてのテストを実行したあと、ふだんなら飛ばしていたテストの
うち失敗したものを表示します。

Windows 上の Unity 6.3 で、EditMode と PlayMode を試しました。macOS と Linux の Unity エディターではまだ試していません。

## Unity 公式コマンドとの違い

Unity 公式のコマンドラインツールにも `unity test --affected` があります。コードの変更が届かないテストアセンブリを
飛ばしますが、先にすべてのテストを実行した結果ファイルが必要です。バージョン 1.3.0 で試したところ、データファイルや
テストスクリプトを変えたとき、また変更が PlayMode テストに届くときは、すべてのテストを実行しました。それで十分なら、
そちらをお使いください。公式のツールで、迷ったときは多めに実行するぶん安全です。

## ライセンス

MIT

affected-checks-for-unity は、Unity Technologies またはその関連会社の後援を受けたものではなく、提携関係もありません。
「Unity」は、米国およびその他の国における Unity Technologies またはその関連会社の商標または登録商標です。
