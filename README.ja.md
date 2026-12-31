# pinmap-mcp

[English](README.md)

AI との会話の中に、ピンを立てた地図を出す MCP サーバ。「エッフェル塔とルーヴル美術館を地図で見せて」と頼むと、その場に動かせる地図が出る。

| 海外（OpenStreetMap） | 日本（国土地理院） |
|---|---|
| ![番号付きのピンが 3 つ立ったパリの地図。1 番のピンの吹き出しに、Google マップと Apple マップのボタンがある](docs/images/overseas.ja.jpg) | ![番号付きのピンが 3 つ立ち、順番に線で結ばれた東京の地図](docs/images/map.ja.jpg) |

<sub>左: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)、[Protomaps](https://protomaps.com) で描画。右: [地理院タイル](https://maps.gsi.go.jp/development/ichiran.html)（標準地図）。どちらもピンと線を追記して掲載</sub>

## 特長

- **間違えにくい**: モデルが渡すのは場所の名前と座標だけ。地図の URL や画面のコードは書かせない
- **API キーが要らない**: 日本は国土地理院の地図、海外は手元に置いた OpenStreetMap のデータを使う。[日本も OpenStreetMap にできる](docs/ja/usage.md#日本の地図)
- **追加の通信が要らない**: 海外は、ピンの周りの地図を結果に入れて渡す。MCP Apps に対応したクライアントなら、どれでも表示できる
- **離れた場所は、別々の地図にする**
- **いつもの地図アプリで続きを見られる**: ピンから Google マップと Apple マップを開ける。ボタンは、スマホでも押しやすい大きさ

## 向いていないこと

- 場所の検索と、道に沿った経路の案内。座標は、別の検索ツールで調べてから渡す
- 世界中を自由に見て回ること。海外の地図は、ピンの周りだけが出る

地図の画面は、ブラウザの言語に合わせて日本語か英語になる。OpenStreetMap の地図の地名も同じで、訳がなければ現地の言葉になる。国土地理院の地図は、いつも日本語。

## 始める

[MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview) に対応したクライアントと、[uv](https://docs.astral.sh/uv/) が要る。クライアントの設定に、次のように書く。

```json
{
  "mcpServers": {
    "map": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/heognito/pinmap-mcp", "pinmap-mcp"]
    }
  }
}
```

> [!IMPORTANT]
> 最初に起動すると、OpenStreetMap のデータを裏で **0.6 GB** ダウンロードする。終わるまで、海外は大まかな地図になる。街の道まで見るには、[もっと深いズーム](docs/ja/usage.md#海外の地図のデータ)を選ぶ（70 GB 以上になるものもある）。[表示した場所だけをダウンロードする](docs/ja/usage.md#表示した場所だけをダウンロードする)なら、`args` に `"--osm-download", "on-demand"` を足す。何もダウンロードしないなら、`args` に `"--osm-zoom", "0"` を足す。

HTTP で動かすとき:

```sh
uvx --from git+https://github.com/heognito/pinmap-mcp pinmap-mcp --transport streamable-http --port 8000
# 接続先は http://127.0.0.1:8000/mcp
```

認証の機能はないので、そのまま外部に公開しない（[セキュリティ](docs/ja/security.md)）。

[Debian、Ubuntu、npm のパッケージ](../../releases/latest)と、[Arch Linux のパッケージ、systemd のユニット、NixOS のモジュール](docs/ja/usage.md#サービスとして動かす)もある。

### 対応しているクライアント

地図の画面は、LibreChat v0.8.9 と同じ表示枠と制限の中で確かめている。ほかのクライアントの対応は、[MCP の公式の対応表](https://modelcontextprotocol.io/extensions/client-matrix)で確かめる。対応していないクライアントでは、地図の代わりに場所の一覧が文章で返る。

## ツール

| ツール | 内容 |
|---|---|
| `show_map` | 1〜50 か所を、番号付きのピンで地図に出す |
| `check_map_fit` | 1 つの地図に収まるか、収まらないならどう分けるかを返す |

```json
{
  "places": [
    { "name": "エッフェル塔", "lat": 48.8584, "lng": 2.2945 },
    { "name": "ルーヴル美術館", "lat": 48.8606, "lng": 2.3376, "note": "火曜は休館" }
  ],
  "connect": true
}
```

`note`（説明）と `connect`（順番に直線で結ぶ）は省略できる。詳しい仕様は[使い方](docs/ja/usage.md#ツール)にある。

## 文書

英語版が正で、日本語版はその翻訳。

| 文書 | 内容 |
|---|---|
| [使い方](docs/ja/usage.md) | インストール、設定、地図のデータ、クライアントの設定、ツールの仕様 |
| [困ったとき](docs/ja/troubleshooting.md) | うまく動かないとき |
| [仕組み](docs/ja/architecture.md) | 仕組みと、設計の理由 |
| [セキュリティ](docs/ja/security.md) | 守っていること、守っていないこと、プライバシー |
| [開発に参加する](docs/ja/contributing.md) | 開発の手順、ブランチとコミットの決まり、リリース |
| [変更履歴](docs/ja/changelog.md) | 版ごとの変更 |

## ライセンス

[MIT License](LICENSE)。同梱している JavaScript のライブラリと、地図のデータには、それぞれの利用条件がある（[第三者のライセンス](docs/ja/third-party-notices.md)）。画面に出る出典は、消したり隠したりしないこと。
