# PaperMC ローカルサーバー構成

`McBlocklyBridge` プラグインを組み込んだローカル PaperMC 1.21.4 サーバーの起動手順です。

## 1. プラグイン JAR のビルド

```bash
cd ../plugin
gradle test build
```

ビルド成果物は `plugin/build/libs/mc-blockly-bridge-1.0.0.jar` に出力されます。

## 2. Docker で PaperMC を起動

> **注意:** `McBlocklyBridge` のデフォルト設定 (`websocket.host: 127.0.0.1`) はローカル単体起動向けです。Docker コンテナ内からホストの FastAPI バックエンドと通信する場合は、起動後に生成される `minecraft/data/plugins/McBlocklyBridge/config.yml` の `websocket.host` を `0.0.0.0` に変更し、コンテナを再起動してください。

```bash
docker compose up -d
docker compose logs -f papermc
```

## 3. Minecraft Java版クライアントからの参加

- サーバーアドレス: `127.0.0.1:25565`
- ゲーム内コマンド:
  - `/mcdebug tp` — ステージ観察地点へテレポート
  - `/mcdebug status` — エージェント座標と向きを確認
  - `/mcdebug reset stage2_obstacle` — 指定ステージを即座に初期化

## 4. Web UI 側の接続設定

Web 画面右上の「設定」モーダルから接続先を **PaperMC (WebSocket)** に切り替え、URL に `ws://127.0.0.1:8765` を指定して保存してください。
