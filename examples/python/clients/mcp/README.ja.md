# x402 決済対応 MCP クライアント

このサンプルでは、x402 決済プロトコルを使用してツール呼び出しの支払いを自動処理できる MCP（Model Context Protocol）クライアントの作成方法を示します。

## 概要

クライアントは x402 対応 MCP サーバーへ接続し、以下を実行します：
1. 利用可能なツールを検出（Discover）
2. 無料ツール（`ping`）を呼び出し
3. 有料ツール（`get_weather`）を自動決済付きで呼び出し
4. 呼び出し前に支払い要件を確認する方法を表示

## セットアップ

1. `.env-local` を `.env` にコピーし、値を入力します：

```bash
cp .env-local .env
```

2. 環境変数を設定します：
   - `EVM_PRIVATE_KEY`: EVM ウォレットの秘密鍵（テストネット残高が必要）
   - `MCP_SERVER_URL`: MCP サーバーの URL（デフォルト: http://localhost:4022）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

## 実行

まず MCP サーバーを起動します：

```bash
cd ../../servers/mcp
python main.py simple
```

次にクライアントを実行します：

### Simple モード（推奨）

簡単にセットアップできるファクトリ関数 `wrap_mcp_client_with_payment_from_config` を使用します：

```bash
python main.py simple
```

### Advanced モード

完全な制御のため、`x402MCPClient` を手動セットアップして使用します：

```bash
python main.py advanced
```

Advanced モードで示す内容：
- MCP クライアントと `x402Client` の手動作成
- クライアント側フック（`on_payment_required`, `on_before_payment`, `on_after_payment`）
- 内部クライアントインスタンスへのアクセス

## 期待される出力

```
🔌 Connecting to MCP server at: http://localhost:4022
💳 Using wallet: 0x...
✅ Connected to MCP server

📋 Discovering available tools...
Available tools:
   - get_weather: Get current weather for a city. Requires payment of $0.001.
   - ping: A free tool that returns pong

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
🆓 Test 1: Calling free tool (ping)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Response: pong
Payment made: False

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
💰 Test 2: Calling paid tool (get_weather)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

💰 Payment required for tool: get_weather
   Amount: 1000 (0x036CbD53842c5426634e7929541eC2318f3dCF7e)
   Network: eip155:84532
   Approving payment...

Response: {
  "city": "San Francisco",
  "weather": "sunny",
  "temperature": 65
}
Payment made: True

📦 Payment Receipt:
   Success: True
   Transaction: 0x...

✅ Demo complete!
```

## 決済フロー

```
┌──────────────┐                    ┌──────────────┐
│  MCP Client  │                    │  MCP Server  │
└──────┬───────┘                    └──────┬───────┘
       │                                   │
       │  1. callTool("get_weather")       │
       │──────────────────────────────────▶│
       │                                   │
       │  2. 402 PaymentRequired           │
       │◀──────────────────────────────────│
       │                                   │
       │  3. createPaymentPayload()        │
       │  (signs transaction)              │
       │                                   │
       │  4. callTool + PaymentPayload     │
       │──────────────────────────────────▶│
       │                                   │
       │                    5. verify()    │
       │                    6. execute()   │
       │                    7. settle()    │
       │                                   │
       │  8. Result + SettleResponse       │
       │◀──────────────────────────────────│
       │                                   │
```

## 設定オプション

### x402MCPClientOptions

```python
x402_mcp = x402MCPClient(
    mcp_client,
    payment_client,
    # Enable automatic payment (default: True)
    auto_payment=True,

    # Custom approval logic (optional)
    on_payment_requested=lambda context: (
        print(f"Pay {context.payment_required.accepts[0].amount}?"),
        True  # or False to deny
    )[1],
)
```

### フック

```python
# Called before payment is made
x402_mcp.on_before_payment(lambda context: print(f"About to pay for: {context.tool_name}"))

# Called after payment settles
x402_mcp.on_after_payment(lambda context: print(f"Payment settled: {context.settle_response.transaction}"))
```
