# Builder Code 拡張 サーバーサンプル

`declare_builder_code_extension` を使用して有料エンドポイントに ERC-8021 ビルダーコード帰属を設定するサーバーサンプルです。

```python
from x402.extensions.builder_code import BUILDER_CODE, declare_builder_code_extension
from x402.server import x402ResourceServer

server = x402ResourceServer(facilitator)
server.register("eip155:84532", ExactEvmServerScheme())

routes = {
    "GET /weather": RouteConfig(
        accepts=[PaymentOption(scheme="exact", price="$0.001", network="eip155:84532", pay_to=evm_address)],
        description="Weather data",
        mime_type="application/json",
        extensions={
            BUILDER_CODE: declare_builder_code_extension(app_builder_code),
        },
    ),
}
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の Base Sepolia 上の EVM アドレス
- Base Sepolia（`eip155:84532`）対応ファシリテーターの URL（完全な帰属確認には [builder-code ファシリテーター](../../facilitator/builder-code/) を使用）

## セットアップ

1. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

2. `.env-local` を `.env` にコピーし、必要な環境変数を設定します：

```bash
cp .env-local .env
```

- `FACILITATOR_URL` — ファシリテーターのエンドポイント URL（完全な帰属確認には [builder-code ファシリテーター](../../facilitator/builder-code/) を使用）
- `EVM_ADDRESS` — 支払いを受け取る Base Sepolia アドレス
- `APP_BUILDER_CODE` — サービスアプリのビルダーコード（例: `bc_weather_svc`）

3. サーバーを起動します：

```bash
uv run python main.py
```

サーバーは `http://localhost:4021` で待ち受けます。

## サーバーのテスト

サンプルクライアントを使ってサーバーをテストできます：

```bash
cd ../../clients/builder-code
cp .env-local .env
# Fill in EVM_PRIVATE_KEY and CLIENT_BUILDER_CODE
uv sync --reinstall-package x402
uv run python main.py
```

クライアントは以下を実行します：

1. `/weather` へ有料リクエストを送信
2. ファシリテーター経由で支払いを処理
3. 精算トランザクションの calldata に ERC-8021 ビルダーコード帰属が付与されていることを検証

## サンプルエンドポイント

このサーバーには、アクセスに Base Sepolia 上の 0.001 USDC の支払いが必要な `/weather` エンドポイントが 1 つ含まれており、シンプルな天気レポートを返します。

## ネットワーク識別子

ネットワークには [CAIP-2](https://github.com/ChainAgnostic/CAIPs/blob/main/CAIPs/caip-2.md) 形式を使用します：

- `eip155:84532` — Base Sepolia
- `eip155:8453` — Base Mainnet

## 次のステップ

以下の機能については [Advanced サンプル](../advanced/) を参照してください：

- **Bazaar ディスカバリ** — API を自動発見可能にする
- **動的価格設定** — リクエストコンテキストに応じた価格決定
- **動的 payTo** — 異なる受取先への支払いルーティング
- **ライフサイクルフック** — verify / settle 時のカスタム処理
- **カスタムトークン** — カスタムトークンでの支払い受付
