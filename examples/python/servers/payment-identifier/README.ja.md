# Payment-Identifier 拡張 サーバーサンプル

**冪等（idempotent）**な決済処理のために `payment-identifier` 拡張を実装する方法を示すサーバーサンプルです。

## 動作の仕組み

1. サーバーは `PaymentRequired` レスポンスで `payment-identifier` 拡張のサポートを広告
2. サーバーは受信した `PaymentPayload` から `extract_payment_identifier()` で Payment ID を抽出
3. 精算後、サーバーは Payment ID をキーにしてレスポンスをキャッシュ
4. 同じ Payment ID の重複リクエストには、決済処理を行わずにキャッシュ済みレスポンスを返却

```python
from x402.extensions.payment_identifier import (
    PAYMENT_IDENTIFIER,
    declare_payment_identifier_extension,
    extract_payment_identifier,
)
from x402.server import x402ResourceServer

server = x402ResourceServer(facilitator)

# Advertise extension support in route config
routes = {
    "GET /weather": RouteConfig(
        accepts=[...],
        extensions={
            PAYMENT_IDENTIFIER: declare_payment_identifier_extension(required=False),
        },
    ),
}

# Cache response after settlement
async def after_settle(ctx):
    payment_id = extract_payment_identifier(ctx.payment_payload)
    if payment_id:
        idempotency_cache[payment_id] = cached_response

server.on_after_settle(after_settle)
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の有効な EVM アドレス（Base Sepolia）

## セットアップ

1. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

2. `.env-local` を `.env` にコピーし、EVM アドレスを設定します：

```bash
cp .env-local .env
```

必須環境変数：

- `EVM_ADDRESS` - 支払いを受け取る Ethereum アドレス

3. サーバーを起動します：

```bash
uv run python main.py
```

## 期待される出力

```
Payment-Identifier Example Server
   Listening at http://localhost:4022

Idempotency Configuration:
   - Cache TTL: 1 hour
   - Payment ID: optional (required: false)

How it works:
   1. Client sends payment with a unique payment ID
   2. Server caches the response keyed by payment ID
   3. If same payment ID is seen within 1 hour, cached response is returned
   4. No duplicate payment processing occurs
```

リクエスト受信時：

```
[Idempotency] Checking payment ID: pay_7d5d747be160e280504c099d984bcfe0
[Idempotency] Cache MISS - proceeding with payment
[Idempotency] Caching response for payment ID: pay_7d5d747be160e280504c099d984bcfe0

[Idempotency] Checking payment ID: pay_7d5d747be160e280504c099d984bcfe0
[Idempotency] Cache HIT - returning cached response (age: 2s)
```

## クライアントでのテスト

別ターミナルで [payment-identifier クライアントサンプル](../../clients/payment-identifier) を実行します：

```bash
cd ../../clients/payment-identifier
uv run python main.py
```

## 拡張設定

### 任意の Payment ID（デフォルト）

```python
extensions={
    PAYMENT_IDENTIFIER: declare_payment_identifier_extension(required=False),
}
```

クライアントは任意で Payment ID を付与できます。付与された場合は冪等性が有効になります。

### 必須の Payment ID

```python
extensions={
    PAYMENT_IDENTIFIER: declare_payment_identifier_extension(required=True),
}
```

クライアントは必ず Payment ID を付与する必要があり、未付与のリクエストは拒否されます。

## 本番運用での考慮事項

1. インメモリ dict の代わりに**分散キャッシュ**（Redis、Memcached 等）を使用する
2. ユースケースに応じて**適切な TTL** を設定する
3. マルチエンドポイントサーバーでは、ルート／メソッドを含めた**キャッシュキー構造**を検討する
4. パフォーマンス最適化のため**キャッシュヒット率を監視**する

