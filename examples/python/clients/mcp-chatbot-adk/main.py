"""Google ADK Chatbot with MCP Tools + x402 Payments.

A complete chatbot implementation showing how to integrate:
- Google ADK (Gemini / Gemma models via the Gemini API)
- MCP Client (tool discovery and execution)
- x402 Payment Protocol (automatic payment for paid tools)

This demonstrates the ACTUAL MCP client methods used in production chatbots.

Usage:
    uv run python main.py
"""

import asyncio
import json
import os
import sys
from typing import Any

from dotenv import load_dotenv
from eth_account import Account
from google.adk.agents import LlmAgent
from google.adk.models import BaseLlm, Gemini
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import BaseTool, ToolContext
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client

from x402 import x402ClientSync
from x402.mcp import (
    MCPToolCallResult,
    MCPToolResult,
    x402MCPClient,
)
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client

load_dotenv()

APP_NAME = "x402_mcp_chatbot_adk"
USER_ID = "user"
DEFAULT_MODEL = "gemini-helium"


# ============================================================================
# Configuration
# ============================================================================


def load_config() -> tuple[str, str, str | None, str, str]:
    """Validate and load required environment variables."""
    google_api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not google_api_key:
        print("GOOGLE_API_KEY (or GEMINI_API_KEY) environment variable is required")
        print("   Get your API key from: https://aistudio.google.com/apikey")
        sys.exit(1)

    os.environ.setdefault("GOOGLE_API_KEY", google_api_key)

    evm_private_key = os.getenv("EVM_PRIVATE_KEY")
    if not evm_private_key:
        print("EVM_PRIVATE_KEY environment variable is required")
        print("   Generate one with: cast wallet new")
        sys.exit(1)

    adk_model = os.getenv("ADK_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    adk_service_tier = os.getenv("ADK_SERVICE_TIER", "").strip() or None
    mcp_server_url = os.getenv("MCP_SERVER_URL", "http://localhost:4022")

    return google_api_key, adk_model, adk_service_tier, evm_private_key, mcp_server_url


def build_adk_model(model_name: str) -> BaseLlm:
    """Create the ADK model wrapper for Gemini or Gemma via the Gemini API.

    - Default: gemini-helium (Gemini(model=...))
    - Optional: gemma-4-31b-it (Gemini(model=...))
    """
    if model_name.lower().startswith("gemma-3"):
        from google.adk.models import Gemma

        return Gemma(model=model_name)

    return Gemini(model=model_name)


# ============================================================================
# MCP Client Adapter
# ============================================================================


class MCPClientAdapter:
    """Adapter that wraps mcp.ClientSession for the x402 MCP client interface.

    The Python MCP SDK is async-first. This adapter bridges the async
    ClientSession into the interface expected by x402MCPClient.
    """

    def __init__(self, session: ClientSession):
        """Initialize adapter with MCP client session."""
        self._session = session

    async def connect(self, transport: Any) -> None:
        """Connect - already connected via session context manager."""
        pass

    async def close(self) -> None:
        """Close session."""
        pass

    async def call_tool(
        self, params: dict[str, Any], **kwargs: Any
    ) -> MCPToolResult:
        """Call tool via MCP session.

        Handles the bridge between x402MCPClient's call format and the
        MCP SDK's call_tool method.
        """
        name = params.get("name", "")
        args = params.get("arguments", {})
        meta = params.get("_meta")

        # Build keyword arguments for MCP SDK call_tool
        result = await self._session.call_tool(
            name=name,
            arguments=args or {},
            meta=meta,
        )

        # Convert to MCPToolResult format
        content = []
        for item in result.content:
            if hasattr(item, "text"):
                content.append({"type": "text", "text": item.text})
            else:
                content.append({"type": getattr(item, "type", "text"), "text": str(item)})

        meta_dict = {}
        if hasattr(result, "meta") and result.meta:
            meta_dict = dict(result.meta) if result.meta else {}

        return MCPToolResult(
            content=content,
            is_error=getattr(result, "isError", False) or getattr(result, "is_error", False),
            meta=meta_dict,
        )

    async def list_tools(self) -> Any:
        """List available tools from the server."""
        return await self._session.list_tools()


# ============================================================================
# ADK Tool Adapter (bridges MCP tools + x402MCPClient into ADK BaseTool)
# ============================================================================


class X402MCPTool(BaseTool):
    """ADK BaseTool that executes an MCP tool via x402MCPClient."""

    def __init__(self, mcp_tool: Any, x402_mcp: x402MCPClient):
        """Initialize ADK tool from an MCP tool definition."""
        super().__init__(
            name=mcp_tool.name,
            description=mcp_tool.description or "",
        )
        self._mcp_tool = mcp_tool
        self._x402_mcp = x402_mcp

    def _get_declaration(self) -> types.FunctionDeclaration | None:
        """Return Gemini/Gemma FunctionDeclaration from MCP inputSchema."""
        input_schema = getattr(self._mcp_tool, "inputSchema", None) or {
            "type": "object",
            "properties": {},
        }
        return types.FunctionDeclaration(
            name=self.name,
            description=self.description,
            parameters_json_schema=input_schema,
        )

    async def run_async(
        self,
        *,
        args: dict[str, Any],
        tool_context: ToolContext,
    ) -> dict[str, Any]:
        """Execute the MCP tool with automatic x402 payment handling."""
        print(f"\n   Calling: {self.name}")
        print(f"   Args: {json.dumps(args or {})}")

        try:
            # ================================================================
            # MCP TOUCHPOINT #3: callTool()
            # Payment is handled automatically by x402MCPClient
            # ================================================================
            mcp_result: MCPToolCallResult = await self._x402_mcp.call_tool(
                self.name, args or {}
            )

            # Show payment info if payment was made
            if mcp_result.payment_made and mcp_result.payment_response:
                print("   Payment settled!")
                if hasattr(mcp_result.payment_response, "transaction"):
                    print(
                        f"      Transaction: "
                        f"{mcp_result.payment_response.transaction}"
                    )
                if hasattr(mcp_result.payment_response, "network"):
                    print(
                        f"      Network: "
                        f"{mcp_result.payment_response.network}"
                    )

            # Extract text content from MCP result
            result_text = "No content returned"
            if mcp_result.content:
                first = mcp_result.content[0]
                if isinstance(first, dict):
                    result_text = first.get("text", json.dumps(first))
                elif hasattr(first, "text"):
                    result_text = first.text
                else:
                    result_text = str(first)

            truncated = (
                result_text[:200] + "..."
                if len(result_text) > 200
                else result_text
            )
            print(f"   Result: {truncated}")

            return {"result": result_text}

        except Exception as e:
            print(f"   Error: {e}")
            return {"error": f"Error executing tool: {e}"}


# ============================================================================
# Chatbot Implementation
# ============================================================================


async def main() -> None:
    """Main chatbot loop - demonstrates real MCP client usage patterns with Google ADK."""
    _, adk_model_name, adk_service_tier, evm_private_key, mcp_server_url = load_config()

    print("\nGoogle ADK + MCP Chatbot with x402 Payments")
    print("=" * 70)

    # ========================================================================
    # SETUP 1: Initialize Google ADK model (Gemma / Gemini via Gemini API)
    # ========================================================================
    adk_model = build_adk_model(adk_model_name)
    tier_info = f", service_tier={adk_service_tier}" if adk_service_tier else ""
    print(f"ADK model initialized: {adk_model_name} ({type(adk_model).__name__}{tier_info})")

    # ========================================================================
    # SETUP 2: Initialize x402 payment client
    # ========================================================================
    account = Account.from_key(evm_private_key)
    print(f"Wallet address: {account.address}")

    # ========================================================================
    # SETUP 3: Connect to MCP server and wrap with x402
    # ========================================================================
    print(f"Connecting to MCP server: {mcp_server_url}")

    async with sse_client(f"{mcp_server_url}/sse") as (
        read_stream,
        write_stream,
    ):
        async with ClientSession(read_stream, write_stream) as session:
            # ================================================================
            # MCP TOUCHPOINT #1: initialize / connect
            # ================================================================
            await session.initialize()
            print("Connected to MCP server")

            # Create adapter and wrap with x402
            adapter = MCPClientAdapter(session)

            payment_client = x402ClientSync()
            register_exact_evm_client(payment_client, EthAccountSigner(account))

            def on_payment_requested(context: Any) -> bool:
                price = context.payment_required.accepts[0]
                print(f"\n  Payment requested for tool: {context.tool_name}")
                print(f"   Amount: {price.amount} ({price.asset})")
                print(f"   Network: {price.network}")
                print("   Approving payment...\n")
                return True  # Auto-approve

            x402_mcp = x402MCPClient(
                adapter,
                payment_client,
                auto_payment=True,
                on_payment_requested=on_payment_requested,
            )

            # ================================================================
            # MCP TOUCHPOINT #2: listTools()
            # Discover available tools from MCP server
            # ================================================================
            print("\nDiscovering tools from MCP server...")
            tools_result = await adapter.list_tools()
            mcp_tools = tools_result.tools
            print(f"Found {len(mcp_tools)} tools:")
            for tool in mcp_tools:
                is_paid = (
                    tool.description
                    and ("payment" in tool.description.lower() or "$" in tool.description)
                )
                prefix = "[paid]" if is_paid else "[free]"
                print(f"   {prefix} {tool.name}: {tool.description}")

            # ================================================================
            # HOST LOGIC: Convert MCP tools to ADK BaseTool format
            # ================================================================
            adk_tools = [X402MCPTool(tool, x402_mcp) for tool in mcp_tools]

            generate_content_config = (
                types.GenerateContentConfig(service_tier=adk_service_tier)
                if adk_service_tier
                else None
            )

            agent = LlmAgent(
                name="x402_mcp_assistant",
                model=adk_model,
                instruction=(
                    "You are a helpful assistant with access to MCP tools. "
                    "When users ask about weather, use the get_weather tool. "
                    "Be concise and friendly."
                ),
                tools=adk_tools,
                generate_content_config=generate_content_config,
            )

            session_service = InMemorySessionService()
            adk_session = await session_service.create_session(
                app_name=APP_NAME,
                user_id=USER_ID,
            )
            runner = Runner(
                agent=agent,
                app_name=APP_NAME,
                session_service=session_service,
            )

            print("Converted to Google ADK tool format")
            print("=" * 70)

            # ================================================================
            # Interactive Chat Loop
            # ================================================================
            print("\nChat started! Try asking:")
            print("   - 'What's the weather in Tokyo?'")
            print("   - 'Can you ping the server?'")
            print("   - 'quit' to exit\n")

            while True:
                try:
                    user_input = (await asyncio.to_thread(input, "You: ")).strip()
                except (EOFError, KeyboardInterrupt):
                    print("\n\nClosing connections...")
                    break

                if not user_input:
                    continue

                if user_input.lower() in ("quit", "exit"):
                    print("\nClosing connections...")
                    break

                # ==============================================================
                # ADK CALL: Runner handles LLM turns + tool execution loop
                # ==============================================================
                user_message = types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=user_input)],
                )

                response_parts: list[str] = []
                async for event in runner.run_async(
                    user_id=USER_ID,
                    session_id=adk_session.id,
                    new_message=user_message,
                ):
                    if event.is_final_response() and event.content and event.content.parts:
                        for part in event.content.parts:
                            if getattr(part, "text", None):
                                response_parts.append(part.text)

                # ==============================================================
                # Display final assistant response
                # ==============================================================
                if response_parts:
                    print(f"\nBot: {''.join(response_parts)}\n")

    # ========================================================================
    # MCP TOUCHPOINT #4: close()
    # Clean shutdown handled by context managers
    # ========================================================================
    print("Goodbye!\n")


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"\nFatal error: {e}")
        sys.exit(1)
