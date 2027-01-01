# mcp-agent-adk

Google ADK agent with MCP tools and automatic x402 payments (`agents-cli` v1.19.0).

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

## Quick Start

```bash
agents-cli install
agents-cli playground
```

## Commands

| Command | Description |
|---------|-------------|
| `agents-cli install` | Install dependencies using `uv` |
| `agents-cli run "..."` | Send a single prompt to the agent |
| `agents-cli playground` | Launch local web UI |
| `agents-cli lint` | Run code quality checks |
| `agents-cli eval run` | Run agent evaluation |
| `uv run pytest tests/unit tests/integration` | Run unit and integration tests |
| `agents-cli deploy` | Deploy agent to Cloud Run |

## Deployment & Observability

```bash
agents-cli infra single-project --apply --project <your-project-id>
agents-cli infra show
agents-cli deploy --project <your-project-id> --service-account <app-sa-email>
agents-cli deploy --status --project <your-project-id>
```

Built-in telemetry exports to **Cloud Trace**, **Cloud Logging**, and **BigQuery Agent Analytics**.

## A2A Inspector

This agent supports the [A2A Protocol](https://a2a-protocol.org/). Test interoperability with [A2A Inspector](https://github.com/a2aproject/a2a-inspector).


---

## x402 + MCP Integration

This agent extends the `agents-cli` ADK template with a custom ADK `BaseToolset` (`app/tools/x402_mcp_toolset.py`) that discovers MCP tools lazily and automatically settles x402 payments for paid tools.

### Architecture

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
5. **Tool result is returned to the ADK agent**, which formulates the final response (with Cloud Trace and BigQuery Agent Analytics telemetry)

### Supported Models

| Model | Role | `ADK_SERVICE_TIER` | ADK Class |
|---|---|---|---|
| `gemini-4-hydrogen` | Default | Empty (`standard`, default) or `flex` | `google.adk.models.Gemini` |
| `gemma-4-31b-it` | Optional (Google AI Studio) | Empty (`standard`) | `google.adk.models.Gemini` |

> **Note:** For Vertex AI, configure `GOOGLE_GENAI_USE_ENTERPRISE=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION=global` in `.env`. For Google AI Studio (including `gemma-4-31b-it`), comment out those three lines and set `GEMINI_API_KEY`.

### x402 + MCP Setup

1. Copy `.env.example` to `.env` and configure the x402 / MCP variables:

   - `ADK_MODEL`: Model name (default: `gemini-4-hydrogen`; optional: `gemma-4-31b-it`)
   - `ADK_SERVICE_TIER`: Optional service tier for Gemini Developer API (empty for `standard`; set `flex` for Flex tier)
   - `EVM_PRIVATE_KEY`: Your EVM wallet private key (must have Base Sepolia testnet USDC; use Secret Manager on Cloud Run)
   - `MCP_SERVER_URL`: MCP server URL (default: `http://localhost:4022`)
   - `X402_MAX_PAYMENT`: Maximum USD amount per payment (default: `0.10`)

2. Install dependencies:

```bash
agents-cli install
```

### Running with an x402 MCP Server

First, start an x402 MCP server in another terminal (Python, TypeScript, or Go):

```bash
# Python server
cd ../../servers/mcp
uv run python main.py simple

# Or TypeScript server
cd ../../../../typescript/examples/servers/mcp
pnpm dev

# Or Go server
cd ../../../../go/examples/servers/mcp
go run . simple
```

Then run the agent locally:

```bash
# Free tool (no payment)
agents-cli run "Can you ping the server?"

# Paid tool ($0.001 USDC on Base Sepolia)
agents-cli run "What's the weather in Tokyo?"

# Interactive web UI
agents-cli playground
```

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

- **Python server**: `examples/python/servers/mcp/`
- **TypeScript server**: `examples/typescript/servers/mcp/`
- **Go server**: `examples/go/servers/mcp/`


### Cloud Run E2E Deployment (with `mcp-cloud`)

To run full cloud-to-cloud x402 payments on Google Cloud Run:

1. **Deploy the x402 MCP server** (`examples/python/servers/mcp-cloud/`) to Cloud Run and note its Service URL (`<mcp-server-url>`).

2. **Store `EVM_PRIVATE_KEY` in Secret Manager** and grant access only to the agent's service account (`<app-sa-email>` from `agents-cli infra show`):

```bash
gcloud services enable secretmanager.googleapis.com --project=<your-project-id>

grep '^EVM_PRIVATE_KEY=' .env | cut -d= -f2- | tr -d '\r\n' | \
  gcloud secrets create X402_EVM_PRIVATE_KEY --project=<your-project-id> --data-file=-

gcloud secrets add-iam-policy-binding X402_EVM_PRIVATE_KEY \
  --project=<your-project-id> \
  --member="serviceAccount:<app-sa-email>" \
  --role="roles/secretmanager.secretAccessor"
```

3. **Deploy `mcp-agent-adk` with Secret Manager and remote `MCP_SERVER_URL`**:
   - Comment out `EVM_PRIVATE_KEY` in `.env` before deploying so it is injected only via Secret Manager (not as a plain env var).
   - After deploying, uncomment `EVM_PRIVATE_KEY` in `.env` whenever you run locally with `agents-cli run` / `agents-cli playground` (and comment it out again before future `agents-cli deploy --secrets` runs).

```bash
agents-cli deploy \
  --project <your-project-id> \
  --service-account <app-sa-email> \
  --env-vars "MCP_SERVER_URL=<mcp-server-url>" \
  --secrets "EVM_PRIVATE_KEY=X402_EVM_PRIVATE_KEY"

# Optional: switch to request-based billing with scale-to-zero for lower dev cost
gcloud run services update mcp-agent-adk \
  --min-instances=0 \
  --cpu-throttling \
  --region=us-west1 \
  --project=<your-project-id>
```

4. **Test remote A2A + x402 settlement**:

```bash
agents-cli run \
  --url <agent-cloud-run-url> \
  --mode a2a \
  -H "Authorization: Bearer $(gcloud auth print-identity-token)" \
  "What's the weather in Tokyo?"
```
