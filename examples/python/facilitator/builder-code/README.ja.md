# Builder Code ファシリテーターサンプル

支払いの検証および精算を行い、`BuilderCodeFacilitatorExtension` を通じて精算時に ERC-8021 ウォレット帰属（`w`）を付与する FastAPI ベースのファシリテーターです。

## 前提条件

- Python 3.10+（[pyenv](https://github.com/pyenv/pyenv) または [uv](https://docs.astral.sh/uv/) でインストール）
- uv パッケージマネージャ（[uv インストール手順](https://docs.astral.sh/uv/getting-started/installation/) を参照）
- トランザクション手数料用の Base Sepolia ETH を保有する専用の EVM ファシリテーター秘密鍵

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

必要な環境変数を設定します：

- `EVM_PRIVATE_KEY` — Base Sepolia ファシリテーター秘密鍵
- `FACILITATOR_BUILDER_CODE` — ファシリテーターのウォレットビルダーコード（例: `bc_example_facilitator`）
- `PORT` — サーバーポート（任意、デフォルト: 4022）
- `EVM_RPC_URL` — カスタム EVM RPC URL（任意、デフォルト: Base Sepolia）

**セキュリティ上の注意:** ファシリテーター鍵はオンチェーン決済に署名する鍵です。売り手の `payTo` ウォレットや買い手テストウォレットとは分離し、ファシリテーターのガス代／手数料分のみを入金してください。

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
    }
  ],
  "extensions": [],
  "signers": {
    "eip155": ["0x..."]
  }
}
```

### POST /verify

精算前に、支払いペイロードが要件を満たしているか検証します。

リクエスト：

```json
{
  "paymentPayload": { "...": "..." },
  "paymentRequirements": { "...": "..." }
}
```

レスポンス（成功時）：

```json
{
  "isValid": true,
  "payer": "0x..."
}
```

### POST /settle

検証済みの支払いをオンチェーンにブロードキャストして精算します。設定されている場合、ファシリテーターは ERC-8021 Schema 2 によりウォレットビルダーコード（`w`）を精算トランザクションの calldata に付与します。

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

## サンプルの拡張

### ネットワークの追加

他ネットワーク向けにスキームを追加登録します：

```python
from x402.mechanisms.evm.exact import register_exact_evm_facilitator

register_exact_evm_facilitator(
    facilitator,
    evm_signer,
    networks="eip155:84532",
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
        AbortResult(reason="Custom rejection") if should_reject(ctx) else None
    ))
    .on_after_settle(lambda ctx: print(f"Settled: {ctx.result}"))
    .on_settle_failure(lambda ctx: print(f"Settle failed: {ctx.error}"))
    .register_extension(
        BuilderCodeFacilitatorExtension(builder_code="bc_my_facilitator")
    )
)
```

## ネットワーク識別子

ネットワークには [CAIP-2](https://github.com/ChainAgnostic/CAIPs/blob/main/CAIPs/caip-2.md) 形式を使用します：

- `eip155:84532` — Base Sepolia
- `eip155:8453` — Base Mainnet

## サーバーおよびクライアントでのテスト

このファシリテーターは [builder-code サーバー](../../servers/builder-code/) および [builder-code クライアント](../../clients/builder-code/) サンプルと組み合わせて使用します。精算時にウォレット帰属が含まれるよう、サーバー側の `.env` に `FACILITATOR_URL=http://localhost:4022` を設定してください。
