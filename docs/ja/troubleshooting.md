# 困ったとき

[English](../troubleshooting.md)

## 地図が出ず、文章だけが返る

クライアントが MCP Apps に対応していないか、無効になっている。

- [対応表](https://modelcontextprotocol.io/extensions/client-matrix)で、クライアントの対応を確かめる
- LibreChat では、`mcpSettings.apps` と `mcpAppSandbox.url` が要る（[使い方](usage.md#librechat)）
- `osm_detail = "quality"` のとき、LibreChat で `maxPersistedAppBytes` を増やさないと、海外の地図が出ない

## 日本: ピンは出るが、背景の地図が出ない

ブラウザが国土地理院から画像を読み込めていない。

1. 同じ端末のブラウザで <https://cyberjapandata.gsi.go.jp/xyz/std/5/28/12.png> を開く。開けなければ、ネットワークか広告ブロックなどの拡張機能が止めている。
2. 開けるなら、開発者ツールのコンソールを見る。`Content Security Policy` のエラーがあれば、クライアントが `_meta.ui.csp` の `resourceDomains` に対応していない。

## 海外: 地図が大まか

地図の右下に出る文を見る。

| 文 | 意味 | すること |
|---|---|---|
| 詳しい地図を準備中です、OpenStreetMap の地図を準備中です | データがまだそろっていない | 待つ。数字が進まなければ[ログを見る](#ダウンロードが終わらない)。チャットに出ている地図は変わらないので、終わったらもう一度頼む |
| 細かい道は省いています | 細い道のデータがない | [`osm_zoom`](usage.md#ズーム) を上げる。12 以上にしているなら、[`osm_detail`](usage.md#細かさ) を上げるか、1 つの地図の場所を減らす |
| 海外は大まかな地図だけです | データがない | `osm_zoom` を 0 にしない。`on-demand` なら、ログに `Cannot download a part of the map` がないかを見て、`https://build.protomaps.com` につながるかを確かめる。どちらでもなければ、クライアントが結果の `_meta` を捨てている |

どの場合も、ピンのボタンから Google マップか Apple マップを開ける。

## 海外: 地図が途中から動かない

仕様。結果には、ピンの周りの地図だけが入っている。

## ダウンロードが終わらない

サーバのログ（標準エラー出力、または `journalctl -u pinmap-mcp`。NixOS では `journalctl -u pinmap-mcp-download`）を見る。

| 文 | すること |
|---|---|
| `Not enough disk space` | 空きを増やすか、`osm_zoom` を下げるか、`osm_dir` を変える |
| `Download interrupted` | 何もしなくてよい。自動でやり直し、続きから始める |
| `The download failed too many times` | `https://build.protomaps.com` につながるかを確かめ、サーバを起動し直す。続きから始まる |
| `Starting over` | 何もしなくてよい。配布元のファイルが変わったので、最初からやり直している |
| `Another process is downloading` | 何もしなくてよい。同じ場所を使う別のサーバが、ダウンロードしている |

## ピンの場所がずれている

座標は、モデルが渡したものをそのまま使っている。検索ツールを使わず、覚えている座標を書いたことが多い。座標を返す検索ツールと組み合わせ、推測しないように指示する（[使い方](usage.md#モデルに伝えること)）。

## 最初の呼び出しが「too far apart」で失敗する

仕様。150 km より離れた場所は別々の地図にするので、分け方をモデルに返している。よく起きるなら、「地域ごとに 1 回ずつ `show_map` を呼び出す」と指示に加える。

## モデルがツールを使わず、自分で地図のページを書く

クライアントの指示に、「地図は `show_map` で出し、コードは書かない」と加える。

## `421 Invalid Host header`

`127.0.0.1` で待ち受けているサーバに、別の名前（ドメインなど）でつないでいる。DNS リバインディング対策で断っている。

- 同じ端末からは、`http://127.0.0.1:<ポート>/mcp` か `http://localhost:<ポート>/mcp` でつなぐ
- 逆プロキシを通すなら、サーバに渡す `Host` ヘッダを `127.0.0.1:<ポート>` に書き換える。例は nginx の `proxy_set_header Host 127.0.0.1:8000;`

## `address already in use`

ポートがほかのソフトに使われている。`--port` で別の番号を選ぶ。

## 報告するとき

版（`pinmap-mcp --version`）、クライアントと版、`show_map` に渡された引数、サーバのログを添えて Issue を作る。日本語でよい。知られたくない場所の名前や座標は消す。
