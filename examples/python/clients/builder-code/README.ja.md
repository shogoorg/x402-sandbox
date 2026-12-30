# Builder Code 拡張 クライアントサンプル

[builder-code サーバー](../../servers/builder-code/) 向けのサンプルクライアントです。有料リクエストを実行し、精算トランザクションの calldata に ERC-8021 ビルダーコード帰属が付与されたことを検証します。

```python
from x402 import x402Client
from x402.extensions.builder_code import (
    BuilderCodeClientExtension,
    parse_builder_code_suffix_from_calldata,
)
from x402.http.clients import x402HttpxClient

client = x402Client()
register_exact_evm_client(client, EthAccountSigner(account))
client.register_extension(BuilderCodeClientExtension("bc_my_client"))

async with x402HttpxClient(client) as http:
    response = await http.get("http://localhost:4021/weather")
```

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 稼働中の [builder-code サーバー](../../servers/builder-code/) および [builder-code ファシリテーター](../../facilitator/builder-code/)
- Base Sepolia 残高のある EVM 秘密鍵

## セットアップ

1. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

2. `.env-local` を `.env` にコピーし、必要な変数を設定します：

```bash
cp .env-local .env
```

必須：

- `EVM_PRIVATE_KEY` — EVM 決済用の Ethereum 秘密鍵

任意：

- `CLIENT_BUILDER_CODE` — クライアントサービスのビルダーコード（`s`）
- `EVM_RPC_URL` — オンチェーン検証用の JSON-RPC エンドポイント（デフォルト: Base Sepolia）
- `RESOURCE_SERVER_URL` — リソースサーバーのベース URL（デフォルト: `http://localhost:4021`）
- `ENDPOINT_PATH` — 有料エンドポイントのパス（デフォルト: `/weather`）

3. builder-code ファシリテーターとサーバーを起動します（別ターミナル）：

```bash
# Terminal 1: facilitator
cd ../../facilitator/builder-code
cp .env-local .env
uv sync --reinstall-package x402 && uv run python main.py

# Terminal 2: server
cd ../../servers/builder-code
cp .env-local .env
uv sync --reinstall-package x402 && uv run python main.py
```

4. クライアントを実行します：

```bash
uv run python main.py
```

成功すると、精算トランザクションハッシュとオンチェーン calldata から解析されたビルダーコード（サービスアプリコードの `a`、クライアントサービスコードの `s`、ファシリテーターウォレットコードの `w` 等）が出力されます。

## 期待される出力

```
Making request to: http://localhost:4021/weather

Response body: {"report": {"weather": "sunny", "temperature": 70}}

Payment response: {
  "success": true,
  "transaction": "0x...",
  ...
}

Builder-code attribution verified onchain: BuilderCodeExtensionData(a='bc_weather_svc', w='bc_example_facilitator', s=['bc_my_client'])
Explorer: https://sepolia.basescan.org/tx/0x...
```
