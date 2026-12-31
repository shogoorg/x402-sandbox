# Google ADK Chatbot with MCP Tools + x402 Payments

An interactive chatbot that uses Google ADK (Gemini / Gemma models via the Gemini API) for natural language, MCP for tool discovery/execution, and x402 for automatic payment of paid tools.

## Architecture

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│   User Chat  │────▶│  Google ADK  │────▶│  MCP Client  │────▶│  MCP Server  │
│   (stdin)    │     │ Gemini/Gemma │     │  + x402      │     │  (tools)     │
│              │◀────│  (response)  │◀────│  (payment)   │◀────│  (paid/free) │
└──────────────┘     └──────────────┘     └──────────────┘     └──────────────┘
```

## How It Works

1. **User types a message** (e.g., "What's the weather in Tokyo?")
2. **Google ADK agent decides** which MCP tool to call based on the conversation
3. **x402 MCP client calls the tool** - if payment is required, it automatically creates and submits a payment
4. **Tool result is sent back to the ADK agent** which formulates a natural language response
5. **Response is displayed** to the user

## Supported Models (via Gemini API)

All models below use a single `GOOGLE_API_KEY` (or `GEMINI_API_KEY`) from Google AI Studio:

| Model | Role | `ADK_SERVICE_TIER` | ADK Class |
|---|---|---|---|
| `gemini-4-hydrogen` | Default | Empty (`standard`, default) or `flex` | `google.adk.models.Gemini` |
| `gemma-4-31b-it` | Optional | Empty (`standard`) | `google.adk.models.Gemini` |

> **Note for Gemini Developer API (Google AI Studio):** Leaving `ADK_SERVICE_TIER=` empty uses the `standard` tier (recommended for interactive chat). Setting `ADK_SERVICE_TIER=flex` passes `service_tier="flex"` via `types.GenerateContentConfig` for lower cost with higher latency.

## Setup

1. Copy `.env-local` to `.env` and fill in your values:

```bash
cp .env-local .env
```

2. Configure environment variables:

   - `GOOGLE_API_KEY`: Your Google Gemini API key (used for both Gemini and Gemma models)
   - `ADK_MODEL`: Model name (default: `gemini-4-hydrogen`; optional: `gemma-4-31b-it`)
   - `ADK_SERVICE_TIER`: Optional service tier for Gemini Developer API (empty for `standard` default; set `flex` for Flex tier)
   - `EVM_PRIVATE_KEY`: Your EVM wallet private key (must have testnet USDC)
   - `MCP_SERVER_URL`: MCP server URL (default: http://localhost:4022)

3. Install dependencies:

```bash
uv sync --reinstall-package x402
```

## Running

First, start an MCP server (can be TypeScript, Python, or Go):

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

Then run the chatbot:

```bash
uv run python main.py
```

## Example Conversation

```
Google ADK + MCP Chatbot with x402 Payments
======================================================================
ADK model initialized: gemini-4-hydrogen (Gemini)
Wallet address: 0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb
Connecting to MCP server: http://localhost:4022
Connected to MCP server

Discovering tools from MCP server...
Found 2 tools:
   [paid] get_weather: Get current weather for a city. Requires payment of $0.001.
   [free] ping: A free health check tool
Converted to Google ADK tool format
======================================================================

Chat started! Try asking:
   - 'What's the weather in Tokyo?'
   - 'Can you ping the server?'
   - 'quit' to exit

You: What's the weather in San Francisco?

   Calling: get_weather
   Args: {"city": "San Francisco"}

  Payment requested for tool: get_weather
   Amount: 1000 (0x036CbD53842c5426634e7929541eC2318f3dCF7e)
   Network: eip155:84532
   Approving payment...

   Payment settled!
      Transaction: 0x...
   Result: {"city": "San Francisco", "weather": "sunny", "temperature": 65}

Bot: The weather in San Francisco is sunny with a temperature of 65°F!

You: quit

Closing connections...
Goodbye!
```

## MCP Client Methods Used

This chatbot uses exactly **4 MCP client methods**:

| Method | Purpose | When Called |
|--------|---------|------------|
| `initialize()` | Establish connection | Once at startup |
| `list_tools()` | Discover available tools | Once after connection |
| `call_tool()` | Execute a tool (with auto-payment) | Each time the ADK agent wants to use a tool |
| `close()` | Clean shutdown | On exit (via context manager) |

## Cross-Language Interop

This Python chatbot can connect to **any** x402 MCP server:

- **Python server**: `examples/python/servers/mcp/`
- **TypeScript server**: `examples/typescript/servers/mcp/`
- **Go server**: `examples/go/servers/mcp/`

All servers expose the same tools and x402 payment protocol, enabling full interoperability.

## Key Insights

- **Only 4 MCP methods needed** for a complete chatbot integration
- **Payment is transparent** - the x402 wrapper handles 402 responses automatically
- **Google ADK manages the agent loop** and supports switching between Gemini and Gemma models via `ADK_MODEL`
- **Works with any x402 MCP server** regardless of implementation language
