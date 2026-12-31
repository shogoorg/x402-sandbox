# Payment-Identifier 拡張 クライアントサンプル

決済時に**冪等性（idempotency）**を有効にするため、`payment-identifier` 拡張を使用する方法を示すクライアントサンプルです。

## 動作の仕組み

1. クライアントが `generate_payment_id()` で一意の Payment ID を生成
2. クライアントが `append_payment_identifier_to_extensions()` を使って `PaymentPayload` に Payment ID を含める
3. サーバーが Payment ID をキーにしてレスポンスをキャッシュ
4. 同じ Payment ID でのリトライリクエストは、決済を再処理せずキャッシュ済みレスポンスを返却

```python
from x402 import x402Client
from x402.extensions.payment_identifier import (
    append_payment_identifier_to_extensions,
    generate_payment_id,
)
from x402.http.clients import x402HttpxClient

client = x402Client()
# ... register schemes ...

# Generate a unique payment ID for this logical request
payment_id = generate_payment_id()

# Hook into payment flow to add the payment ID before payload creation
async def before_payment_creation(context):
    extensions = context.payment_required.extensions
    if extensions is not None:
        append_payment_identifier_to_extensions(extensions, payment_id)

client.on_before_payment_creation(before_payment_creation)

async with x402HttpxClient(client) as http:
    # First request - payment is processed
    response1 = await http.get(url)

    # Retry with same payment ID - cached response returned (no payment)
    response2 = await http.get(url)
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 稼働中の payment-identifier サーバー（[payment-identifier サーバーサンプル](../../servers/payment-identifier) を参照）
- 支払い用の有効な EVM 秘密鍵（USDC を保有する Base Sepolia）

## セットアップ

1. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

2. `.env-local` を `.env` にコピーし、秘密鍵を設定します：

```bash
cp .env-local .env
```

必須環境変数：

- `EVM_PRIVATE_KEY` - EVM 決済用の Ethereum 秘密鍵

3. payment-identifier サーバーを起動します（別ターミナル）：

```bash
cd ../../servers/payment-identifier
uv run python main.py
```

4. クライアントを実行します：

```bash
uv run python main.py
```

## 期待される出力

```
Generated Payment ID: pay_7d5d747be160e280504c099d984bcfe0

====================================================
First Request (with payment ID: pay_7d5d747be160e280504c099d984bcfe0)
====================================================
Making request to: http://localhost:4022/weather

Response (1523ms): {"report": {"weather": "sunny", "temperature": 70, "cached": false}}

Payment settled on eip155:84532

====================================================
Second Request (SAME payment ID: pay_7d5d747be160e280504c099d984bcfe0)
====================================================
Making request to: http://localhost:4022/weather

Expected: Server returns cached response without payment processing

Response (45ms): {"report": {"weather": "sunny", "temperature": 70, "cached": true}}

No payment processed - response served from cache!

====================================================
Summary
====================================================
   Payment ID: pay_7d5d747be160e280504c099d984bcfe0
   First request:  1523ms (payment processed)
   Second request: 45ms (cached)
   Cached response was 97% faster!
```

## ユースケース

- **ネットワーク障害**: 二重課金せずに失敗したリクエストを安全にリトライ
- **クライアントクラッシュ**: 永続化した Payment ID を使って再起動後にリクエストを再開
- **ロードバランシング**: 共有キャッシュにより同一リクエストが別サーバーに到達しても安全に処理
- **テスト**: 開発中に資金を消費せずリクエストをリプレイ

## ベストプラクティス

1. **リトライごとではなく論理リクエスト単位で Payment ID を生成する**
2. 長時間処理では再起動に耐えられるよう **Payment ID を永続化する**
3. 決済種別を識別しやすい**プレフィックス**（例: `order_`, `sub_`）を使用する
4. 異なる論理リクエスト間で **Payment ID を使い回さない**

