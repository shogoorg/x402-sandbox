"""Cloud-ready MCP Server with x402 Paid Tools.

Cloud-agnostic container entrypoint compatible with Google Cloud Run, GKE,
AWS App Runner / ECS / EKS, and Azure Container Apps / AKS.

Tools:
- ``get_weather``: Paid tool ($0.001 USDC on Base Sepolia by default)
- ``ping``: Free health-check tool

Environment variables:
- ``EVM_ADDRESS`` (required): Recipient wallet address (no private key needed)
- ``FACILITATOR_URL`` (optional): Facilitator URL (default: https://facilitator.payai.network)
- ``PORT`` (optional): Listen port (default: 8080)
- ``X402_NETWORK`` (optional): CAIP-2 network ID (default: eip155:84532)
- ``X402_WEATHER_PRICE`` (optional): Price per get_weather call (default: $0.001)
"""

from __future__ import annotations

import json
import os
import random
import sys
from typing import Any

from dotenv import load_dotenv
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult
from x402.http import FacilitatorConfig, HTTPFacilitatorClientSync
from x402.mcp import (
    MCPToolResult,
    SyncPaymentWrapperConfig,
    create_payment_wrapper_sync,
)
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.schemas import ResourceConfig
from x402.server import x402ResourceServerSync

load_dotenv()

DEFAULT_FACILITATOR_URL = "https://facilitator.payai.network"
DEFAULT_NETWORK = "eip155:84532"
DEFAULT_WEATHER_PRICE = "$0.001"
DEFAULT_PORT = 8080


def get_weather_data(city: str) -> dict[str, Any]:
    """Simulate fetching weather data for a city."""
    conditions = ["sunny", "cloudy", "rainy", "snowy", "windy"]
    weather = random.choice(conditions)
    temperature = random.randint(40, 80)
    return {"city": city, "weather": weather, "temperature": temperature}


def call_paid_tool(
    paid_tool: Any,
    tool_name: str,
    arguments: dict[str, Any],
    ctx: Context,
) -> CallToolResult:
    """Invoke a sync x402 payment wrapper from a FastMCP tool handler."""
    request_meta = ctx.request_context.meta
    meta = dict(request_meta.model_extra or {}) if request_meta is not None else {}
    result = paid_tool(arguments, {"_meta": meta, "toolName": tool_name})
    return CallToolResult(
        content=result.content,
        isError=result.is_error,
        structuredContent=result.structured_content,
        _meta=result.meta,
    )


def create_server() -> tuple[FastMCP, int]:
    """Create and configure the x402-enabled FastMCP server."""
    evm_address = os.getenv("EVM_ADDRESS", "").strip()
    if not evm_address:
        print("EVM_ADDRESS environment variable is required", file=sys.stderr)
        sys.exit(1)

    facilitator_url = (
        os.getenv("FACILITATOR_URL", DEFAULT_FACILITATOR_URL).strip()
        or DEFAULT_FACILITATOR_URL
    )
    network = os.getenv("X402_NETWORK", DEFAULT_NETWORK).strip() or DEFAULT_NETWORK
    price = (
        os.getenv("X402_WEATHER_PRICE", DEFAULT_WEATHER_PRICE).strip()
        or DEFAULT_WEATHER_PRICE
    )
    port = int(os.getenv("PORT", str(DEFAULT_PORT)))

    mcp_server = FastMCP(
        "x402-mcp-server",
        host="0.0.0.0",
        port=port,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False,
        ),
    )

    facilitator_client = HTTPFacilitatorClientSync(
        FacilitatorConfig(url=facilitator_url)
    )
    resource_server = x402ResourceServerSync(facilitator_client)
    resource_server.register(network, ExactEvmServerScheme())
    resource_server.initialize()

    accepts = resource_server.build_payment_requirements(
        ResourceConfig(
            scheme="exact",
            network=network,
            pay_to=evm_address,
            price=price,
            extra={"name": "USDC", "version": "2"},
        )
    )

    paid_weather = create_payment_wrapper_sync(
        resource_server,
        SyncPaymentWrapperConfig(accepts=accepts),
    )

    def weather_handler(args: dict[str, Any], _context: Any) -> MCPToolResult:
        """Tool body - executes only after x402 payment verification."""
        return MCPToolResult(
            content=[
                {"type": "text", "text": json.dumps(get_weather_data(args["city"]))}
            ],
        )

    paid_weather_tool = paid_weather(weather_handler)

    @mcp_server.tool()
    def get_weather(city: str, ctx: Context) -> CallToolResult:
        """Get current weather for a city. Requires x402 payment."""
        return call_paid_tool(paid_weather_tool, "get_weather", {"city": city}, ctx)

    @mcp_server.tool()
    def ping() -> str:
        """A free health check tool."""
        return "pong"

    return mcp_server, port


def main() -> None:
    """Start the x402 MCP server over SSE."""
    mcp_server, port = create_server()
    print(f"x402 MCP Server listening on http://0.0.0.0:{port} (SSE: /sse)")
    mcp_server.run(transport="sse")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Fatal error: {exc}", file=sys.stderr)
        sys.exit(1)
