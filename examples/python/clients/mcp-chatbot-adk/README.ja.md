# Google ADK + MCP ツール + x402 決済対応チャットボット

Google ADK（Gemini API 経由の Gemini / Gemma モデル）による自然言語処理、MCP によるツール検出・実行、そして x402 による有料ツールの自動決済を組み合わせた対話型チャットボットです。

## アーキテクチャ

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   User Chat  │────▶│  Google ADK  │────▶│  MCP Client  │────▶│  MCP Server  │
│   (stdin)    │     │ Gemini/Gemma │     │  + x402      │     │  (tools)     │
│              │◀────│  (response)  │◀────│  (payment)   │◀────│  (paid/free) │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
```

## 動作の仕組み

1. **ユーザーがメッセージを入力**（例: `"What's the weather in Tokyo?"`）
2. **Google ADK エージェントが判断**し、会話内容に応じて呼び出す MCP ツールを決定
3. **x402 MCP クライアントがツールを実行** - 支払いが必要な場合、自動で支払い署名を作成・送信
4. **ツールの実行結果が ADK エージェントへ返却**され、自然言語の回答を生成
5. **ユーザーに回答を表示**

## 対応モデル（Gemini API 経由）

以下のモデルはすべて Google AI Studio の `GOOGLE_API_KEY`（または `GEMINI_API_KEY`）1 つで利用できます：

| モデル | 位置づけ | `ADK_SERVICE_TIER` | ADK クラス |
|---|---|---|---|
| `gemini-4-hydrogen` | デフォルト | 空欄（`standard`、デフォルト）または `flex` | `google.adk.models.Gemini` |
| `gemma-4-31b-it` | オプション | 空欄（`standard`） | `google.adk.models.Gemini` |

> **Gemini Developer API（Google AI Studio）利用時の注意:** `ADK_SERVICE_TIER=` を空欄にすると `standard` ティアが使用されます（対話チャットではこちらを推奨）。`ADK_SERVICE_TIER=flex` を設定すると、`types.GenerateContentConfig` 経由で `service_tier="flex"` が指定されます（コスト削減・レイテンシ増加）。

## セットアップ

1. `.env-local` を `.env` にコピーし、値を入力します：

```bash
cp .env-local .env
```

2. 環境変数を設定します：

   - `GOOGLE_API_KEY`: Google Gemini API キー（Gemini / Gemma 共通）
   - `ADK_MODEL`: モデル名（デフォルト: `gemini-4-hydrogen`、オプション: `gemma-4-31b-it`）
   - `ADK_SERVICE_TIER`: Gemini Developer API のサービスティア（任意。空欄で `standard`、`flex` 指定で Flex ティア）
   - `EVM_PRIVATE_KEY`: EVM ウォレットの秘密鍵（テストネット USDC 残高が必要）
   - `MCP_SERVER_URL`: MCP サーバーの URL（デフォルト: http://localhost:4022）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

## 実行

まず MCP サーバーを起動します（Python / TypeScript / Go のいずれでも可）：

```bash
# Python server
cd ../../servers/mcp
uv run python main.py simple

# Or TypeScript server
cd ../../../../typescript/examples/servers/mcp
pnpm dev

# Or Go server
cd ../../../../go/examples/servers/mcp
go run . simple
```

次にチャットボットを実行します：

```bash
uv run python main.py
```

## 会話例

```
Google ADK + MCP Chatbot with x402 Payments
======================================================================
ADK model initialized: gemini-4-hydrogen (Gemini)
Wallet address: 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb
Connecting to MCP server: http://localhost:4022
Connected to MCP server

Discovering tools from MCP server...
Found 2 tools:
   [paid] get_weather: Get current weather for a city. Requires payment of $0.001.
   [free] ping: A free health check tool
Converted to Google ADK tool format
======================================================================

Chat started! Try asking:
   - 'What's the weather in Tokyo?'
   - 'Can you ping the server?'
   - 'quit' to exit

You: What's the weather in San Francisco?

   Calling: get_weather
   Args: {"city": "San Francisco"}

  Payment requested for tool: get_weather
   Amount: 1000 (0x036CbD53842c5426634e7929541eC2318f3dCF7e)
   Network: eip155:84532
   Approving payment...

   Payment settled!
      Transaction: 0x...
   Result: {"city": "San Francisco", "weather": "sunny", "temperature": 65}

Bot: The weather in San Francisco is sunny with a temperature of 65°F!

You: quit

Closing connections...
Goodbye!
```

## 使用している MCP クライアントメソッド

このチャットボットで使用する MCP クライアントメソッドは以下の **4 つ**のみです：

| メソッド | 目的 | 呼び出しタイミング |
|----------|------|--------------------|
| `initialize()` | 接続の確立 | 起動時に 1 回 |
| `list_tools()` | 利用可能なツールの検出 | 接続後に 1 回 |
| `call_tool()` | ツールの実行（自動決済付き） | ADK エージェントがツールを使うたび |
| `close()` | クリーンな終了処理 | 終了時（コンテキストマネージャ経由） |

## クロス言語の相互運用性

この Python チャットボットは、**どの言語で実装された** x402 MCP サーバーにも接続できます：

- **Python サーバー**: `examples/python/servers/mcp/`
- **TypeScript サーバー**: `examples/typescript/servers/mcp/`
- **Go サーバー**: `examples/go/servers/mcp/`

すべてのサーバーが同じツールと x402 決済プロトコルを公開しているため、完全に相互運用できます。

## ポイント

- **必要な MCP メソッドは 4 つだけ**で完全なチャットボット連携が可能
- **決済は透過的** - x402 ラッパーが 402 レスポンスを自動処理
- **Google ADK がエージェントループを管理**し、`ADK_MODEL` で Gemini と Gemma モデルを切り替え可能
- **言語を問わず任意の x402 MCP サーバーと連携可能**
