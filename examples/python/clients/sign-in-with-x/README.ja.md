# Sign-In-With-X (SIWX) クライアントサンプル

x402 がサポートする両方の SIWX フローを示す `httpx` クライアントサンプルです：
- 支払いは不要だがウォレット署名を要求するルートへの認証専用（Auth-only）アクセス
- SIWX によってウォレットが既に支払い済みであることを証明する初回課金型（Paid-once）アクセス

```python
from eth_account import Account

from x402 import x402Client
from x402.extensions.sign_in_with_x import (
    CreateSIWxClientExtensionOptions,
    create_siwx_client_extension,
)
from x402.http import x402HTTPClient
from x402.http.clients import x402HttpxClient
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client
from x402.mechanisms.svm.signers import KeypairSigner

client = x402Client()
account = Account.from_key(evm_private_key)
register_exact_evm_client(client, EthAccountSigner(account))

# SIWX works with both EVM (eip191) and Solana (ed25519) signers
client.register_extension(
    create_siwx_client_extension(CreateSIWxClientExtensionOptions(signers=[account]))
)

http_client = x402HTTPClient(client)

async with x402HttpxClient(client) as http:
    # Auth-only route: 402 challenge -> sign -> retry, no payment
    profile = await http.get("http://localhost:4021/profile")

    # Paid route: first request pays for access
    weather1 = await http.get("http://localhost:4021/weather")

    # Paid route: second request uses SIWX to prove prior payment
    weather2 = await http.get("http://localhost:4021/weather")
```

## 動作の仕組み

1. **認証専用ルート** — クライアントが SIWX チャレンジを受信し、署名して支払いなしでリトライ
2. **有料ルート（初回リクエスト）** — クライアントがリソースアクセスに対して支払い
3. **サーバーが記憶** — 支払いがウォレットアドレスに紐づけて記録される
4. **有料ルート（2回目以降のリクエスト）** — クライアントは再度支払う代わりに、ウォレット所有を証明する SIWX メッセージに署名

`x402HttpxClient` が 402 → 署名／支払い → リトライの一連のサイクルを自動処理します。SIWX クライアント拡張は認証専用および再アクセス用チャレンジをインターセプトし、リトライ時に `sign-in-with-x` ヘッダーを付与します。

## 前提条件

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) パッケージマネージャ
- 決済および SIWX 認証用の秘密鍵（EVM または SVM の少なくとも 1 つ）
- 稼働中の SIWX サーバー（[サーバーサンプル](../../servers/sign-in-with-x/) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

少なくとも 1 つの秘密鍵を設定します：

- `EVM_PRIVATE_KEY` — （任意）EVM 決済および SIWX 認証用の Ethereum 秘密鍵
- `SVM_PRIVATE_KEY` — （任意）SVM 決済および SIWX 認証用の Solana 秘密鍵（base58）
- `RESOURCE_SERVER_URL` — （任意）サーバー URL（デフォルト: `http://localhost:4021`）

**注意:** 少なくとも 1 つの秘密鍵（EVM または SVM）が必須です。認証専用の `/profile`、および有料の `/weather`・`/joke` ルートはいずれの署名者タイプでも動作します。

2. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

3. SIWX サーバーを起動します：

```bash
cd ../../servers/sign-in-with-x
uv sync --reinstall-package x402
uv run python main.py
```

4. クライアントを実行します：

```bash
cd ../../clients/sign-in-with-x
uv run python main.py
```

## 期待される出力

```
Client EVM address: 0x...
Client SVM address: ...
Server: http://localhost:4021

--- /profile (auth-only, no payment) ---
   ✓ Authenticated via SIWX (no payment required)
   Response: {'address': '0x...', 'data': 'Your profile data'}

--- /weather ---
1. First request...
   ✓ Paid via payment settlement
   Payment response:
   {
     "success": true,
     "transaction": "0x...",
     "network": "eip155:84532",
     ...
   }
   Response: {'weather': 'sunny', 'temperature': 72}
2. Second request...
   ✓ Authenticated via SIWX (previously paid)
   Response: {'weather': 'sunny', 'temperature': 72}

--- /joke ---
1. First request...
   ✓ Paid via payment settlement
   ...
2. Second request...
   ✓ Authenticated via SIWX (previously paid)
   ...

Done. /profile used auth-only SIWX. /weather and /joke used payment + SIWX.
```

## コード概要

このサンプルでは、決済スキームと SIWX クライアント拡張を登録し、3 つのルートを順に実行します：

```python
signers = []
client = x402Client()

if EVM_PRIVATE_KEY:
    account = Account.from_key(evm_private_key)
    register_exact_evm_client(client, EthAccountSigner(account))
    signers.append(account)

if SVM_PRIVATE_KEY:
    svm_signer = KeypairSigner.from_base58(svm_private_key)
    register_exact_svm_client(client, svm_signer)
    signers.append(svm_signer)

client.register_extension(
    create_siwx_client_extension(CreateSIWxClientExtensionOptions(signers=signers))
)

async with x402HttpxClient(client) as http:
    await demonstrate_auth_only(http)
    await demonstrate_resource(http, http_client, "/weather")
    await demonstrate_resource(http, http_client, "/joke")
```

決済精算の詳細は `x402HTTPClient.get_payment_settle_response()` によりレスポンスヘッダーから抽出されます。有料ルートへの 2 回目のリクエストでは決済ヘッダーは含まれず、代わりに SIWX で認証されます。

## 環境変数

| 変数 | 説明 |
|------|------|
| `EVM_PRIVATE_KEY` | EVM 秘密鍵（`0x` プレフィックス有無どちらでも可） |
| `SVM_PRIVATE_KEY` | Solana 秘密鍵（base58 エンコード） |
| `RESOURCE_SERVER_URL` | SIWX サーバーのベース URL（デフォルト: `http://localhost:4021`） |

**注意:** `EVM_PRIVATE_KEY` または `SVM_PRIVATE_KEY` の少なくとも一方を指定する必要があります。

## 詳細情報

- [x402 Python SDK](../../../../python/x402/)
- [SIWX 拡張](../../../../python/x402/extensions/sign_in_with_x/)
- [TypeScript クライアントサンプル](../../../typescript/clients/sign-in-with-x/)
