# mcp-agent-adk

MCP ツールと x402 自動決済に対応した Google ADK エージェント（`agents-cli` v1.19.0）。
`agents-cli` の ADK テンプレートを拡張し、MCP ツールの遅延検出と有料ツールに対する USDC 自動精算を行うカスタム ADK `BaseToolset`（`app/tools/x402_mcp_toolset.py`）を組み込んでいます。

## アーキテクチャ

```
┌───────────────────────────┐     ┌──────────────┐     ┌────────────────────┐     ┌──────────────┐
│ agents-cli / ADK Web / A2A│────▶│  Google ADK  │────▶│  X402McpToolset    │────▶│  MCP Server  │
│ (run / playground / Cloud)│     │ Gemini/Gemma │     │  (MCP + x402)      │     │  (tools)     │
│                           │◀────│  (response)  │◀────│  (auto payment)    │◀────│  (paid/free) │
└───────────────────────────┘     └──────────────┘     └────────────────────┘     └──────────────┘
```

### 動作の仕組み

1. **ユーザーがプロンプトを送信**（`agents-cli run`、`agents-cli playground`、またはローカル / Cloud Run 上の A2A 経由）
2. **`X402McpToolset.get_tools()` が遅延接続**し、`{MCP_SERVER_URL}/sse` から利用可能な MCP ツールを検出
3. **Google ADK エージェントが判断**し、会話内容に応じて呼び出す MCP ツールを決定
4. **`X402MCPTool` が `x402MCPClient.call_tool()` を実行** — 支払いが必要かつ `X402_MAX_PAYMENT` 以内であれば、自動で USDC 支払いに署名・精算（SSE 切断時は 1 回自動再接続）
5. **ツールの実行結果が ADK エージェントへ返却**され、最終回答を生成（Cloud Trace・Cloud Logging・BigQuery Agent Analytics にテレメトリを記録）

## プロジェクト構成

```
mcp-agent-adk/
├── app/
│   ├── agent.py                 # メインエージェントおよび BigQuery Analytics プラグイン
│   ├── fast_api_app.py          # FastAPI バックエンドサーバー（ADK + A2A）
│   ├── tools/
│   │   └── x402_mcp_toolset.py  # カスタム BaseToolset（MCP + x402）
│   └── app_utils/               # アプリ用ユーティリティ・ヘルパー
├── deployment/                  # Terraform インフラ定義（Cloud Run + BigQuery）
├── tests/                       # 単体テスト・結合テスト・評価テスト
├── GEMINI.md                    # AI 支援開発ガイド
└── pyproject.toml               # プロジェクト依存関係
```

## 必要なもの

- **uv**: [インストール](https://docs.astral.sh/uv/getting-started/installation/)
- **agents-cli**: `uv tool install google-agents-cli`
- **Google Cloud SDK**: [インストール](https://cloud.google.com/sdk/docs/install)

## 対応モデル

| モデル | 位置づけ | `ADK_SERVICE_TIER` | ADK クラス |
|---|---|---|---|
| `gemini-4-hydrogen` | デフォルト | 空欄（`standard`、デフォルト）または `flex` | `google.adk.models.Gemini` |
| `gemma-4-31b-it` | オプション（Google AI Studio） | 空欄（`standard`） | `google.adk.models.Gemini` |

> **注意:** Vertex AI を利用する場合は `.env` に `GOOGLE_GENAI_USE_ENTERPRISE=true`、`GOOGLE_CLOUD_PROJECT`、`GOOGLE_CLOUD_LOCATION=global` を設定してください。Google AI Studio（`gemma-4-31b-it` を含む）を利用する場合は、その 3 行をコメントアウトして `GEMINI_API_KEY` を設定します。

## セットアップとローカル実行

1. `.env.example` を `.env` にコピーし、環境変数を設定します：
   - `ADK_MODEL`: モデル名（デフォルト: `gemini-4-hydrogen`、オプション: `gemma-4-31b-it`）
   - `ADK_SERVICE_TIER`: Gemini Developer API 用のオプションサービスティア（空欄で `standard`、`flex` で Flex ティア）
   - `EVM_PRIVATE_KEY`: EVM ウォレットの秘密鍵（Base Sepolia テストネット USDC が必要。Cloud Run では Secret Manager を使用）
   - `MCP_SERVER_URL`: MCP サーバー URL（デフォルト: `http://localhost:4022`）
   - `X402_MAX_PAYMENT`: 1 回の支払いあたりの USD 上限額（デフォルト: `0.10`）

2. 依存関係をインストールします：

```bash
agents-cli install
```

3. 別ターミナルで x402 MCP サーバーを起動します（Python / TypeScript / Go のいずれでも可）：

```bash
# Python サーバー（ローカル版）
cd ../../servers/mcp
uv run python main.py simple

# またはクラウド対応コンテナ版 Python サーバー
cd ../../servers/mcp-cloud
uv run python main.py

# または TypeScript / Go サーバー
# cd ../../../../typescript/examples/servers/mcp && pnpm dev
# cd ../../../../go/examples/servers/mcp && go run . simple
```

4. ローカルでエージェントを実行します：

```bash
# 無料ツール（支払いなし）
agents-cli run "Can you ping the server?"

# 有料ツール（Base Sepolia で $0.001 USDC 決済）
agents-cli run "What's the weather in Tokyo?"

# 対話型 Web UI
agents-cli playground
```

## コマンド一覧

| コマンド | 説明 |
|----------|------|
| `agents-cli install` | `uv` を使って依存関係をインストール |
| `agents-cli run "..."` | エージェントへ単発のプロンプトを送信 |
| `agents-cli playground` | ローカル Web UI を起動 |
| `agents-cli lint` | コード品質チェックを実行（`ruff`, `ty`, `codespell`） |
| `agents-cli eval run` | エージェント評価を実行 |
| `uv run pytest tests/unit tests/integration` | 単体テストおよび結合テストを実行 |
| `agents-cli deploy` | Cloud Run へエージェントをデプロイ |

## Cloud Run デプロイとオブザーバビリティ

Google Cloud Run 上で完全なクラウド間 x402 決済を動かす手順です：

1. **インフラ作成（Terraform）**と生成されたサービスアカウント（`<app-sa-email>`）の確認：

```bash
agents-cli infra single-project --apply --project <your-project-id>
agents-cli infra show
```

2. **x402 MCP サーバーをデプロイ**（`examples/python/servers/mcp-cloud/`）し、発行された Service URL（`<mcp-server-url>`）を控えます。

3. **`EVM_PRIVATE_KEY` を Secret Manager へ登録**し、`<app-sa-email>` にのみ参照権限を付与します：

```bash
gcloud services enable secretmanager.googleapis.com --project=<your-project-id>

grep '^EVM_PRIVATE_KEY=' .env | cut -d= -f2- | tr -d '\r\n' | \
  gcloud secrets create X402_EVM_PRIVATE_KEY --project=<your-project-id> --data-file=-

gcloud secrets add-iam-policy-binding X402_EVM_PRIVATE_KEY \
  --project=<your-project-id> \
  --member="serviceAccount:<app-sa-email>" \
  --role="roles/secretmanager.secretAccessor"
```

4. **`mcp-agent-adk` を Cloud Run へデプロイ**：
   - デプロイ前に `.env` の `EVM_PRIVATE_KEY` 行をコメントアウトし、平文環境変数ではなく Secret Manager 経由でのみ注入されるようにします。
   - デプロイ後、ローカルで `agents-cli run` / `agents-cli playground` を再実行するときは `.env` の `EVM_PRIVATE_KEY` のコメントを外してください（次回 `agents-cli deploy --secrets` 実行時に再度コメントアウトします）。

```bash
agents-cli deploy \
  --project <your-project-id> \
  --service-account <app-sa-email> \
  --env-vars "MCP_SERVER_URL=<mcp-server-url>" \
  --secrets "EVM_PRIVATE_KEY=X402_EVM_PRIVATE_KEY"

agents-cli deploy --status --project <your-project-id>

# 任意: 検証コスト削減のためリクエストベース課金＋スケールゼロへ切替
gcloud run services update mcp-agent-adk \
  --min-instances=0 \
  --cpu-throttling \
  --region=us-west1 \
  --project=<your-project-id>
```

5. **リモート A2A ＋ x402 精算テスト**：

```bash
agents-cli run \
  --url <agent-cloud-run-url> \
  --mode a2a \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "What's the weather in Tokyo?"
```

6. **オブザーバビリティ確認**：
   - **Cloud Trace**: Trace Explorer（`https://console.cloud.google.com/traces/explorer?project=<your-project-id>`）で `POST /a2a/app` → `generate_content` / ツール実行スパンを確認
   - **Cloud Logging**: Logs Explorer（`https://console.cloud.google.com/logs/query?project=<your-project-id>`）または CLI：
     ```bash
     gcloud logging read \
       'resource.type="cloud_run_revision" AND resource.labels.service_name="mcp-agent-adk" AND textPayload!=""' \
       --project=<your-project-id> --limit=20 --format='value(timestamp,severity,textPayload)'
     ```
   - **BigQuery Agent Analytics**: BigQuery Studio（`https://console.cloud.google.com/bigquery?project=<your-project-id>`）または CLI：
     ```bash
     bq query --use_legacy_sql=false \
       'SELECT timestamp, event_type, agent, status FROM `<your-project-id>.adk_agent_analytics.agent_events` ORDER BY timestamp DESC LIMIT 20'
     ```

## リファレンス

### 使用している MCP クライアントメソッド

`X402McpToolset` は以下の **4 つの MCP クライアントメソッド** を使用します：

| メソッド | 目的 | 呼び出しタイミング |
|----------|------|--------------------|
| `initialize()` | SSE 接続を確立 | 初回の `get_tools()` 時に遅延実行 |
| `list_tools()` | 利用可能なツールを検出 | 接続直後に 1 回 |
| `call_tool()` | ツールを実行（自動決済付き） | ADK エージェントが MCP ツールを呼び出すたびに実行 |
| `close()` | クリーンな終了処理 | ADK がツールセットをクローズするとき |

### クロス言語の相互運用性

本エージェントは **あらゆる** x402 MCP サーバーに接続できます：
- **Python サーバー**: `examples/python/servers/mcp/`, `examples/python/servers/mcp-cloud/`
- **TypeScript サーバー**: `examples/typescript/servers/mcp/`
- **Go サーバー**: `examples/go/servers/mcp/`

### A2A Inspector

本エージェントは [A2A プロトコル](https://a2a-protocol.org/) に対応しています。[A2A Inspector](https://github.com/a2aproject/a2a-inspector) で相互運用性をテストできます。
