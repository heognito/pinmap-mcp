# 開発に参加する

[English](../../CONTRIBUTING.md)

pinmap-mcp を直す人のための手順と決まり。仕組みは[こちら](architecture.md)にある。

## 準備

Python の環境は [uv](https://docs.astral.sh/uv/) で管理する。

```sh
uv sync --group browser
uv run --group browser playwright install chromium   # 画面のテスト用。最初の 1 回だけ
```

パッケージは `uv add <名前>`（開発用は `uv add --dev <名前>`）で足す。pip は使わない。実行に必要なものを足したら、[package.nix](../../package.nix) の `dependencies` にも書く。

## 変えたら確かめる

```sh
uv run ruff check
uv run ruff format --check
uv lock --check
uv run --group browser pytest
```

- 画面のテストは、Chromium がないと飛ばされる。`map.html` を変えたときは、飛ばされていないことを確かめる。別の Chromium は `CHROMIUM_PATH` で指定できる
- テストはインターネットに接続せず、小さな架空の地図（[tests/fake_osm.py](../../tests/fake_osm.py)）を使う。本物の地図は、クライアントで見て確かめる
- Nix を使えるなら、`nix flake check` も動かす。パッケージを作り、NixOS のモジュールを仮想マシンで試す（KVM が要る）
- `packaging/` を変えたら、`packaging/arch` で `makepkg -f` を動かす。チェックアウト中のコミットから作るので、先にコミットする
- `packaging/linux` を変えたら、[Dockerfile](../../packaging/linux/Dockerfile) と [test.sh](../../packaging/linux/test.sh) の説明のとおりに、作って試す
- push や PR では、GitHub の上の確認は動かない。動かすときは、「Actions」タブの「CI」で「Run workflow」を選ぶ

## ブランチ

`main` には直接コミットしない。`main` からブランチを切り、プルリクエストでマージする。`main` への直接の push は、GitHub が受け付けない。

名前は `<種類>/<内容>`。内容は英小文字の snake_case で、動詞から始める。

| 種類 | 使うとき | 例 |
|---|---|---|
| `feature` | 機能を足す | `feature/add_note_field` |
| `fix` | 不具合を直す | `fix/hide_overlapped_notice` |
| `docs` | 文書だけを変える | `docs/explain_librechat_setup` |
| `update` | 既存の動作、依存、版を変える | `update/bump_leaflet` |
| `refac` | 動作を変えずに整理する | `refac/split_tile_layers` |
| `test` | テストだけを変える | `test/cover_antimeridian` |

- 1 つのブランチは、1 つの目的にする
- 「Create a merge commit」でマージし、必ずマージコミットを残す。squash と rebase は使わない
- マージすると、GitHub のブランチは自動で消える。手元のブランチは、`main` を pull してから `git branch -d <ブランチ>` で消す

## コミット

[.copilot-commit-message-instructions.md](../../.copilot-commit-message-instructions.md) の形式で、英語で書く。1 つのコミットは 1 つの目的にし、どのコミットでもテストが通るようにする。

## プルリクエスト

[テンプレート](../../.github/PULL_REQUEST_TEMPLATE.md)に沿って書く。使う人に見える変更なら、[変更履歴](changelog.md)の「Unreleased」と、その英語版にも書く。この節がなければ、いちばん上に作る。

## 書き方の決まり

- **コードのコメントと、モデルが読むものは英語**: ツールと引数の名前と説明、エラー、サーバの `instructions`。小さなモデルでも分かるように、短く、具体的に書く
- **地図の画面の文字は、英語と日本語。** どちらも `map.html` の `TEXTS` に書く
- **文書は英語で書き、日本語の翻訳を付ける。** 同じブランチで両方を直す。英語版が正

| 英語 | 日本語 |
|---|---|
| `README.md` | `README.ja.md` |
| `docs/<名前>.md` | `docs/ja/<名前>.md` |
| `SECURITY.md`、`CONTRIBUTING.md` | `docs/ja/security.md`、`docs/ja/contributing.md` |
| `CHANGELOG.md`、`THIRD_PARTY_NOTICES.md` | `docs/ja/changelog.md`、`docs/ja/third-party-notices.md` |

- 日本語の文書のリンクは、日本語のページに飛ばす（テストで確かめる）
- モデルから受け取った文字列は、HTML として扱わない。`textContent` を使う
- 画面から、地図の画像のほかに外部のものを読み込まない

## 版の付け方

[セマンティック バージョニング](https://semver.org/lang/ja/)に従う。次のものを変えたら、互換性のない変更とみなす。

- ツールの名前、引数の名前と意味、必須の引数
- コマンドの名前とオプション、設定ファイルの項目とパス
- NixOS のモジュールのオプションと、systemd のユニットの名前
- 画面の URI（`ui://pinmap-mcp/map.html`）

## リリース

1. `update/release_<版>` のブランチを切る（例: `update/release_1_1_0`）。
2. `uv version <版>` で、`pyproject.toml` と `uv.lock` の版を変える。`packaging/arch/PKGBUILD` の `pkgver` も同じ版にし、`pkgrel=1` にする。
3. `CHANGELOG.md` と日本語版の「Unreleased」を、版と日付に変える（例: `1.1.0 - 2027-01-31`）。
4. [確かめること](#変えたら確かめる)をすべて行い、`uv build` も動かす。
5. プルリクエストで `main` にマージし、手元の `main` を pull する。
6. タグを付けずにビルドだけを試すなら、「Actions」タブの「Release」で「Run workflow」を選ぶ。
7. `git tag -a v<版> -m "v<版>"` でタグを付け、タグを push する。[release.yml](../../.github/workflows/release.yml) が、すべてのテストとパッケージのビルドを行い、ダウンロードリンクの付いたリリースの下書きを作る。
8. 「Releases」で下書きを開き、必要なら自動で作られた文の上に紹介文を足す。ファイルを確かめて「Publish release」を選ぶ。公開した後は、タグとファイルを変えられないので、間違いは新しい版で直す。
9. [pypi.yml](../../.github/workflows/pypi.yml) が、リリースの wheel を PyPI に公開する。「Actions」タブで、成功したことを確かめる。失敗したら、失敗したジョブをもう一度動かす。
10. [Wiki](#wiki) を新しくする。

PyPI は、このリポジトリの environment `pypi` で動く `pypi.yml` からだけ、トークンなしで公開を受け付ける（trusted publishing）。どちらかの名前を変えるときは、先に PyPI のプロジェクトの設定で publisher を変える。

## Wiki

GitHub の Wiki は、このリポジトリの文書から作る。次に更新すると上書きされるので、GitHub の上では直さない。

```sh
git clone https://github.com/heognito/pinmap-mcp.wiki.git ../pinmap-mcp.wiki
uv run python tools/build_wiki.py https://github.com/heognito/pinmap-mcp ../pinmap-mcp.wiki
cd ../pinmap-mcp.wiki && git add -A && git commit -m "docs: update the wiki" && git push
```

Wiki のリポジトリは、最初のページを保存したときに作られる。初めて clone する前に、「Wiki」タブで何か 1 ページを保存しておく。

## 依存の更新

| 対象 | 手順 |
|---|---|
| Leaflet | npm の `leaflet` の `dist/leaflet.js`、`dist/leaflet.css`、`LICENSE` を、書き換えずに `src/pinmap_mcp/vendor/leaflet/` に上書きする。[第三者のライセンス](third-party-notices.md)の版も、英語版と一緒に直す |
| protomaps-leaflet | npm の `protomaps-leaflet` の `dist/protomaps-leaflet.js` を、書き換えずに `src/pinmap_mcp/vendor/protomaps-leaflet/` に上書きする。中にほかのライブラリも入っているので、`LICENSE.dependencies.txt` のライセンスを確かめ直す。[第三者のライセンス](third-party-notices.md)の版も、英語版と一緒に直す |
| nixpkgs | `nix flake update` の後、`uv lock --upgrade-package mcp==<nixpkgs の版>` で `mcp` の版をそろえる |
| そのほかの Python のパッケージ | `uv lock --upgrade` の後、`mcp` を nixpkgs の版に戻す |
| deb と npm に入っている Python | ビルドのたびに、固定した版の uv が知っている、いちばん新しいパッチの版が入る。uv の版は、`packaging/linux/Dockerfile` とワークフローで一緒に上げる。Python やライブラリの脆弱性が直ったら、新しい版をリリースする |
| 国土地理院の配信元 | `server.py` と `map.html` の `TILE_ORIGIN` を両方変える。利用条件と出典も確かめる |
| Protomaps のデータ | タイルの形式のメジャーの版が変わったら、`store.py` と `tiles.py` を直し、対応する protomaps-leaflet を使う |
