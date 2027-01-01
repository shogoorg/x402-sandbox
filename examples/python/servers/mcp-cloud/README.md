# x402 MCP Server (Cloud-Ready Container)

Cloud-agnostic container version of `examples/python/servers/mcp` (`simple` mode) for deploying to **Google Cloud Run**, **GKE**, **AWS**, or **Azure**.

- **Paid tool**: `get_weather(city)` — `$0.001` USDC on Base Sepolia (`eip155:84532`)
- **Free tool**: `ping()` — health check
- **Transport**: MCP over SSE (`/sse`)

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `EVM_ADDRESS` | Yes | — | Recipient wallet address (no private key needed) |
| `FACILITATOR_URL` | No | `https://facilitator.payai.network` | x402 facilitator URL |
| `PORT` | No | `8080` (container) / `4022` (`.env.example`) | HTTP listen port |
| `X402_NETWORK` | No | `eip155:84532` | CAIP-2 network identifier |
| `X402_WEATHER_PRICE` | No | `$0.001` | Price per `get_weather` call |

## Local Run

```bash
cp .env.example .env
# Edit .env and set EVM_ADDRESS
uv sync
uv run python main.py
```

## Deploy to Google Cloud Run

> **Note:** MCP over SSE keeps session state in memory between `GET /sse` and `POST /messages/`. Use `--session-affinity` and `--max-instances 1` so both requests hit the same instance.

```bash
gcloud run deploy x402-mcp-server \
  --source . \
  --region us-west1 \
  --project <your-project-id> \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 1 \
  --cpu-throttling \
  --session-affinity \
  --timeout 300 \
  --set-env-vars "EVM_ADDRESS=<your-recipient-address>,FACILITATOR_URL=https://facilitator.payai.network"
```

After deployment, pass the resulting `https://x402-mcp-server-....run.app` URL as `MCP_SERVER_URL` to any x402 MCP client (such as `examples/python/clients/mcp-agent-adk` or `examples/python/clients/mcp-chatbot-adk`).
