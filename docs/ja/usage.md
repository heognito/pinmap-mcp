# 使い方

[English](../usage.md)

- [必要なもの](#必要なもの)
- [インストール](#インストール)
- [設定](#設定)
- [日本の地図](#日本の地図)
- [海外の地図のデータ](#海外の地図のデータ)
- [サービスとして動かす](#サービスとして動かす)
- [クライアントの設定](#クライアントの設定)
- [ツール](#ツール)
- [モデルに伝えること](#モデルに伝えること)

## 必要なもの

- Python 3.13 以上と [uv](https://docs.astral.sh/uv/)、または [Nix](https://nixos.org/)
- [MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview)（拡張の名前は `io.modelcontextprotocol/ui`）に対応したクライアント。対応していないクライアントでは、地図は出ず、場所の一覧が文章で返る
- 日本の地図: 地図を見る端末から、`https://cyberjapandata.gsi.go.jp` につながること
- 海外の地図: サーバの空き容量。既定では 0.6 GB。[表示した場所だけをダウンロードする](#表示した場所だけをダウンロードする)なら、もっと少ない

## インストール

| 方法 | コマンド |
|---|---|
| インストールせずに試す | `uvx pinmap-mcp` |
| コマンドとして入れる | `uv tool install pinmap-mcp` |
| clone した場所で動かす | `uv run pinmap-mcp` |
| Nix | `nix run git+https://github.com/heognito/pinmap-mcp` |
| Debian、Ubuntu | [リリース](../../../../releases/latest)から `.deb` をダウンロードし、`sudo apt install ./<ファイル>.deb` |
| npm（Linux） | `npx --allow-remote=root -y <リリースにある npm のパッケージの URL>`。npm 12 では、このオプションがないと URL から入れられない |
| Arch Linux | clone した場所で `cd packaging/arch && makepkg -si` |

`.deb` と npm のパッケージには、Python も入っている。amd64、arm64、32 ビットの ARM（ARMv7）用で、glibc 2.34 以上（32 ビットの ARM は 2.36 以上）が要る。Debian 12 や Ubuntu 24.04 で使える。Alpine Linux では動かない。

`uvx` は、最初にダウンロードした版を使い続ける。新しくするには、`uvx pinmap-mcp@latest` を 1 回実行する。版を固定するときは、`pinmap-mcp@<版>` と書く（Nix では、URL の後に `?rev=<コミット>` を付ける）。リリース前のコードを使うときは、`uvx --from git+https://github.com/heognito/pinmap-mcp pinmap-mcp` とする。

## 設定

| オプション | 設定ファイルでの名前 | 既定 | 内容 |
|---|---|---|---|
| `--transport` | | `stdio` | `stdio` はクライアントが起動して標準入出力でつなぐ。`streamable-http` は HTTP で待ち受ける |
| `--host` | `host` | `127.0.0.1` | 待ち受けるアドレス（`streamable-http` のとき） |
| `--port` | `port` | `8000` | 待ち受けるポート（`streamable-http` のとき） |
| `--japan-map` | `japan_map` | `gsi` | [日本の地図](#日本の地図)。`gsi` か `osm` |
| `--osm-zoom` | `osm_zoom` | `8` | 地図のデータの、いちばん深いズーム。0〜15。`0` で使わない。`on-demand` での既定は `15` |
| `--osm-dir` | `osm_dir` | [下の表](#データの置き場所) | 地図のデータの置き場所 |
| `--osm-download` | `osm_download` | `auto` | `auto` は起動したときに、世界全体を裏でダウンロードする。`on-demand` は[表示した場所だけをダウンロードする](#表示した場所だけをダウンロードする)。`never` は今あるデータだけを使う。`only` はダウンロードだけをして終わる |
| `--osm-cache-days` | `osm_cache_days` | `30` | `on-demand` のとき、この日数使われなかった地図のタイルを消す |
| `--osm-gc` | | | 使われていない地図のタイルを今すぐ消して終わる |
| `--osm-detail` | `osm_detail` | `standard` | 1 つの地図に入れるデータの量 |
| `--config` | | | このファイルだけを使う |
| `--version` | | | 版を表示して終わる |

HTTP の接続先は `http://<アドレス>:<ポート>/mcp`。

> [!WARNING]
> 認証の機能はない。`--host` を変えると、そのネットワークの誰でも使えるようになり、`Host` ヘッダの確認（DNS リバインディング対策）も働かなくなる。先に[セキュリティ](security.md)を読む。

### 設定ファイル

次のうち、最初に見つかった 1 つだけを使う。コマンドのオプションが、いつも優先される。

| | Linux、macOS | Windows |
|---|---|---|
| 自分だけ | `~/.config/pinmap-mcp/config.toml` | `%APPDATA%\pinmap-mcp\config.toml` |
| 端末全体 | `/etc/pinmap-mcp/config.toml` | `%PROGRAMDATA%\pinmap-mcp\config.toml` |

```toml
port = 8000
osm_zoom = 14
osm_detail = "standard"
```

すべての項目は [packaging/config.toml](../../packaging/config.toml) にある。`transport` はファイルには書けない。サービス（HTTP）と、標準入出力でつなぐクライアントが、同じファイルを使うことがあるため。NixOS のモジュールは、このファイルを読まない。

## 日本の地図

| `japan_map` | 地図 | 向いているとき |
|---|---|---|
| `gsi`（既定） | 国土地理院。ブラウザが読み込む | ダウンロードなしで、いちばん詳しい地図と航空写真を見たいとき |
| `osm` | OpenStreetMap。サーバの中のデータから描く | 海外と同じ見た目にしたいとき。データがそろえば、国土地理院には何も送らない |

`osm` では、すべての通りを見るには `osm_zoom` を 14 にする。既定の 8 では、街と高速道路だけになる。データがそろうまでは、国土地理院の地図を使う。

## 海外の地図のデータ

海外の地図と、`japan_map = "osm"` のときの日本の地図は、公開の地図サーバではなく、サーバの中に置いた [OpenStreetMap](https://www.openstreetmap.org/) のデータから描く。配布元は [Protomaps](https://docs.protomaps.com/basemaps/downloads) の毎日のビルドで、世界全体か、[表示した場所だけ](#表示した場所だけをダウンロードする)をダウンロードする。

### ズーム

| `osm_zoom` | 大きさ | 見えるもの |
|---|---|---|
| `0` | 0 | ダウンロードしない。国土地理院の大まかな地図だけ |
| `6` | 0.05 GB | 国と大きな都市 |
| `8`（既定） | 0.6 GB | 街と高速道路 |
| `10` | 4 GB | 主な道 |
| `12` | 18 GB | ほとんどの通り |
| `13` | 36 GB | もっと細い通り |
| `14` | 70 GB | すべての通りと建物 |
| `15` | 140 GB | 14 と同じで、形がより正確 |

大きさは世界全体のもの。2026 年 12 月の値で、少しずつ増える。

- ダウンロードは裏で進む。終わるまで海外は大まかな地図になり、進み具合が出る
- 途中で止まっても、次に起動したときに続きから始める。配布元は 1 週間ほどで古いビルドを消すので、その後は最初からになる
- ダウンロードの後に空き容量が 2 GB 残らないなら、始める前に止まる
- `osm_zoom` を上げると、すべてをダウンロードし直し、終わったら古いデータを消す。下げても、今あるデータを使い続ける
- 自動では新しくならない。新しくするには、サーバを止めて `osm-*.pmtiles` を消し、起動し直す

### 表示した場所だけをダウンロードする

`osm_download = "on-demand"` にすると、世界全体はダウンロードしない。地図を出すときに、ピンの周りのタイルだけを、ズーム 15 までダウンロードする。

```toml
osm_download = "on-demand"
osm_cache_days = 30
```

- 結果には、[`osm_detail`](#細かさ) の上限に収まる範囲で、ピンの真下のすべてのズームを入れる。拡大や縮小に通信は要らない。国土地理院の地図はブラウザが読み込むので、日本でもこうするには `japan_map = "osm"` も要る
- 初めての場所は、地図が出るまで数秒長くかかる。20 秒たったら、そこまでにそろった分で地図を出す。一度出した場所は、通信なしで出せる
- タイルは、[データの置き場所](#データの置き場所)の `tiles` に残す。1 つの地域で数 MB
- タイルは、使うたびに、そこから `osm_cache_days` 日残る。その間使われなかったものは、サーバの起動時と、その後 1 日に 1 回消す
- 今すぐ消すには、`pinmap-mcp --osm-gc` を実行する。`--osm-cache-days 7` を足すと、7 日使われていないものをすべて消す。サーバと同じユーザーで実行する
- 使い続けているタイルは新しくならない。新しくするには、`tiles` のフォルダを消す
- `auto` でダウンロードしたデータは、使わず、消しもしない。空きを増やすには、`osm-*.pmtiles` を消す

> [!NOTE]
> どの地域を見ているかが、Protomaps に伝わる（[セキュリティ](security.md#プライバシー)）。Protomaps は、ファイルを地図サーバのように直接使うことを[勧めていない](https://docs.protomaps.com/basemaps/downloads)ので、個人で使うためのものと考える。大勢で使うなら、世界全体をダウンロードする。

### データの置き場所

| | 既定 |
|---|---|
| Linux | `~/.local/share/pinmap-mcp` |
| macOS | `~/Library/Application Support/pinmap-mcp` |
| Windows | `%LOCALAPPDATA%\pinmap-mcp` |
| systemd のサービス、NixOS | `/var/lib/pinmap-mcp` |

複数のサーバで同じ場所を使える。ダウンロードするのは、そのうちの 1 つだけ。

### 細かさ

ピンの周りの地図のデータは、ツールの結果に入れて渡す。`osm_detail` で、その大きさの上限を選ぶ。

| `osm_detail` | 1 つの地図の上限 | 使うとき |
|---|---|---|
| `performance`（性能） | 0.35 MB | ブラウザや回線が遅いとき |
| `standard`（標準） | 0.7 MB | 普段。LibreChat の既定の上限（1 MB）に収まる |
| `quality`（クオリティ） | 3 MB | ピンの周りの細かい道を、もっと広く見たいとき。[LibreChat の設定](#librechat)も要る |

上限に達すると、ピンから離れたところが粗くなる。場所が近くに集まっているほど、細かい地図になる。

## サービスとして動かす

どれも、既定では `http://127.0.0.1:8000/mcp` で待ち受ける。

### Debian、Ubuntu、Arch Linux

```sh
sudo apt install ./<ファイル>.deb        # Debian、Ubuntu
cd packaging/arch && makepkg -si         # Arch Linux（clone した場所で）
```

すべてを `/opt/pinmap-mcp` に入れる。システムの Python のパッケージには触らない。`/etc/pinmap-mcp/config.toml` を直してから、**どちらか 1 つ**を有効にする。

| コマンド | 動き |
|---|---|
| `systemctl enable --now pinmap-mcp.service` | いつも動かしておく。ダウンロードはすぐに始まる |
| `systemctl enable --now pinmap-mcp.socket` | 最初の接続が来たときに起動し、ダウンロードもそこから始まる。待ち受けるアドレスは、`config.toml` ではなく socket のユニットで決まる |

socket のアドレスを変えるときは、`systemctl edit pinmap-mcp.socket` で次のように書く。

```ini
[Socket]
ListenStream=
ListenStream=127.0.0.1:9000
```

Arch Linux では、中のライブラリは Python のマイナーの版に合わせて作られている。Python が 3.14 から 3.15 に上がるようなときは、パッケージを作り直す。

### ほかの Linux

[packaging/systemd](../../packaging/systemd) のユニットは、ほかでも使える。`/etc/systemd/system` にコピーし、`ExecStart` のパスを自分のコマンドに変える。

### NixOS

```nix
{
  inputs.pinmap-mcp.url = "git+https://github.com/heognito/pinmap-mcp";

  outputs = { nixpkgs, pinmap-mcp, ... }: {
    nixosConfigurations.<名前> = nixpkgs.lib.nixosSystem {
      modules = [
        pinmap-mcp.nixosModules.default
        {
          services.pinmap-mcp = {
            enable = true;
            port = 8000;
            socketActivation = true; # false: いつも動かしておく
            japanMap = "gsi"; # "osm": 日本も OpenStreetMap にする
            osm.zoom = 14;
            osm.detail = "standard";
          };
        }
      ];
    };
  };
}
```

- データは、`nixos-rebuild` の後と OS の起動時に、`pinmap-mcp-download` が裏でダウンロードする。`socketActivation` でも同じ。進み具合は `journalctl -fu pinmap-mcp-download` で見る
- `osm.download = "on-demand"` で、[表示した場所だけをダウンロードする](#表示した場所だけをダウンロードする)。残す日数は `osm.cacheDays` で決める。このとき `pinmap-mcp-download` はない
- `host` がその端末の中だけなら、サーバ自身はインターネットに接続できない。`on-demand` のときだけは接続できる

## クライアントの設定

### 標準入出力でつなぐもの

設定ファイルに `mcpServers` を書く形式のクライアントでは、次のようにする。

```json
{
  "mcpServers": {
    "map": {
      "command": "uvx",
      "args": ["pinmap-mcp"]
    }
  }
}
```

このリポジトリの [.mcp.json](../../.mcp.json) は、そのまま動くサンプル。Claude Code など、このファイルを読むクライアントでは、clone したフォルダを開くと使えるようになる。clone したコードを動かし、地図のデータは 0.05 GB だけをダウンロードする（`--osm-zoom 6`）。

### LibreChat

v0.8.9 で確かめた。先に、サーバを HTTP で動かしておく。

```sh
pinmap-mcp --transport streamable-http --port 8000
```

`librechat.yaml`:

```yaml
mcpSettings:
  # MCP Apps（チャットの中の画面）を有効にする
  apps: true
  # LibreChat は、内部のアドレスへの接続を既定で拒否する
  allowedAddresses:
    - "127.0.0.1:8000"

mcpAppSandbox:
  # 画面は、LibreChat 本体とは別のドメインで表示する必要がある
  url: "https://<表示用のドメイン>/api/mcp/sandbox"
  # 同時に開ける画面の数（既定は 3）。離れた場所は、それぞれ別の地図になる
  maxActiveViews: 8
  # --osm-detail quality のときだけ要る（既定は 1048576）
  maxPersistedAppBytes: 4194304

mcpServers:
  map:
    type: streamable-http
    title: "Map"
    url: "http://127.0.0.1:8000/mcp"
```

環境変数 `MCP_SANDBOX_FRAME_ANCESTORS` に、LibreChat 本体の URL（`https://<本体のドメイン>`）も入れる。表示用のドメインは、同じ LibreChat の `/api/mcp/sandbox` に中継する。

LibreChat をコンテナで動かすときは、コンテナの中の `127.0.0.1` はホストを指さないので、ホストのネットワークを使うか、届くアドレスに変える。

## ツール

### `show_map`

場所を、番号付きのピンで地図に出す。

| 引数 | 型 | 必須 | 内容 |
|---|---|---|---|
| `places` | 配列 | はい | 場所の一覧。1〜50 か所。この順に番号が付く |
| `places[].name` | 文字列 | はい | ピンの名前。100 文字を超えた分は切る |
| `places[].lat` | 数値 | はい | 緯度。-90〜90 |
| `places[].lng` | 数値 | はい | 経度。-180〜180 |
| `places[].note` | 文字列 | いいえ | ピンを押すと出る短い説明。300 文字を超えた分は切る |
| `connect` | 真偽値 | いいえ | `true` で、順番に直線で結ぶ。道に沿った経路ではない |

```json
{
  "places": [
    { "name": "エッフェル塔", "lat": 48.8584, "lng": 2.2945 },
    { "name": "ルーヴル美術館", "lat": 48.8606, "lng": 2.3376, "note": "火曜は休館" }
  ],
  "connect": true
}
```

結果は 3 つの部分からなる。

- `content`: 表示した場所の一覧。モデルが読む英語の文章
- `structuredContent`: 確かめた後の `places` と `connect`。画面が読む
- `_meta["pinmap-mcp/osm"]`: 海外の場所があるときと、`japan_map = "osm"` のときの、ピンの周りの地図。画面が読む。クライアントは `_meta` をモデルに渡さない

場所どうしは、すべて **150 km 以内**でなければならない。離れていると地図は出ず、どう分けるかをエラーで返す。モデルは、その組ごとに呼び出し直すので、別々の地図になる。

### `check_map_fit`

`show_map` と同じ `places` を受け取る。画面には何も出さない。モデルが `show_map` を呼び出す前に、地図の分け方を決めるのに使う。

| 結果 | `structuredContent` |
|---|---|
| 1 つの地図に収まる | `{"fits": true, "maps": [["エッフェル塔", "ルーヴル美術館"]]}` |
| 離れすぎている | `{"fits": false, "maps": [["エッフェル塔"], ["ビッグ・ベン"]]}` |

### エラー

直し方が分かるように、理由を英語でモデルに返す。

| 間違い | 返す文の例 |
|---|---|
| 緯度と経度が逆 | `places[0]: lat must be between -90 and 90, but it is 139.76. You probably swapped lat and lng.` |
| 座標が 2 つとも 0 | `places[0]: lat and lng are both 0. Look up the real coordinates first.` |
| 名前が空 | `places[0]: name is empty.` |
| 場所が 0 か所、または 51 か所以上 | `places must have 1 to 50 items, but it has 0.` |
| 離れすぎている（`show_map`） | `No map was shown. These places are more than 150 km apart. Call show_map 2 times, once for each map, with only its places. Map 1: エッフェル塔. Map 2: ビッグ・ベン.` |

範囲に収まる取り違え（緯度と経度がどちらも -90〜90 の場所）は見つけられない。

## モデルに伝えること

このサーバは、場所の検索をしない。検索の道具がないと、モデルは覚えている座標を使い、ずれることがある。座標を返す検索ツールと組み合わせ、クライアントの指示（システムプロンプトやスキル）に次のように書くと安定する。

```text
To show places on a map, first get the coordinates from <your place search tool>, then call show_map with all the places of one area. Call it once for each area if they are far apart. Never guess coordinates, and never write map code yourself.
```

## 地図の範囲

| 場所 | 地図 | 拡大できる限度 |
|---|---|---|
| 日本（`gsi`） | 国土地理院の標準地図か航空写真 | ズーム 18（建物が分かる） |
| 海外と、日本（`osm`）（データがあるとき） | OpenStreetMap。ピンの周りだけ | データのズームより 4 つ先まで。最大 18 |
| 海外（データがないとき） | 国土地理院の大まかな地図 | ズーム 10（地方の形が分かる程度） |
