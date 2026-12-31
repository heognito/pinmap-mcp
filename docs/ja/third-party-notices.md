# 第三者のライセンス

[English](../../THIRD_PARTY_NOTICES.md)

pinmap-mcp そのものは [MIT License](../../LICENSE)。次のものを同梱または利用していて、それぞれに利用条件がある。これは翻訳で、ライセンスの原文は各項目のリンク先にある。

## 同梱しているもの

### Leaflet 1.9.4

- 配布元: <https://github.com/Leaflet/Leaflet>
- ファイル: `src/pinmap_mcp/vendor/leaflet/`（書き換えていない）。サーバがクライアントに送る地図の画面にも埋め込んでいる
- ライセンス: BSD-2-Clause。原文は [LICENSE](../../src/pinmap_mcp/vendor/leaflet/LICENSE)

### protomaps-leaflet 5.1.0

- 配布元: <https://github.com/protomaps/protomaps-leaflet>
- ファイル: `src/pinmap_mcp/vendor/protomaps-leaflet/`（プログラムは書き換えていない）。地図の画面にも埋め込んでいる
- ライセンス: BSD-3-Clause。原文は [LICENSE](../../src/pinmap_mcp/vendor/protomaps-leaflet/LICENSE)
- 中に、BSD-3-Clause、ISC、MIT のほかのライブラリが入っている。名前とライセンスは [LICENSE.dependencies.txt](../../src/pinmap_mcp/vendor/protomaps-leaflet/LICENSE.dependencies.txt)

## 動かしたときにダウンロードするもの（同梱していない）

### OpenStreetMap のデータ（Protomaps のビルド）

- データ: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
- ビルド: [Protomaps](https://docs.protomaps.com/basemaps/downloads) の毎日のビルド。[Natural Earth](https://www.naturalearthdata.com/)（パブリックドメイン）など、ほかのデータも入っている。[Protomaps の一覧](https://docs.protomaps.com/basemaps/downloads)を参照

サーバはデータを自分のディスクにダウンロードし、ピンの周りだけをツールの結果に入れる。地図の画面には、ライセンスへのリンクの付いた「© OpenStreetMap contributors」が出る。**この出典は、消したり隠したりしないこと。** ダウンロードしたデータをほかの人に渡すときは、ODbL に従う。

## 動かしたときに読み込むもの（同梱していない）

### 地理院タイル

- 提供: 国土地理院
- タイル: `std`（標準地図）と `seamlessphoto`（航空写真）
- 一覧と、それぞれの条件: <https://maps.gsi.go.jp/development/ichiran.html>
- 利用規約: <https://www.gsi.go.jp/kikakuchousei/kikakuchousei40182.html>

見ている人のブラウザが、国土地理院から直接読み込む。タイルの一覧へのリンクの付いた出典が必要で、地図の画面に出している。**この出典は、消したり隠したりしないこと。** タイルを保存したり、リアルタイムに読み込む以外の使い方をしたりするときは、測量法の申請が必要なことがある。[国土地理院の Q&A](https://www.gsi.go.jp/LAW/2930-qa.html) を参照。

縮尺の小さい標準地図には、次の出典も必要で、これも画面に出している。

> Shoreline data is derived from: United States. National Imagery and Mapping Agency. "Vector Map Level 0 (VMAP0)." Bethesda, MD: Denver, CO: The Agency; USGS Information Services, 1997.

## 別にインストールされるもの

ソースコードと wheel には、Python とそのパッケージを同梱していない。インストールするときに、それぞれのライセンスでダウンロードされる。直接の依存は [mcp](https://github.com/modelcontextprotocol/python-sdk)（MIT）だけ。すべての一覧は `uv tree --no-dev` で見られる。

`.deb` と npm のパッケージには入っている。Python（[python-build-standalone](https://github.com/astral-sh/python-build-standalone)）のライセンスは `PYTHON_LICENSES.txt` に、Python のパッケージのライセンスはそれぞれの `*.dist-info` フォルダにある。

## 商標

Google マップは Google LLC の、Apple マップは Apple Inc. の、OpenStreetMap は OpenStreetMap Foundation の商標。pinmap-mcp は、これらのサービスへのリンクやデータを使うだけで、Google、Apple、国土地理院、Protomaps、OpenStreetMap Foundation とは提携しておらず、承認も受けていない。
