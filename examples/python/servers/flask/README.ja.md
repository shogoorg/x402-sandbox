# x402 Flask サンプルサーバー

`x402` ミドルウェアを使用して API エンドポイントをペイウォールで保護する Flask サーバーのサンプルです。

```python
from flask import Flask, jsonify
from x402.http.middleware.flask import payment_middleware
from x402.http import HTTPFacilitatorClientSync, FacilitatorConfig, PaymentOption
from x402.http.types import RouteConfig
from x402.server import x402ResourceServerSync
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.mechanisms.svm.exact import ExactSvmServerScheme

app = Flask(__name__)

# Flask is sync, so use sync variants
facilitator = HTTPFacilitatorClientSync(FacilitatorConfig(url=facilitator_url))
server = x402ResourceServerSync(facilitator)
server.register("eip155:84532", ExactEvmServerScheme())
server.register("solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", ExactSvmServerScheme())

routes = {
    "GET /weather": RouteConfig(
        accepts=[
            PaymentOption(scheme="exact", price="$0.01", network="eip155:84532", pay_to=evm_address),
            PaymentOption(scheme="exact", price="$0.01", network="solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", pay_to=svm_address),
        ]
    ),
}
payment_middleware(app, routes=routes, server=server)

@app.route("/weather")
def get_weather():
    return jsonify({"weather": "sunny", "temperature": 70})
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の有効な EVM アドレス（Base Sepolia）
- 支払い受取用の有効な SVM アドレス（Solana Devnet）
- 利用したい決済ネットワークに対応するファシリテーターの URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

2. 必要な環境変数を設定します：

- `EVM_ADDRESS` - 支払いを受け取る Ethereum アドレス（Base Sepolia）
- `SVM_ADDRESS` - 支払いを受け取る Solana アドレス（Solana Devnet）
- `FACILITATOR_URL` - ファシリテーターのエンドポイント URL（任意、デフォルトは本番用）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

4. サーバーを起動します：

```bash
uv run python main.py
```

サーバーは http://localhost:4021 で起動します。

## サンプルエンドポイント

| エンドポイント | 課金 | 価格 |
|----------------|------|------|
| `GET /health` | 不要 | - |
| `GET /weather` | 必要 | $0.01 USDC |
| `GET /premium/content` | 必要 | $0.01 USDC |

## レスポンス形式

### Payment Required (402)

```
$ curl -i http://localhost:4021/weather

HTTP/1.1 402 Payment Required
content-type: application/json
payment-required: <base64-encoded JSON>

{}
```

`payment-required` ヘッダーには、支払い要件が Base64 エンコードされた JSON として含まれます。
注: `amount` は最小単位（atomic units）で表されます（例: USDC は 6 桁小数のため `10000` = $0.01 USDC）：

```json
{
  "x402Version": 2,
  "error": "Payment required",
  "resource": {
    "url": "http://localhost:4021/weather"
  },
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:84532",
      "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
      "amount": "10000",
      "payTo": "0x...",
      "maxTimeoutSeconds": 300,
      "extra": {
        "name": "USDC",
        "version": "2"
      }
    }
  ]
}
```

### 成功レスポンス (200)

支払いが検証されると、保護されたエンドポイントから要求されたデータが返されます：

```
HTTP/1.1 200 OK
content-type: application/json

{"report":{"weather":"sunny","temperature":70}}
```

## サンプルの拡張

```python
routes = {
    "GET /your-endpoint": RouteConfig(
        accepts=[
            # EVM payment option
            PaymentOption(
                scheme="exact",
                price="$0.10",
                network="eip155:84532",
                pay_to=EVM_ADDRESS,
            ),
            # SVM payment option
            PaymentOption(
                scheme="exact",
                price="$0.10",
                network="solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
                pay_to=SVM_ADDRESS,
            ),
        ]
    ),
}

@app.route("/your-endpoint")
def your_endpoint():
    return jsonify({"data": "your response"})
```

## 価格の設定方法

価格の指定方法は 2 通りあります：

```python
# String format (uses default USDC)
price="$0.01"

# AssetAmount object (explicit asset)
price=AssetAmount(
    amount="10000",  # $0.01 USDC (6 decimals)
    asset="0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    extra={"name": "USDC", "version": "2"},
)
```

## ネットワーク識別子

ネットワーク識別子には [CAIP-2](https://github.com/ChainAgnostic/CAIPs/blob/main/CAIPs/caip-2.md) 形式を使用します：

**EVM ネットワーク:**
- `eip155:84532` — Base Sepolia
- `eip155:8453` — Base Mainnet

**SVM ネットワーク:**
- `solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1` — Solana Devnet
- `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` — Solana Mainnet
