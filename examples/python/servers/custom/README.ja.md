# x402 カスタムサーバー（Python）

`x402-fastapi` のような既製ミドルウェアを使わず、x402 の決済処理を手動実装する方法を示すサンプルです。

```python
from x402.http import HTTPFacilitatorClient, FacilitatorConfig
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.server import x402ResourceServer

resource_server = x402ResourceServer(
    HTTPFacilitatorClient(FacilitatorConfig(url=facilitator_url))
).register("eip155:84532", ExactEvmServerScheme())

# In your request handler:
if not payment_header:
    payment_required = resource_server.create_payment_required_response([requirements], resource)
    return JSONResponse(status_code=402, headers={"PAYMENT-REQUIRED": encode(payment_required)})

payment_payload = decode(payment_header)
verify_result = await resource_server.verify_payment(payment_payload, requirements)
if not verify_result.is_valid:
    return JSONResponse(status_code=402, content={"error": verify_result.invalid_reason})

# Execute handler, then settle
settle_result = await resource_server.settle_payment(payment_payload, requirements)
response.headers["PAYMENT-RESPONSE"] = encode(settle_result)
```

## 前提条件

- Python 3.10+（[pyenv](https://github.com/pyenv/pyenv) でインストール）
- uv（[astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の有効な EVM アドレス
- 利用したい決済ネットワークに対応するファシリテーターの URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

必要な環境変数を設定します：

- `EVM_ADDRESS` - 支払いを受け取る Ethereum アドレス（Base Sepolia）
- `SVM_ADDRESS` - 支払いを受け取る Solana アドレス（Solana Devnet）
- `FACILITATOR_URL` - ファシリテーターのエンドポイント URL（任意、デフォルト: `"https://x402.org/facilitator"`）

2. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

3. サーバーを起動します：

```bash
uv run python main.py
```

または uvicorn で直接起動します：

```bash
uv run uvicorn main:app --host 0.0.0.0 --port 4021 --reload
```

## サーバーのテスト

サンプルクライアントのいずれかを使用してサーバーをテストできます：

### httpx クライアントを使用する場合

```bash
cd ../../clients/httpx
# Ensure .env is setup
uv run python main.py
```

### requests クライアントを使用する場合

```bash
cd ../../clients/requests
# Ensure .env is setup
uv run python main.py
```

これらのクライアントは以下を実演します：

1. 初回リクエストを送信して支払い要件を取得
2. 支払い要件を処理
3. 支払いトークンを付けて 2 回目のリクエストを送信

## サンプルエンドポイント

このサーバーには、アクセスに Base Sepolia 上の 0.001 USDC の支払いが必要な `/weather` エンドポイントが 1 つ含まれており、指定された都市の天気データを返します。

## HTTP ヘッダー

### リクエストヘッダー

支払いを送信する際は、以下のいずれかのヘッダーを含めます（後方互換性のため両方サポートされています）：

| ヘッダー | プロトコル | 説明 |
| -------- | ---------- | ---- |
| `PAYMENT-SIGNATURE` | v2 | Base64 エンコードされた JSON 支払いペイロード |
| `X-PAYMENT` | v1 | Base64 エンコードされた JSON 支払いペイロード |

支払い付きリクエストの例：

```
GET /weather HTTP/1.1
Host: localhost:4021
PAYMENT-SIGNATURE: eyJwYXltZW50IjoiLi4uIn0=
```

### レスポンスヘッダー

| ヘッダー | ステータス | 説明 |
| -------- | ---------- | ---- |
| `PAYMENT-REQUIRED` | 402 | 支払い要件を含む Base64 エンコード JSON |
| `PAYMENT-RESPONSE` | 200 | 精算詳細を含む Base64 エンコード JSON |

## レスポンス形式

### Payment Required (402)

```
HTTP/1.1 402 Payment Required
Content-Type: application/json
PAYMENT-REQUIRED: <base64-encoded JSON>

{"error":"Payment Required","message":"This endpoint requires payment"}
```

`PAYMENT-REQUIRED` ヘッダーには支払い要件が Base64 エンコードされた JSON として含まれます：

```json
{
  "x402Version": 2,
  "error": "Payment required",
  "resource": {
    "url": "http://localhost:4021/weather",
    "description": "Weather data",
    "mimeType": "application/json"
  },
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:84532",
      "amount": "1000",
      "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
      "payTo": "0x...",
      "maxTimeoutSeconds": 300,
      "extra": {
        "name": "USDC",
        "version": "2",
        "resourceUrl": "http://localhost:4021/weather"
      }
    }
  ]
}
```

### 成功レスポンス（支払い済み）

```
HTTP/1.1 200 OK
Content-Type: application/json
PAYMENT-RESPONSE: <base64-encoded JSON>

{"city":"San Francisco","weather":"foggy","temperature":60,"timestamp":"2024-01-01T12:00:00.000000"}
```

`PAYMENT-RESPONSE` ヘッダーには精算詳細が Base64 エンコードされた JSON として含まれます：

```json
{
  "success": true,
  "transaction": "0x...",
  "network": "eip155:84532",
  "payer": "0x...",
  "requirements": {
    "scheme": "exact",
    "network": "eip155:84532",
    "amount": "1000",
    "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    "payTo": "0x...",
    "maxTimeoutSeconds": 300,
    "extra": {
      "name": "USDC",
      "version": "2",
      "resourceUrl": "http://localhost:4021/weather"
    }
  }
}
```

## 決済フロー

カスタム実装では、x402 決済フローの各ステップを示します：

1. **リクエスト受信** — ミドルウェアがすべてのリクエストをインターセプト
2. **ルート確認** — 対象ルートが課金を必要とするか判定
3. **支払い確認** — `PAYMENT-SIGNATURE` または `X-PAYMENT` ヘッダーを確認
4. **分岐**：
   - **支払いなし**: `PAYMENT-REQUIRED` ヘッダーに要件を載せて 402 を返却
   - **支払いあり**: ファシリテーターで検証
5. **検証** — 支払い署名と有効性をチェック
6. **ハンドラ実行** — 保護されたエンドポイントのハンドラを実行
7. **精算** — オンチェーンで支払いを精算（2xx レスポンス時）
8. **レスポンス** — `PAYMENT-RESPONSE` ヘッダーに精算詳細を付与

## 実装のポイント

### 支払い要件の定義

```python
from dataclasses import dataclass
from x402.schemas import Network

@dataclass
class RoutePaymentConfig:
    scheme: str
    price: str
    network: Network
    pay_to: str
    description: str
    mime_type: str

route_configs: dict[str, RoutePaymentConfig] = {
    "GET /weather": RoutePaymentConfig(
        scheme="exact",
        price="$0.001",
        network="eip155:84532",
        pay_to=evm_address,
        description="Weather data",
        mime_type="application/json",
    ),
}
```

### 支払いの確認

```python
payment_header = request.headers.get("payment-signature") or request.headers.get("x-payment")

if not payment_header:
    payment_required = resource_server.create_payment_required_response(
        [requirements],
        resource={
            "url": str(request.url),
            "description": route_config.description,
            "mime_type": route_config.mime_type,
        },
    )
    requirements_header = base64.b64encode(
        json.dumps(payment_required.model_dump(by_alias=True)).encode()
    ).decode()

    return JSONResponse(
        status_code=402,
        content={"error": "Payment Required", "message": "This endpoint requires payment"},
        headers={"PAYMENT-REQUIRED": requirements_header},
    )
```

### 支払いの検証

```python
payment_payload_dict = json.loads(base64.b64decode(payment_header).decode("utf-8"))
payment_payload = PaymentPayload.model_validate(payment_payload_dict)
verify_result = await resource_server.verify_payment(payment_payload, requirements)

if not verify_result.is_valid:
    return JSONResponse(
        status_code=402,
        content={"error": "Invalid Payment", "reason": verify_result.invalid_reason},
    )
```

### 支払いの精算

```python
settle_result = await resource_server.settle_payment(payment_payload, requirements)
settlement_header = base64.b64encode(
    json.dumps(settle_result.model_dump(by_alias=True)).encode()
).decode()
response.headers["PAYMENT-RESPONSE"] = settlement_header
```

## ミドルウェア方式 vs カスタム実装の比較

| 観点 | ミドルウェア使用 (`PaymentMiddlewareASGI`) | カスタム実装 |
| ---- | ------------------------------------------ | ------------ |
| コード量 | 約 10 行 | 約 150 行 |
| 自動検証 | ✅ あり | ❌ 手動 |
| 自動精算 | ✅ あり | ❌ 手動 |
| ヘッダー管理 | ✅ 自動 | ❌ 手動 |
| 柔軟性 | 限定的 | ✅ 完全制御 |
| エラー処理 | ✅ 組み込み | ❌ 独自実装 |
| 保守 | x402 チーム | 自前保守 |

## 使い分けの目安

**ミドルウェア（`PaymentMiddlewareASGI`, `flask_payment_middleware`）を使う場合：**

- 標準的なアプリケーションを構築するとき
- 素早く統合したいとき
- 自動決済処理を優先したいとき
- 対応フレームワーク（FastAPI, Flask）を使うとき

**カスタム実装を使う場合：**

- 未対応フレームワーク（Starlette, Django 等）を使うとき
- フローを完全に制御したいとき
- カスタムエラー処理が必要なとき
- 内部動作を理解したいとき
- 独自の抽象化を構築するとき

## 他フレームワークへの応用

他のフレームワークでこのパターンを使用するには：

1. 利用フレームワーク向けのミドルウェア関数を作成
2. ルートごとに支払い要件を確認
3. `x402ResourceServer` で支払いの検証・精算を実行
4. レスポンスをインターセプトして精算ヘッダーを付与

`main.py` のパターンは任意の Python ASGI/WSGI Web フレームワークに応用できます。

