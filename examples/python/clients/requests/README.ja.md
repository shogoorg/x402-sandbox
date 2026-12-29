# x402 requests クライアントサンプル

このサンプルでは、x402 v2 SDK と `requests`（同期）を使用して、EVM（Ethereum）および SVM（Solana）決済に対応した 402 保護エンドポイントへリクエストを送る方法を示します。

## セットアップ

1. `.env-local` を `.env` にコピーし、秘密鍵を設定します：

```bash
cp .env-local .env
```

2. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

## 使い方

サンプルを実行します：

```bash
uv run python main.py
```

## 動作の仕組み

このサンプルでは、x402 の一連の決済フローを示します：

1. **x402 クライアントの作成** - デフォルトの支出制御（認識されたペッグ資産に対して `$1` USD 上限）付きで決済クライアントをセットアップ
2. **決済スキームの登録** - EVM および／または SVM 決済を有効化：
   - Ethereum 系決済には `register_exact_evm_client`
   - Solana 系決済には `register_exact_svm_client`
3. **リクエストの送信** - `x402_requests` セッションが 402 レスポンスを自動処理：
   - `402 Payment Required` レスポンスをインターセプト
   - 支払いペイロードを作成・署名
   - 支払いヘッダーを付けてリクエストを再送
   - 成功レスポンスを返却
4. **決済レスポンスの抽出** - レスポンスヘッダーから精算確認情報をデコード

## コード概要

```python
from x402 import x402ClientSync
from x402.http import x402HTTPClientSync
from x402.http.clients import x402_requests
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client
from x402.mechanisms.svm import KeypairSigner
from x402.mechanisms.svm.exact.register import register_exact_svm_client

# Setup
client = x402ClientSync().set_spend_controls({"max_amount_per_payment": "$1"})

# Register EVM (Ethereum) payments
account = Account.from_key(evm_private_key)
register_exact_evm_client(client, EthAccountSigner(account))

# Register SVM (Solana) payments
svm_signer = KeypairSigner.from_base58(svm_private_key)
register_exact_svm_client(client, svm_signer)

# Make request - payment handling is automatic
with x402_requests(client) as session:
    response = session.get(url)

    # Extract payment settlement info
    http_client = x402HTTPClientSync(client)
    settle_response = http_client.get_payment_settle_response(
        lambda name: response.headers.get(name)
    )
    print(f"Transaction: {settle_response.transaction}")
```

## 環境変数

| 変数 | 説明 |
|------|------|
| `EVM_PRIVATE_KEY` | EVM 秘密鍵（`0x` プレフィックス有無どちらでも可） |
| `SVM_PRIVATE_KEY` | Solana 秘密鍵（base58 エンコード） |
| `RESOURCE_SERVER_URL` | x402 で保護されたサーバーのベース URL |
| `ENDPOINT_PATH` | 保護されたエンドポイントのパス |

**注意:** `EVM_PRIVATE_KEY` または `SVM_PRIVATE_KEY` の少なくとも一方を指定する必要があります。

## 詳細情報

- [x402 Python SDK](../../../../python/x402/)
- ビルダーパターン登録、決済ライフサイクルフック、優先ネットワーク設定、支出制御については [Advanced サンプル](../advanced/) を参照
- [x402 Protocol](https://x402.org)
