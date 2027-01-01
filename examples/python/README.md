# x402 Python Examples

Examples for the x402 Python SDK.

## Quick Start

```bash
cd clients/httpx
cp .env-local .env
# Edit .env with your EVM_PRIVATE_KEY and/or SVM_PRIVATE_KEY
uv sync --reinstall-package x402
uv run python main.py
```

## V2 SDK (Recommended)

### Clients
- **[clients/httpx/](./clients/httpx/)** - Async HTTP client with httpx
- **[clients/requests/](./clients/requests/)** - Sync HTTP client with requests
- **[clients/custom/](./clients/custom/)** - Manual payment handling
- **[clients/advanced/](./clients/advanced/)** - Hooks, selectors, and builder patterns
- **[clients/mcp-chatbot-adk/](./clients/mcp-chatbot-adk/)** - Google ADK CLI chatbot with MCP tools and x402 payments
- **[clients/mcp-agent-adk/](./clients/mcp-agent-adk/)** - `agents-cli` Google ADK agent (`BaseToolset` / A2A / Cloud Run / BigQuery Analytics)

### Servers
- **[servers/fastapi/](./servers/fastapi/)** - FastAPI server with payment middleware
- **[servers/flask/](./servers/flask/)** - Flask server with payment middleware
- **[servers/upfront/](./servers/upfront/)** - `exact` scheme with `upfront` payment flow (settle before handler)
- **[servers/custom/](./servers/custom/)** - Manual payment handling
- **[servers/advanced/](./servers/advanced/)** - Dynamic pricing, hooks, and more
- **[servers/mcp/](./servers/mcp/)** - MCP server with paid (`get_weather`) and free (`ping`) tools
- **[servers/mcp-cloud/](./servers/mcp-cloud/)** - Cloud-ready container MCP server (Cloud Run / GKE / AWS / Azure)

### Facilitator
- **[facilitator/](./facilitator/)** - Payment facilitator service

## Learn More

- [Python SDK](../../python/x402/)
- [x402 Protocol](https://x402.org)
