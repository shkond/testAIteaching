# CraftDebug Studio — Minecraft × Blockly デバッグ・AI指導環境（フェーズ1）

MakeCodeの課題であった「今どのブロックが動いているか分からない」「判定結果（はい／いいえ）が見えない」「デバッグしにくい」を解消した、学習者・教師向けの最小構成（MVP）です。

## アーキテクチャ

```mermaid
flowchart LR
    UI["Frontend: React + Vite + Blockly\n(エディタ / ミニマップ & 実況ログ / AIチャット)"]
    API["Backend: Python FastAPI\n(AST解析・0.5秒ステップ実行・ルールベース診断)"]
    SIM["内蔵シミュレーター\n(9×9 ステージ / 衝突・水・橋・ゴール)"]
    PAPER["PaperMC 1.21.4 + McBlocklyBridge\n(WebSocketサーバー / ArmorStandエージェント)"]
    LLM["ローカルLLM\n(OpenAI互換 REST API / Ollama等)"]

    UI <-->|"HTTP REST & WebSocket\n(/api/*, /ws/session/*)"| API
    API <-->|"内蔵モード"| SIM
    API <-->|"PaperMCモード (ws://127.0.0.1:8765)"| PAPER
    API <-->|"POST /v1/chat/completions\n(未接続時はルールベース応答)"| LLM
```

## ディレクトリ構成

| パス | 役割 |
|---|---|
| `frontend/` | React + TypeScript + Vite + Google Blockly 3ペイン操作画面（Vanilla CSS） |
| `backend/` | Python 3.12 + FastAPI 中継サーバー、ステップ実行デバッガ、ASTルール診断、LLM連携 |
| `plugin/` | PaperMC 1.21+ 用 Java プラグイン (`McBlocklyBridge` / RaspberryJuice系拡張) |
| `minecraft/` | PaperMC 1.21.4 Docker Compose 構成と起動手順 |

## クイックスタート（内蔵シミュレーターモード）

Minecraftサーバーを起動していなくても、Web画面とFastAPIだけで**完全なデバッグ体験**をすぐに確認できます。

### 1. バックエンド起動

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. フロントエンド起動

```bash
cd frontend
npm install
npm run dev
```

ブラウザで `http://localhost:5173` を開きます。

### 3. 主なデバッグ機能

- **0.5秒自動ウェイト実行**: `▶ 実行` を押すと、1アクション・1条件判定ごとに自動ウェイト（デフォルト **0.5秒**、ヘッダーから `0.2秒 / 0.5秒 / 1.0秒 / 1.5秒` 切替可）を挿入してスローモーション実行します。
- **リアルタイム・ブロックハイライト**: 現在実行中／判定中のBlocklyブロックが自動でハイライトされます。実況ログや診断カードの項目をクリックすると、該当ブロックを強調表示してスクロール移動します。
- **判定結果の実況ログ**: `もし〜なら` や `〜までくり返す` の評価時に、`はい (TRUE)` / `いいえ (FALSE)` と周囲のブロック名を日本語で実況出力します。
- **1ステップ実行・一時停止・停止**: `⏭ 1ステップ`、`⏸ 一時停止`、`⏹ 停止` で自由な位置で動作を確認できます。
- **ワンボタンリセット**: `🔄 ステージリセット` でステージ内のブロック配置（設置した橋・壊した壁）とエージェント位置・向きを即座に初期化します。
- **ルールベース診断 & AIチューター**: BlocklyのAST構造をリアルタイム解析して警告・改善ヒントを表示し、チャット欄で現在のプログラム・ログを踏まえた指導を受けられます。

## 4つのステージプリセット

| ステージID | 名前 | 学習テーマ |
|---|---|---|
| `stage1_basic` | ステージ1: はじめての移動 | 前進・右折を組み合わせて金のゴールを目指す |
| `stage2_obstacle` | ステージ2: 壁を調べてよけよう | 正面の石の壁をセンサーで検知し、よけてゴールする |
| `stage3_bridge` | ステージ3: 水をこえて橋をかけよう | 前の足元が「水」のときに板材を置いて橋をかける |
| `stage4_sandbox` | フリーステージ: 自由実験 | 設置・破壊・条件分岐を自由に試す |

## PaperMC 実サーバーとの連携

詳細は [`minecraft/README.md`](minecraft/README.md) を参照してください。

1. プラグインビルド: `cd plugin && gradle test build` → `plugin/build/libs/mc-blockly-bridge-1.0.0.jar`
2. PaperMC起動: `cd minecraft && docker compose up -d`（Docker経由の場合は生成された `config.yml` の `websocket.host` を `0.0.0.0` に変更後再起動）
3. Web画面右上の **設定** モーダルで接続先を **PaperMC (WebSocket)** に切り替え、`ws://127.0.0.1:8765` を保存。
4. マイクラ内のチャットで `/mcdebug tp` を実行するとステージの観察地点にテレポートします。

## ローカルLLM（OpenAI互換API）連携

Ollama や LM Studio、vLLM などの OpenAI互換 REST API に対応しています。

- デフォルト設定（Ollama例）:
  - Base URL: `http://127.0.0.1:11434/v1`
  - Model: `qwen2.5:7b`
  - API Key: `ollama`
- Web画面右上の **設定** モーダルから変更・接続テスト可能です。
- ローカルLLMが未起動／接続不可の場合でもエラーで止まらず、AST解析と実況ログに基づく**ルールベース応答**に自動フォールバックします。

## テスト・ビルド確認コマンド

```bash
# Java PaperMC プラグイン
cd plugin && gradle test build

# Python FastAPI バックエンド
cd backend && .venv/bin/pytest -v

# React + Blockly フロントエンド
cd frontend && npm run build
```
