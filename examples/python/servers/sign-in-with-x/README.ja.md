# Sign-In-With-X (SIWX) サーバーサンプル

x402 がサポートする両方の SIWX パターンを示す FastAPI サーバーサンプルです：
- 支払いは不要だがウォレット署名を要求する認証専用（Auth-only）ルート
- ウォレットで 1 回支払った後、以降は SIWX 認証でアクセスできる有料ルート

```python
from fastapi import FastAPI

from x402.extensions.sign_in_with_x import (
    CreateSIWxHookOptions,
    InMemorySIWxStorage,
    create_siwx_resource_server_extension,
    declare_siwx_extension,
)
from x402.http import FacilitatorConfig, HTTPFacilitatorClient
from x402.http.middleware.fastapi import PaymentMiddlewareASGI
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.server import x402ResourceServer

storage = InMemorySIWxStorage()

facilitator = HTTPFacilitatorClient(FacilitatorConfig(url=facilitator_url))
server = x402ResourceServer(facilitator)
server.register("eip155:84532", ExactEvmServerScheme())
server.register_extension(
    create_siwx_resource_server_extension(
        CreateSIWxHookOptions(storage=storage, origin="https://api.example.com", on_event=on_event)
    )
)

app = FastAPI()
app.add_middleware(PaymentMiddlewareASGI, routes=routes, server=server)
```

## 動作の仕組み

1. **認証専用ルート** — サーバーは SIWX チャレンジを返し、有効な署名のみでアクセスを許可
2. **有料ルート** — 初回リクエストで支払いを要求
3. **サーバーが記録** — ストレージにウォレットアドレスと紐づけて支払いを記録
4. **以降の有料ルートリクエスト** — 署名がウォレット所有を証明し、再課金なしでアクセスを許可

## 前提条件

- Python 3.10+
- [uv](https://docs.astral.sh/uv/) パッケージマネージャ
- 支払い受取用アドレス（EVM、SVM、または両方）
- ファシリテーター URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

必要な環境変数を設定します：

- `FACILITATOR_URL` — ファシリテーターのエンドポイント URL
- `EVM_ADDRESS` — （任意）支払いを受け取る Ethereum アドレス
- `SVM_ADDRESS` — （任意）SVM 決済用の Solana アドレス

`EVM_ADDRESS` または `SVM_ADDRESS` の少なくとも一方が必須です。

2. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

3. サーバーを起動します：

```bash
uv run python main.py
```

サーバーはポート **4021** で待ち受けます。

## サーバーのテスト

SIWX クライアントを起動してテストします：

```bash
cd ../../clients/sign-in-with-x
# Ensure .env is setup with EVM_PRIVATE_KEY or SVM_PRIVATE_KEY
uv sync --reinstall-package x402
uv run python main.py
```

クライアントは以下を実行します：
1. 支払いなしで SIWX により `/profile` へアクセス
2. `/weather` へ初回リクエストして支払い
3. `/weather` へ 2 回目のリクエストを支払いではなく SIWX で実行
4. `/joke` へ初回リクエストして支払い
5. `/joke` へ 2 回目のリクエストを支払いではなく SIWX で実行

## サンプルエンドポイント

- `GET /profile` — 認証専用・ウォレット制限付きプロフィールデータ（支払い不要）
- `GET /weather` — 天気データ（$0.001 USDC）
- `GET /joke` — ジョークコンテンツ（$0.001 USDC）

`/profile` は有効な SIWX 署名のみを要求します。`/weather` と `/joke` はウォレットアドレスごとに初回のみ支払いを要求し、以降のリクエストは SIWX を受け付けます。

## SIWX 拡張の設定

サーバーは 2 つの主要コンポーネントを使用します：

### 1. 拡張の宣言（Extension Declaration）

```python
routes = {
    "GET /weather": RouteConfig(
        accepts=[PaymentOption(scheme="exact", price="$0.001", network="eip155:84532", pay_to=evm_address)],
        description="Protected resource: /weather",
        mime_type="application/json",
        extensions=declare_siwx_extension(),  # Announces SIWX support
    ),
    "GET /profile": RouteConfig(
        accepts=[],
        description="Auth-only: wallet signature required",
        extensions=declare_siwx_extension(
            DeclareSIWxOptions(
                network=["eip155:84532", "solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1"],
                statement="Sign in to view your profile",
                expiration_seconds=300,
            )
        ),
    ),
}
```

認証専用ルートにはネットワークを推測できる支払いオプションが無いため、`network` を明示的に宣言する必要があります。有料ルートでは `accepts` オプションからネットワークが自動的に導出されます。

### 2. サーバー拡張（Server Extension）

```python
server = x402ResourceServer(facilitator)
if EVM_ADDRESS:
    server.register("eip155:84532", ExactEvmServerScheme())
if SVM_ADDRESS:
    server.register("solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", ExactSvmServerScheme())

server.register_extension(
    create_siwx_resource_server_extension(
        CreateSIWxHookOptions(storage=storage, origin="https://api.example.com", on_event=on_event)
    )
)
```

この拡張機能は `sign-in-with-x` を宣言したルートに対して、SIWX チャレンジの更新、支払い成功の記録、および SIWX 証明の検証を行います。`accepts: []` で宣言されたルートでは有効な SIWX のみでアクセスを許可し、有料ルートではそのウォレットが既に支払い済みかどうかも確認します。

`/profile` ハンドラはリクエストヘッダーから検証済みアドレスを読み取ります：

```python
@app.get("/profile")
async def profile(request: Request) -> JSONResponse:
    header = request.headers.get("sign-in-with-x") or request.headers.get("SIGN-IN-WITH-X")
    payload = parse_siwx_header(header or "")
    return JSONResponse({"address": payload.address, "data": "Your profile data"})
```

## ストレージバックエンド

このサンプルではインメモリストレージ（`InMemorySIWxStorage`）を使用しています。本番環境では永続ストレージを実装してください：

```python
from x402.extensions.sign_in_with_x import SIWxStorage

class RedisSIWxStorage:
    def has_paid(self, resource: str, address: str) -> bool:
        # Check Redis/database
        ...

    def record_payment(self, resource: str, address: str) -> None:
        # Store in Redis/database
        ...

storage = RedisSIWxStorage()
```

## オプションの SVM サポート

Solana（SVM）決済を有効にするには、`.env` に `SVM_ADDRESS` を指定します。両方のアドレスが設定されている場合、サーバーは両方のスキームを登録します：

```python
if EVM_ADDRESS:
    server.register("eip155:84532", ExactEvmServerScheme())
if SVM_ADDRESS:
    server.register("solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1", ExactSvmServerScheme())
```

各有料ルートには、設定されたすべてのネットワークに対応する `PaymentOption` が含まれます。

## イベントログ

`on_event` コールバックで SIWX イベントを監視できます：

```python
def on_event(event: dict) -> None:
    print(f"[SIWX] {event['type']}", event)

create_siwx_resource_server_extension(
    CreateSIWxHookOptions(storage=storage, origin="https://api.example.com", on_event=on_event)
)
```

イベント種別：
- `payment_recorded` — ウォレットがリソースに対して支払いを完了
- `access_granted` — SIWX 署名が検証されアクセスを許可
- `validation_failed` — ヘッダー解析、メッセージ検証、または署名検証に失敗
- `nonce_reused` — 既に使用された SIWX ノンスがリプレイされた

## 環境変数

| 変数 | 説明 |
|------|------|
| `FACILITATOR_URL` | ファシリテーターのエンドポイント URL（必須） |
| `EVM_ADDRESS` | EVM 決済を受け取る Ethereum アドレス |
| `SVM_ADDRESS` | SVM 決済を受け取る Solana アドレス |

**注意:** `EVM_ADDRESS` または `SVM_ADDRESS` の少なくとも一方を指定する必要があります。

## 詳細情報

- [x402 Python SDK](../../../../python/x402/)
- [SIWX 拡張](../../../../python/x402/extensions/sign_in_with_x/)
- [TypeScript サーバーサンプル](../../../typescript/servers/sign-in-with-x/)
