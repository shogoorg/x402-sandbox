# x402 ファシリテーターサンプル

x402 プロトコルの支払いをオンチェーンで検証・精算する FastAPI ベースのファシリテーターサービスです。

## 前提条件

- Python 3.10+（[pyenv](https://github.com/pyenv/pyenv) または [uv](https://docs.astral.sh/uv/) でインストール）
- uv パッケージマネージャ（[uv インストール手順](https://docs.astral.sh/uv/getting-started/installation/) を参照）
- 専用の EVM ファシリテーター秘密鍵（`0x` プレフィックス付き hex）
- 専用の SVM ファシリテーター秘密鍵（base58 エンコード）

ファシリテーターを起動して `GET /health` および `GET /supported` を応答させるだけであれば、形式の正しい鍵があれば十分です。`POST /settle` を実行する場合のみ、EVM 鍵へ Base Sepolia ETH、SVM 鍵へ Solana Devnet SOL を入金してください。

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

必要な環境変数を設定します：

- `EVM_PRIVATE_KEY` - Ethereum ファシリテーター秘密鍵（`0x` 付き hex）
- `SVM_PRIVATE_KEY` - Solana ファシリテーター秘密鍵（base58 エンコード）
- `PORT` - サーバーポート（任意、デフォルト: 4022）
- `EVM_RPC_URL` - カスタム EVM RPC URL（任意、デフォルト: Base Sepolia）

**⚠️ セキュリティ上の注意:** ファシリテーター鍵はオンチェーン決済に署名する鍵です。売り手の `payTo` ウォレットや買い手テストウォレットとは分離し、ファシリテーターのガス代／手数料分のみを入金してください。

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
uv run uvicorn main:app --port 4022
```

## API エンドポイント

### GET /supported

このファシリテーターが対応する決済スキームとネットワークを返します。

```json
{
  "kinds": [
    {
      "x402Version": 2,
      "scheme": "exact",
      "network": "eip155:84532"
    },
    {
      "x402Version": 2,
      "scheme": "exact",
      "network": "solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
      "extra": {
        "feePayer": "..."
      }
    }
  ],
  "extensions": [],
  "signers": {
    "eip155": ["0x..."],
    "solana": ["..."]
  }
}
```

### POST /verify

精算前に、支払いペイロードが要件を満たしているか検証します。

リクエスト：

```json
{
  "paymentPayload": {
    "x402Version": 2,
    "resource": {
      "url": "http://localhost:4021/weather",
      "description": "Weather data",
      "mimeType": "application/json"
    },
    "accepted": {
      "scheme": "exact",
      "network": "eip155:84532",
      "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
      "amount": "1000",
      "payTo": "0x...",
      "maxTimeoutSeconds": 300,
      "extra": {
        "name": "USDC",
        "version": "2"
      }
    },
    "payload": {
      "signature": "0x...",
      "authorization": {}
    }
  },
  "paymentRequirements": {
    "scheme": "exact",
    "network": "eip155:84532",
    "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    "amount": "1000",
    "payTo": "0x...",
    "maxTimeoutSeconds": 300,
    "extra": {
      "name": "USDC",
      "version": "2"
    }
  }
}
```

レスポンス（成功時）：

```json
{
  "isValid": true,
  "payer": "0x..."
}
```

レスポンス（失敗時）：

```json
{
  "isValid": false,
  "invalidReason": "invalid_signature"
}
```

### POST /settle

検証済みの支払いをオンチェーンへブロードキャストして精算します。

リクエストボディは `/verify` と同一です。

レスポンス（成功時）：

```json
{
  "success": true,
  "transaction": "0x...",
  "network": "eip155:84532",
  "payer": "0x..."
}
```

レスポンス（失敗時）：

```json
{
  "success": false,
  "errorReason": "insufficient_balance",
  "transaction": "",
  "network": "eip155:84532"
}
```

## サンプルの拡張

### ネットワークの追加

他ネットワーク向けにスキームを追加登録します：

```python
from x402 import x402Facilitator
from x402.mechanisms.evm.exact import register_exact_evm_facilitator
from x402.mechanisms.svm.exact import register_exact_svm_facilitator

facilitator = x402Facilitator()

register_exact_evm_facilitator(
    facilitator,
    evm_signer,
    networks="eip155:84532",
)

register_exact_svm_facilitator(
    facilitator,
    svm_signer,
    networks="solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1",
)
```

### ライフサイクルフック

verify / settle の前後にカスタム処理を追加できます：

```python
from x402 import x402Facilitator
from x402.schemas import AbortResult

facilitator = (
    x402Facilitator()
    .on_before_verify(lambda ctx: print(f"Verifying: {ctx.payment_payload}"))
    .on_after_verify(lambda ctx: print(f"Verified: {ctx.result}"))
    .on_verify_failure(lambda ctx: print(f"Verify failed: {ctx.error}"))
    .on_before_settle(lambda ctx: (
        # Return AbortResult to cancel settlement
        AbortResult(reason="Custom rejection") if should_reject(ctx) else None
    ))
    .on_after_settle(lambda ctx: print(f"Settled: {ctx.result}"))
    .on_settle_failure(lambda ctx: print(f"Settle failed: {ctx.error}"))
)
```

### カスタム EVM 署名者

別のプロバイダー向けにカスタム署名者を作成できます：

```python
from x402.mechanisms.evm.signer import FacilitatorEvmSigner
from x402.mechanisms.evm.types import TransactionReceipt

class MyCustomSigner:
    """Implement FacilitatorEvmSigner protocol."""

    def get_addresses(self) -> list[str]:
        return ["0x..."]

    def read_contract(self, address, abi, function_name, *args):
        # Your implementation
        pass

    def verify_typed_data(self, address, domain, types, primary_type, message, signature):
        # Your implementation
        pass

    def write_contract(self, address, abi, function_name, *args):
        # Your implementation
        pass

    def send_transaction(self, to, data):
        # Your implementation
        pass

    def wait_for_transaction_receipt(self, tx_hash) -> TransactionReceipt:
        # Your implementation
        pass

    def get_balance(self, address, token_address) -> int:
        # Your implementation
        pass

    def get_chain_id(self) -> int:
        # Your implementation
        pass

    def get_code(self, address) -> bytes:
        # Your implementation
        pass
```

## ネットワーク識別子

ネットワークには [CAIP-2](https://github.com/ChainAgnostic/CAIPs/blob/main/CAIPs/caip-2.md) 形式を使用します：

- `eip155:84532` — Base Sepolia
- `eip155:8453` — Base Mainnet
- `solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1` — Solana Devnet
- `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` — Solana Mainnet
