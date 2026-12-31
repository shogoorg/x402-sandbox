# Bazaar ディスカバリ サンプルサーバー（Python）

動的ルートパラメータと Bazaar 拡張を使用して、有料 API を**自動発見可能（discoverable）**にする FastAPI サーバーのサンプルです。

基本的な x402 サーバーとの主な違いは `declare_discovery_extension` の追加です。これによりエンドポイントの入力・出力・パスパラメータを記述でき、ファシリテーター（および AI エージェント）が API を自動でカタログ登録・呼び出しできるようになります。

## このサンプルで示す内容

**動的ルートパラメータ** — ルート `GET /weather/:city` は `:city` スラッグを使用します。x402 ミドルウェアは以下を自動で処理します：

1. `/weather/san-francisco` や `/weather/tokyo` などをルートパターンと照合
2. ディスカバリ拡張の `pathParams` として `{ city: "san-francisco" }` を抽出
3. すべての具体的な URL を **1 つ**のカタログエントリに集約できるよう `routeTemplate: "/weather/:city"` を生成

```python
from x402.extensions.bazaar import declare_discovery_extension, OutputConfig

routes = {
    "GET /weather/:city": RouteConfig(
        accepts=[
            PaymentOption(scheme="exact", price="$0.01", network=EVM_NETWORK, pay_to=EVM_ADDRESS),
        ],
        description="Weather data for a city",
        extensions=declare_discovery_extension(
            path_params_schema={
                "properties": {"city": {"type": "string", "description": "City name slug"}},
                "required": ["city"],
            },
            output=OutputConfig(
                example={"city": "san-francisco", "weather": "foggy", "temperature": 60}
            ),
        ),
    ),
}

@app.get("/weather/{city}")
async def get_weather(city: str) -> dict:
    ...
```

x402 のルートキーでは `:city`（Express 規約）を使い、FastAPI ハンドラでは `{city}`（FastAPI 規約）を使う点に注意してください。`:city` の照合は x402 ミドルウェアが処理し、ハンドラへの `{city}` 抽出は FastAPI が処理します。

**サービスメタデータ** — `RouteConfig` は `service_name`、`tags`、`icon_url` も受け付けます。これらは 402 レスポンスのトップレベル `resource` ブロックに出力され、カタログ側で単なるドメイン一覧ではなくサービス名・タグ付きのページとして表示するために使用されます。メタデータはルート間で同一に保ち（カタログはサービス名でルートを 1 つのサービスにグループ化します）、インデクサーの上限（`service_name` は印字可能 ASCII 32 文字以下、`tags` は各 32 文字以下で最大 5 個、`icon_url` は絶対 http(s) URL）に注意してください。上限を超えたフィールドはサイレントに除外されます。

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の有効な EVM アドレス（Base Sepolia）
- 支払い受取用の有効な SVM アドレス（Solana Devnet）
- 利用したい決済ネットワークに対応するファシリテーターの URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

2. 必要な環境変数を設定します：

- `EVM_ADDRESS` - 支払いを受け取る Ethereum アドレス（Base Sepolia）
- `SVM_ADDRESS` - 支払いを受け取る Solana アドレス（Solana Devnet）
- `FACILITATOR_URL` - ファシリテーターのエンドポイント URL（任意、デフォルトは本番用）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

4. サーバーを起動します：

```bash
uv run python main.py
```

サーバーは http://localhost:4021 で起動します。

## ディスカバリの仕組み

クライアントが未払いで `GET /weather/san-francisco` にアクセスすると、402 レスポンスに拡張された bazaar 情報が含まれます：

```json
{
  "x402Version": 2,
  "error": "Payment required",
  "resource": { "url": "http://localhost:4021/weather/san-francisco" },
  "extensions": {
    "bazaar": {
      "routeTemplate": "/weather/:city",
      "info": {
        "input": {
          "type": "http",
          "method": "GET",
          "pathParams": { "city": "san-francisco" }
        },
        "output": {
          "type": "json",
          "example": { "city": "san-francisco", "weather": "foggy", "temperature": 60 }
        }
      }
    }
  },
  "accepts": [{ "..." : "..." }]
}
```

ファシリテーターは `routeTemplate` を正規のカタログキーとして使うため、`/weather/san-francisco`、`/weather/tokyo`、`/weather/new-york` へのリクエストはすべて単一の発見可能エンドポイント `/weather/:city` に集約されます。

## サンプルエンドポイント

| エンドポイント | 課金 | 価格 |
|----------------|------|------|
| `GET /health` | 不要 | - |
| `GET /weather/:city` | 必要 | $0.01 USDC |
| `GET /weather/:country/:city` | 必要 | $0.01 USDC |

## 複数のパスパラメータ

ルートには複数の `:param` セグメントを含められます。パラメータ名は `path_params_schema` の記述順ではなく **URL 内の位置**で照合されます：

```
GET /weather/:country/:city
                 ^         ^
                 |         └── second URL segment -> "city"
                 └──────────── first URL segment  -> "country"
```

`/weather/us/san-francisco` へのリクエストでは `pathParams: { country: "us", city: "san-francisco" }` が生成されます。`path_params_schema` 内のプロパティ順序は照合に影響せず、URL 内のセグメント位置のみが参照されます。

## `declare_discovery_extension` API

| パラメータ | 目的 |
|------------|------|
| `input` | クエリパラメータの例（GET/HEAD/DELETE 用） |
| `input_schema` | クエリパラメータの JSON Schema |
| `path_params_schema` | URL パスパラメータ（`:param` セグメント）の JSON Schema |
| `output` | `OutputConfig(example=...)` — レスポンスボディの例 |
| `body_type` | POST/PUT/PATCH 用: `"json"`、`"form-data"`、または `"text"` |

