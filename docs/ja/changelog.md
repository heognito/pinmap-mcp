# 変更履歴

[English](../../CHANGELOG.md)

書き方は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/) に従う。版の付け方は[開発に参加する](contributing.md#版の付け方)にある。

## Unreleased

### 追加

- PyPI で公開した。`uvx pinmap-mcp` で起動できる

## 1.1.1 - 2026-12-31

### 修正

- Google マップと Apple マップのボタンと、地図の出典のリンクが、LibreChat で反応しなかった。LibreChat は、宣言したサイトへのリンクしか開かないため。チャットに出ている地図は変わらない
- クライアントがリンクを開かなかったとき、ピンの吹き出しで知らせる

## 1.1.0 - 2026-12-31

### 追加

- `osm_download = "on-demand"`: 世界全体ではなく、表示した場所だけを、すべてのズームでダウンロードする。どの地域かは Protomaps に伝わる
- 設定 `osm_cache_days`: その場所のタイルを、30 日使われなかったら消す。使うたびに、期限は延びる
- オプション `--osm-gc`: 使われていないタイルを今すぐ消す
- NixOS のモジュールの `osm.download` と `osm.cacheDays`

## 1.0.1 - 2026-12-31

最初の版。

### 追加

- ツール `show_map`: 1〜50 か所を番号付きのピンで地図に出す。順番に直線で結ぶこともできる
- ツール `check_map_fit`: 1 つの地図に収まるか、収まらないならどう分けるかを返す
- 日本の地図は国土地理院。標準地図と航空写真を切り替えられる
- 海外の地図は OpenStreetMap。データはサーバが裏でダウンロードする。ズームの深さは選べる
- 日本も OpenStreetMap で描く設定 `japan_map`
- 結果に入れる地図の細かさの 3 段階: `performance`、`standard`、`quality`
- 地図の画面は、ブラウザに合わせて英語か日本語になる
- ピンを Google マップか Apple マップで開くボタン
- 緯度と経度の取り違えなどの、直し方をモデルに伝えるエラー
- `stdio` と `streamable-http` でのつなぎ方と、設定ファイル
- systemd のユニット。いつも動かすか、接続が来たときに起動するかを選べる
- Debian、Ubuntu、npm のパッケージ（amd64、arm64、32 ビットの ARM）。Python も入っている
- uv、Nix（NixOS のモジュール付き）、Arch Linux のパッケージでのインストール
- 英語と日本語の文書と、そこから GitHub の Wiki を作る道具
