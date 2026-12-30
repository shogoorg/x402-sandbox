# x402 有料ツール対応 MCP サーバー

このサンプルでは、x402 決済プロトコルを使用して有料ツールを提供する MCP（Model Context Protocol）サーバーの作成方法を示します。

## 概要

このサーバーは以下のツールを公開します：

- **get_weather**（有料） - 指定した都市の天気データを返す（料金: $0.001）
- **ping**（無料） - `"pong"` を返す（支払い不要）

## セットアップ

1. `.env-local` を `.env` にコピーし、値を入力します：

```bash
cp .env-local .env
```

2. 環境変数を設定します：

   - `EVM_ADDRESS`: 支払いを受け取る EVM ウォレットアドレス
   - `FACILITATOR_URL`: x402 ファシリテーターの URL（デフォルト: https://x402.org/facilitator）
   - `PORT`: サーバーポート（デフォルト: 4022）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

## 実行

すべてのモードで、MCP ツールへシンプルに関数型スタイルで決済を追加できる `create_payment_wrapper` API を使用します。

### Simple モード（最初に試すのにおすすめ）

基本的な決済ラッパーの使用例：

```bash
python main.py simple
```

Simple モードで示す内容：

- 共通設定による決済ラッパーの作成
- ツールハンドラの決済ロジックによるラップ
- ネイティブなツール登録 API の利用
- 有料ツールと無料ツールの混在

### Advanced モード（本番向け機能）

監視・制御用のフック付き決済ラッパー：

```bash
python main.py advanced
```

Advanced モードで示す内容：

- 本番機能向けのサーバー側フック
- `on_before_execution`: レート制限・アクセス制御（処理中断が可能）
- `on_after_execution`: ログ記録・メトリクス収集
- `on_after_settlement`: 領収書発行・通知

### Existing Server モード

既存の MCP サーバーへ後から決済機能を追加する例：

```bash
python main.py existing
```

Existing Server モードで示す内容：

- 既存の MCP サーバーインスタンスへの x402 統合
- 最小限のコード変更での課金導入
- 再利用可能な決済ラッパーの作成

サーバーは `http://localhost:4022` で起動し、以下のエンドポイントを提供します：

- SSE エンドポイント: `GET /sse`
- メッセージエンドポイント: `POST /messages`
- ヘルスチェック: `GET /health`

## テスト

MCP クライアントサンプル（`examples/python/clients/mcp`）を使って接続・テストします：

```bash
cd ../../clients/mcp
python main.py simple
```

## 決済フロー

1. クライアントが `get_weather` ツールを呼び出す
2. サーバーが `PaymentRequired` データ付きの 402 エラーを返す
3. クライアントが支払いペイロードを作成して再送する
4. サーバーが支払いを検証し、ツールを実行して結果を返す
5. 支払いが精算され、領収書がレスポンスに含まれる

## アーキテクチャ

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐
│   MCP Client    │────▶│    MCPServer     │────▶│  x402Facilitator │
│  (with wallet)  │     │ + PaymentWrapper │     │  (verification)  │
│                 │◀────│  (paid tools)    │◀────│  (settlement)    │
└─────────────────┘     └──────────────────┘     └──────────────────┘
```

決済ラッパーは、個別のツールハンドラに対して支払い検証と精算を追加する軽量な関数です。
