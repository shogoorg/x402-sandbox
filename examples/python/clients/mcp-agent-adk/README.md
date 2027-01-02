# mcp-agent-adk

Google ADK agent with MCP tools and automatic x402 payments (`agents-cli` v1.19.0).
Extends the `agents-cli` ADK template with a custom ADK `BaseToolset` (`app/tools/x402_mcp_toolset.py`) that lazily discovers MCP tools and automatically settles USDC payments for paid tools.

## Architecture

```
┌───────────────────────────┐     ┌──────────────┐     ┌────────────────────┐     ┌──────────────┐
│ agents-cli / ADK Web / A2A│────▶│  Google ADK  │────▶│  X402McpToolset    │────▶│  MCP Server  │
│ (run / playground / Cloud)│     │ Gemini/Gemma │     │  (MCP + x402)      │     │  (tools)     │
│                           │◀────│  (response)  │◀────│  (auto payment)    │◀────│  (paid/free) │
└───────────────────────────┘     └──────────────┘     └────────────────────┘     └──────────────┘
```

### How It Works

1. **User sends a prompt** via `agents-cli run`, `agents-cli playground`, or A2A (local or Cloud Run)
2. **`X402McpToolset.get_tools()` lazily connects** to `{MCP_SERVER_URL}/sse` and discovers available MCP tools
3. **Google ADK agent decides** which MCP tool to call based on the conversation
4. **`X402MCPTool` invokes `x402MCPClient.call_tool()`** — if payment is required and within `X402_MAX_PAYMENT`, it automatically signs and settles the USDC payment
5. **Tool result is returned to the ADK agent**, which formulates the final response (with Cloud Trace, Cloud Logging, and BigQuery Agent Analytics telemetry)

## Project Structure

```
mcp-agent-adk/
├── app/
│   ├── agent.py                 # Main agent and BigQuery Analytics plugin
│   ├── fast_api_app.py          # FastAPI backend server (ADK + A2A)
│   ├── tools/
│   │   └── x402_mcp_toolset.py  # Custom BaseToolset (MCP + x402)
│   └── app_utils/               # App utilities and helpers
├── deployment/                  # Terraform infrastructure (Cloud Run + BigQuery)
├── tests/                       # Unit, integration, and eval tests
├── GEMINI.md                    # AI-assisted development guide
└── pyproject.toml               # Project dependencies
```

## Requirements

- **uv**: [Install](https://docs.astral.sh/uv/getting-started/installation/)
- **agents-cli**: `uv tool install google-agents-cli`
- **Google Cloud SDK**: [Install](https://cloud.google.com/sdk/docs/install)

## Supported Models

| Model | Role | `ADK_SERVICE_TIER` | ADK Class |
|---|---|---|---|
| `gemini-4-hydrogen` | Default | Empty (`standard`, default) or `flex` | `google.adk.models.Gemini` |
| `gemma-4-31b-it` | Optional (Google AI Studio) | Empty (`standard`) | `google.adk.models.Gemini` |

> **Note:** For Vertex AI, configure `GOOGLE_GENAI_USE_ENTERPRISE=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION=global` in `.env`. For Google AI Studio (including `gemma-4-31b-it`), comment out those three lines and set `GEMINI_API_KEY`.

## Execution Modes

| Mode | Agent (`mcp-agent-adk`) | MCP Server (`MCP_SERVER_URL`) | Model Backend | Secrets |
|---|---|---|---|---|
| **Local (Vertex AI)** | Local (`agents-cli run` / `playground`) | Local (`http://localhost:4022`) or Cloud Run | Vertex AI (`gemini-4-hydrogen`) | `EVM_PRIVATE_KEY` in `.env` |
| **Local (Google AI Studio)** | Local (`agents-cli run` / `playground`) | Local or Cloud Run | Google AI Studio (`gemini-4-hydrogen` / `gemma-4-31b-it`) | `GEMINI_API_KEY` & `EVM_PRIVATE_KEY` in `.env` |
| **Cloud Run (Vertex AI)** | Cloud Run (`agents-cli deploy`) | Cloud Run (`examples/python/servers/mcp-cloud`) | Vertex AI (`gemini-4-hydrogen`) | `EVM_PRIVATE_KEY` via Secret Manager (`--secrets`) |
| **Cloud Run (Google AI Studio)** | Cloud Run (`agents-cli deploy`) | Cloud Run (`examples/python/servers/mcp-cloud`) | Google AI Studio (`gemini-4-hydrogen` / `gemma-4-31b-it`) | `GEMINI_API_KEY` & `EVM_PRIVATE_KEY` via Secret Manager (`--secrets`) |

## Setup & Local Run

1. Copy `.env.example` to `.env` and configure:
   - `ADK_MODEL`: Model name (default: `gemini-4-hydrogen`; optional: `gemma-4-31b-it`)
   - `ADK_SERVICE_TIER`: Optional service tier for Gemini Developer API (empty for `standard`; set `flex` for Flex tier)
   - `EVM_PRIVATE_KEY`: Your EVM wallet private key (must have Base Sepolia testnet USDC; use Secret Manager on Cloud Run)
   - `MCP_SERVER_URL`: MCP server URL (default: `http://localhost:4022`)
   - `X402_MAX_PAYMENT`: Maximum USD amount per payment (default: `0.10`)

2. Install dependencies:

```bash
agents-cli install
```

3. Start an x402 MCP server in another terminal (Python, TypeScript, or Go):

```bash
# Python server (local)
cd ../../servers/mcp
uv run python main.py simple

# Or cloud-ready Python server
cd ../../servers/mcp-cloud
uv run python main.py

# Or TypeScript / Go server
# cd ../../../../typescript/examples/servers/mcp && pnpm dev
# cd ../../../../go/examples/servers/mcp && go run . simple
```

4. Run the agent locally:

```bash
# Free tool (no payment)
agents-cli run "Can you ping the server?"

# Paid tool ($0.001 USDC on Base Sepolia)
agents-cli run "What's the weather in Tokyo?"

# Interactive web UI
agents-cli playground
```

## Commands

| Command | Description |
|---------|-------------|
| `agents-cli install` | Install dependencies using `uv` |
| `agents-cli run "..."` | Send a single prompt to the agent |
| `agents-cli playground` | Launch local web UI |
| `agents-cli lint` | Run code quality checks (`ruff`, `ty`, `codespell`) |
| `agents-cli eval run` | Run agent evaluation |
| `uv run pytest tests/unit tests/integration` | Run unit and integration tests |
| `agents-cli deploy` | Deploy agent to Cloud Run |

## Cloud Run Deployment & Observability

To run full cloud-to-cloud x402 payments on Google Cloud Run:

1. **Provision infrastructure (Terraform)** and check the generated service account (`<app-sa-email>`):

```bash
agents-cli infra single-project --apply --project <your-project-id>
agents-cli infra show
```

2. **Deploy the x402 MCP server** (`examples/python/servers/mcp-cloud/`) to Cloud Run and note its Service URL (`<mcp-server-url>`).

3. **Store secrets in Secret Manager** and grant access only to `<app-sa-email>`:

```bash
gcloud services enable secretmanager.googleapis.com --project=<your-project-id>

# Required: EVM wallet private key
grep '^EVM_PRIVATE_KEY=' .env | cut -d= -f2- | tr -d '\r\n' | \
  gcloud secrets create X402_EVM_PRIVATE_KEY --project=<your-project-id> --data-file=-

gcloud secrets add-iam-policy-binding X402_EVM_PRIVATE_KEY \
  --project=<your-project-id> \
  --member="serviceAccount:<app-sa-email>" \
  --role="roles/secretmanager.secretAccessor"

# Optional (Google AI Studio mode only: gemini-4-hydrogen / gemma-4-31b-it)
grep '^GEMINI_API_KEY=' .env | cut -d= -f2- | tr -d '\r\n' | \
  gcloud secrets create X402_GEMINI_API_KEY --project=<your-project-id> --data-file=-

gcloud secrets add-iam-policy-binding X402_GEMINI_API_KEY \
  --project=<your-project-id> \
  --member="serviceAccount:<app-sa-email>" \
  --role="roles/secretmanager.secretAccessor"
```

4. **Deploy `mcp-agent-adk` to Cloud Run**:
   - Copy `.env.cloud.vertex.example` (Vertex AI) or `.env.cloud.aistudio.example` (Google AI Studio / Gemma 4) to `.env` so secrets are injected only via Secret Manager and not as plain env vars.
   - After deploying, restore `.env` (uncommenting `EVM_PRIVATE_KEY` / `GEMINI_API_KEY`) whenever you run locally with `agents-cli run` / `agents-cli playground`.

```bash
# Option A: Vertex AI (gemini-4-hydrogen)
agents-cli deploy \
  --project <your-project-id> \
  --service-account <app-sa-email> \
  --env-vars "MCP_SERVER_URL=<mcp-server-url>" \
  --secrets "EVM_PRIVATE_KEY=X402_EVM_PRIVATE_KEY"

# Option B: Google AI Studio (gemini-4-hydrogen or gemma-4-31b-it)
# (Also ensure GOOGLE_GENAI_USE_ENTERPRISE is commented out in .env)
agents-cli deploy \
  --project <your-project-id> \
  --service-account <app-sa-email> \
  --remove-env-vars "GOOGLE_GENAI_USE_ENTERPRISE" \
  --env-vars "ADK_MODEL=gemma-4-31b-it,MCP_SERVER_URL=<mcp-server-url>" \
  --secrets "EVM_PRIVATE_KEY=X402_EVM_PRIVATE_KEY,GEMINI_API_KEY=X402_GEMINI_API_KEY"

agents-cli deploy --status --project <your-project-id>

# Optional: switch to request-based billing with scale-to-zero for lower dev cost
gcloud run services update mcp-agent-adk \
  --min-instances=0 \
  --cpu-throttling \
  --region=us-west1 \
  --project=<your-project-id>
```

5. **Test remote A2A + x402 settlement**:

```bash
agents-cli run \
  --url <agent-cloud-run-url> \
  --mode a2a \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "What's the weather in Tokyo?"
```

6. **Verify Observability**:
   - **Cloud Trace**: Trace Explorer (`https://console.cloud.google.com/traces/explorer?project=<your-project-id>`) — inspect `POST /a2a/app` → `generate_content` / tool spans.
   - **Cloud Logging**: Logs Explorer (`https://console.cloud.google.com/logs/query?project=<your-project-id>`) or CLI:
     ```bash
     gcloud logging read \
       'resource.type="cloud_run_revision" AND resource.labels.service_name="mcp-agent-adk" AND textPayload!=""' \
       --project=<your-project-id> --limit=20 --format='value(timestamp,severity,textPayload)'
     ```
   - **BigQuery Agent Analytics**: BigQuery Studio (`https://console.cloud.google.com/bigquery?project=<your-project-id>`) or CLI:
     ```bash
     # Recent events
     bq query --use_legacy_sql=false \
       'SELECT timestamp, event_type, agent, status FROM `<your-project-id>.adk_agent_analytics.agent_events` ORDER BY timestamp DESC LIMIT 100'

     # Tool calls and x402 payment transactions (auto-created v_tool_completed view)
     bq query --use_legacy_sql=false \
       "SELECT timestamp, tool_name, JSON_VALUE(tool_result, '$.payment_made') AS payment_made, JSON_VALUE(tool_result, '$.network') AS network, JSON_VALUE(tool_result, '$.transaction') AS tx_hash, status FROM \`<your-project-id>.adk_agent_analytics.v_tool_completed\` ORDER BY timestamp DESC LIMIT 100"

     # LLM token usage by agent and model (auto-created v_llm_response view)
     bq query --use_legacy_sql=false \
       'SELECT agent, model_version AS model, SUM(usage_prompt_tokens) AS total_prompt_tokens, SUM(usage_completion_tokens) AS total_completion_tokens FROM `<your-project-id>.adk_agent_analytics.v_llm_response` GROUP BY agent, model'
     ```

## Reference

### MCP Client Methods Used

`X402McpToolset` uses **4 MCP client methods**:

| Method | Purpose | When Called |
|--------|---------|------------|
| `initialize()` | Establish SSE connection | Lazily on first `get_tools()` |
| `list_tools()` | Discover available tools | Once after connection |
| `call_tool()` | Execute a tool (with auto-payment) | Each time the ADK agent invokes an MCP tool |
| `close()` | Clean shutdown | When ADK closes the toolset |

### Cross-Language Interop

This agent can connect to **any** x402 MCP server:
- **Python server**: `examples/python/servers/mcp/`, `examples/python/servers/mcp-cloud/`
- **TypeScript server**: `examples/typescript/servers/mcp/`
- **Go server**: `examples/go/servers/mcp/`

### A2A Inspector

This agent supports the [A2A Protocol](https://a2a-protocol.org/). Test interoperability with [A2A Inspector](https://github.com/a2aproject/a2a-inspector) (pass the full Agent Card URL ending in `/.well-known/agent-card.json`):

```bash
a2a-inspector \
  -a <agent-cloud-run-url>/a2a/app/.well-known/agent-card.json \
  --auth "Bearer $(gcloud auth print-identity-token)"
```
