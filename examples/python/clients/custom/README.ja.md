# カスタム x402 クライアントサンプル

このサンプルでは、`x402HttpxClient` や `x402_requests` のような便利ラッパーを使わず、コアパッケージのみを用いて x402 の決済処理を手動実装する方法を示します。

このアプローチは以下のケースに適しています：
- 決済フローの全ステップを完全に制御したい場合
- 標準外の HTTP ライブラリと統合したい場合
- 独自のリトライロジックや決済選択戦略を実装したい場合

## x402 v2 プロトコルヘッダー

| ヘッダー | 方向 | 目的 |
|----------|------|------|
| `PAYMENT-REQUIRED` | Server → Client | 支払い要件（402 レスポンス内） |
| `PAYMENT-SIGNATURE` | Client → Server | 署名済み支払いペイロード（リトライリクエスト） |
| `PAYMENT-RESPONSE` | Server → Client | 精算確認情報（成功レスポンス） |

## 決済フロー

```
┌────────────────────────────────────────────────────────────────────┐
│                     Custom x402 Payment Flow                       │
└────────────────────────────────────────────────────────────────────┘

    Client                                              Server
      │                                                   │
      │  1. GET /resource                                 │
      │ ─────────────────────────────────────────────────>│
      │                                                   │
      │  2. 402 Payment Required                          │
      │     PAYMENT-REQUIRED: base64({accepts, ...})      │
      │ <─────────────────────────────────────────────────│
      │                                                   │
      │  3. 支払い要件をデコード                           │
      │     decode_payment_required_header()              │
      │                                                   │
      │  4. 署名済み支払いを作成                           │
      │     client.create_payment_payload()               │
      │                                                   │
      │  5. GET /resource                                 │
      │     PAYMENT-SIGNATURE: base64({payload, ...})     │
      │ ─────────────────────────────────────────────────>│
      │                                                   │
      │  6. 200 OK                                        │
      │     PAYMENT-RESPONSE: base64({tx, ...})           │
      │ <─────────────────────────────────────────────────│
      │                                                   │
```

## セットアップ

1. 環境変数テンプレートをコピーします：
   ```bash
   cp .env-local .env
   ```

2. `.env` に設定値を入力します：
   - `EVM_PRIVATE_KEY`: EVM ウォレットの秘密鍵（`0x` 付き）
   - `SVM_PRIVATE_KEY`: Solana ウォレットの秘密鍵（base58）
   - `RESOURCE_SERVER_URL`: x402 対応サーバーの URL
   - `ENDPOINT_PATH`: 保護されたエンドポイントのパス

3. 依存関係をインストールします：
   ```bash
   uv sync --reinstall-package x402
   ```

## 実行

```bash
uv run python main.py
```

## 実装のポイント

### 1. クライアントのセットアップ

```python
from x402 import x402Client
from x402.mechanisms.evm.exact.register import register_exact_evm_client

client = x402Client()
register_exact_evm_client(client, EthAccountSigner(account))
```

### 2. Payment Required (402) の検知

```python
response = await http.get(url)

if response.status_code == 402:
    payment_required_header = response.headers.get("PAYMENT-REQUIRED")
    payment_required = decode_payment_required_header(payment_required_header)
```

### 3. 支払いの作成

```python
payment_payload = await client.create_payment_payload(payment_required)
payment_header = encode_payment_signature_header(payment_payload)
```

### 4. 支払い付きでリトライ

```python
response = await http.get(
    url,
    headers={"PAYMENT-SIGNATURE": payment_header},
)
```

### 5. 精算レスポンスの処理

```python
if response.status_code == 200:
    settlement_header = response.headers.get("PAYMENT-RESPONSE")
    settlement = decode_payment_response_header(settlement_header)
    print(f"Transaction: {settlement.transaction}")
```

## カスタム決済選択

複数の支払いオプションが提示される場合、カスタムセレクター関数を渡せます：

```python
def select_payment(version: int, requirements: list) -> PaymentRequirements:
    # Prefer Solana if available
    for req in requirements:
        if req.network.startswith("solana:"):
            return req
    return requirements[0]

client = x402Client(payment_requirements_selector=select_payment)
```

## 便利ラッパーとの比較

| 観点 | Custom（本サンプル） | x402HttpxClient |
|------|----------------------|-----------------|
| 制御性 | 完全に手動制御 | 自動 |
| コード量 | やや冗長 | 簡潔 |
| 柔軟性 | 最大 | 限定的 |
| ユースケース | カスタム統合向け | 標準利用向け |

## 関連サンプル

- `../httpx/` - 便利ラッパー `x402HttpxClient` の使用例
- `../requests/` - 便利ラッパー `x402_requests` の使用例
- `../advanced/` - フック、ポリシー、ビルダーパターンの例
