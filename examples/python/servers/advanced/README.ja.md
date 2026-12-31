# x402 FastAPI Advanced サンプル

EVM・SVM・TVM にまたがる動的価格設定、決済ルーティング、ライフサイクルフック、API ディスカバリなどの高度な x402 パターンを示す FastAPI サーバーサンプルです。

```python
from fastapi import FastAPI
from x402.http.middleware.fastapi import PaymentMiddlewareASGI
from x402.http import HTTPFacilitatorClient, FacilitatorConfig, PaymentOption
from x402.http.types import RouteConfig
from x402.server import x402ResourceServer
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.mechanisms.svm.exact import ExactSvmServerScheme
from x402.mechanisms.tvm.exact import ExactTvmServerScheme

app = FastAPI()

server = x402ResourceServer(HTTPFacilitatorClient(FacilitatorConfig(url=facilitator_url)))
server.register("eip155:84532", ExactEvmServerScheme())
server.register("solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", ExactSvmServerScheme())
server.register("tvm:-3", ExactTvmServerScheme())

routes = {
    "GET /weather": RouteConfig(
        accepts=[
            PaymentOption(scheme="exact", price="$0.01", network="eip155:84532", pay_to=evm_address),
            PaymentOption(scheme="exact", price="$0.01", network="solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", pay_to=svm_address),
            PaymentOption(scheme="exact", price="$0.001", network="tvm:-3", pay_to=tvm_address),
        ]
    ),
}
app.add_middleware(PaymentMiddlewareASGI, routes=routes, server=server)

@app.get("/weather")
async def get_weather():
    return {"weather": "sunny", "temperature": 70}
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 1 つ以上のネットワーク用の支払い受取アドレス（任意）：
  - Base Sepolia 用 EVM アドレス
  - Solana Devnet 用 SVM アドレス
  - TON テストネット／メインネット用 TVM アドレス
- 利用したい決済ネットワークに対応するファシリテーターの URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

2. 必要な環境変数を設定します：

- `EVM_ADDRESS` - 支払いを受け取る Ethereum アドレス（Base Sepolia）
- `SVM_ADDRESS` - 支払いを受け取る Solana アドレス（Solana Devnet）
- `TVM_ADDRESS` - TVM 決済を受け取る TON ウォレットアドレス
- `TVM_NETWORK` - TVM CAIP-2 ネットワーク（任意、デフォルト: `tvm:-3`）
- `FACILITATOR_URL` - ファシリテーターのエンドポイント URL（任意、デフォルトは本番用）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

4. サーバーを起動します：

```bash
uv run python all_networks.py       # All supported networks with optional chain configuration
uv run python hooks.py              # Payment lifecycle hooks
uv run python dynamic_price.py      # Dynamic pricing
uv run python dynamic_pay_to.py     # Dynamic payment routing
uv run python custom_token.py       # Custom token parser
uv run python bazaar.py             # Bazaar AI discovery
uv run python paywall.py            # Browser-based payment UI
```

サーバーは http://localhost:4021 で起動します。

## サンプルエンドポイント

| エンドポイント | 課金 | 価格 | 機能 |
|----------------|------|------|------|
| `GET /health` | 不要 | - | ヘルスチェック |
| `GET /weather` | 必要 | $0.01 USDC | 固定価格、Bazaar 拡張 |
| `GET /weather-dynamic` | 必要 | $0.001-$0.005 USDC | 動的価格設定（`tier` パラメータ） |
| `GET /weather-pay-to` | 必要 | $0.001 USDC | 動的受取先（`country` パラメータ） |
| `GET /premium/*` | 必要 | $0.01 USDC | ブラウザ UI 付きペイウォール |

## レスポンス形式

### Payment Required (402)

```
$ curl -i http://localhost:4021/weather

HTTP/1.1 402 Payment Required
content-type: application/json
payment-required: <base64-encoded JSON>

{}
```

`payment-required` ヘッダーには支払い要件が Base64 エンコードされた JSON として含まれます。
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
            # TVM payment option
            PaymentOption(
                scheme="exact",
                price="$0.10",
                network="tvm:-3",
                pay_to=TVM_ADDRESS,
            ),
        ]
    ),
}

@app.get("/your-endpoint")
async def your_endpoint():
    return {"data": "your response"}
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

**TVM ネットワーク:**
- `tvm:-3` — TON Testnet
- `tvm:-239` — TON Mainnet

## 高度な機能

### ペイウォール（ブラウザ決済 UI）

人間ユーザー向けにブラウザベースの決済インターフェースを追加できます：

```python
from x402.http.paywall import create_paywall, evm_paywall, svm_paywall

paywall = (
    create_paywall()
    .with_network(evm_paywall)
    .with_network(svm_paywall)
    .with_config(app_name="My App", testnet=True)
    .build()
)

app.add_middleware(
    PaymentMiddlewareASGI,
    routes=routes,
    server=server,
    paywall_provider=paywall,
)
```

**ユースケース:** ブラウザユーザーが有料エンドポイントへアクセスした際、生の 402 レスポンスの代わりに決済 UI を表示します。EVM（Base）および SVM（Solana）の両ネットワークに対応しています。

### Bazaar 拡張

構造化された入出力スキーマによって AI エージェントからの自動発見を有効にします：

```python
from x402.extensions.bazaar import declare_discovery_extension, bazaar_resource_server_extension, OutputConfig

server.register_extension(bazaar_resource_server_extension)

RouteConfig(
    accepts=[...],
    extensions={
        **declare_discovery_extension(
            input={"city": "San Francisco"},
            input_schema={
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
            output=OutputConfig(
                example={"weather": "sunny", "temperature": 70},
                schema={
                    "properties": {
                        "weather": {"type": "string"},
                        "temperature": {"type": "number"},
                    },
                    "required": ["weather", "temperature"],
                },
            ),
        )
    },
)
```

**ユースケース:** AI エージェントや自動化クライアントから API を発見可能にし、プログラムによるサービス検出・統合を実現します。

### 動的価格設定（Dynamic Pricing）

HTTP リクエストコンテキストに応じて価格を動的に設定します：

```python
def get_dynamic_price(context: HTTPRequestContext) -> str:
    tier = context.adapter.get_query_param("tier") or "standard"
    return "$0.005" if tier == "premium" else "$0.001"

RouteConfig(
    accepts=[
        PaymentOption(
            scheme="exact",
            price=lambda context: get_dynamic_price(context),
            network=EVM_NETWORK,
            pay_to=EVM_ADDRESS,
        ),
    ],
)
```

**ユースケース:** ティア別課金、ユーザー別課金、コンテンツ別課金など、リクエストに応じて価格が変わるシナリオに適しています。

### 動的受取先（Dynamic Pay-To）

リクエストコンテキストに応じて支払いを異なるアドレスへルーティングします：

```python
ADDRESS_LOOKUP = {"US": addr_us, "UK": addr_uk, "CA": addr_ca}

def get_dynamic_pay_to(context: HTTPRequestContext) -> str:
    country = context.adapter.get_query_param("country") or "US"
    return ADDRESS_LOOKUP.get(country, default_address)

RouteConfig(
    accepts=[
        PaymentOption(
            scheme="exact",
            pay_to=lambda context: get_dynamic_pay_to(context),
            price="$0.001",
            network=EVM_NETWORK,
        ),
    ],
)
```

**ユースケース:** アクセス対象のリソースに応じて異なる売り手、クリエイター、サービス提供者へ支払いを振り分けるマーケットプレイスアプリに適しています。

### フック（Hooks）

支払いの検証・精算の前後にカスタムロジックを追加できます：

```python
from x402 import VerifyContext, SettleResultContext, AbortResult

def before_verify_hook(context: VerifyContext) -> None | AbortResult:
    print(f"Verifying payment: {context}")
    # Return AbortResult(reason="...") to abort

def after_settle_hook(context: SettleResultContext) -> None:
    print(f"Payment settled: {context}")

server.on_before_verify(before_verify_hook)
server.on_after_verify(after_verify_hook)
server.on_verify_failure(on_verify_failure_hook)
server.on_before_settle(before_settle_hook)
server.on_after_settle(after_settle_hook)
server.on_settle_failure(on_settle_failure_hook)
```

**ユースケース:** 決済イベントの DB／監視システムへの記録、決済前のカスタムバリデーション、失敗時のリトライ／リカバリ処理、決済成功後の副作用（通知・DB 更新等）の実行。

### カスタムトークン（Custom Tokens）

特定ネットワーク向けにカスタムトークン変換を定義します：

```python
from x402.schemas import AssetAmount

def custom_money_parser(amount: float, network: str) -> AssetAmount | None:
    if network == "eip155:100":  # Gnosis Chain
        return AssetAmount(
            amount=str(int(amount * 1e18)),
            asset="0xe91d153e0b41518a2ce8dd3d7944fa863463a97d",  # WXDAI
            extra={"token": "Wrapped XDAI"},
        )
    return None  # Fall back to default USDC

evm_scheme = ExactEvmServerScheme()
evm_scheme.register_money_parser(custom_money_parser)
server.register(EVM_NETWORK, evm_scheme)
```

**ユースケース:** USDC 以外のトークンで支払いを受け付けたい場合や、条件に応じて異なるトークンを使い分けたい場合（例: 高額決済は DAI、特定ネットワークではカスタムトークン）に適しています。

### Cardano

`all_networks.py` は Cardano Preprod にも対応しています。`uv sync` で依存関係をインストールした後、`CARDANO_NETWORK=cardano:preprod` を設定してください。クライアントでは `CARDANO_MNEMONIC` と `BLOCKFROST_PROJECT_ID`、サーバーでは `CARDANO_ADDRESS`、ファシリテーターでは `BLOCKFROST_PROJECT_ID` のみを使用します。`FACILITATOR_URL` には Cardano 対応ファシリテーターを指定してください。デフォルトの USD 価格は Preprod USDM を使用するため、購入側には USDM と手数料・最小 UTxO デポジット用の ADA が必要です。

`CARDANO_RPC_URL` は Preprod Blockfrost URL を上書きします。別のネットワークを選択する場合は、対応するプロバイダー URL とプロジェクト ID を指定してください。明示的な ADA 価格、スクリプト決済、Masumi 見積もり、確認ポリシーの詳細は [Cardano メカニズムガイド](../../../../python/x402/mechanisms/cardano/README.md) を参照してください。
