"""Custom ADK BaseToolset integrating MCP tools with automatic x402 payments.

Bridges `mcp.ClientSession` (over SSE) and `x402.mcp.x402MCPClient` into an
ADK `BaseToolset` so `app/agent.py` can synchronously export `root_agent`
while lazily discovering MCP tools and settling x402 payments at runtime.
"""

from __future__ import annotations

import asyncio
import json
import logging
from contextlib import AsyncExitStack
from typing import Any

from eth_account import Account
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools import BaseTool, ToolContext
from google.adk.tools.base_toolset import BaseToolset, ToolPredicate
from google.genai import types
from mcp import ClientSession
from mcp.client.sse import sse_client
from x402 import SpendControls, x402ClientSync
from x402.mcp import MCPToolCallResult, MCPToolResult, x402MCPClient
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client

logger = logging.getLogger(__name__)

DEFAULT_MCP_SERVER_URL = "http://localhost:4022"
DEFAULT_MAX_PAYMENT = "$0.10"


def normalize_max_payment(value: str | float | int | None) -> str:
    """Normalize a USD spend limit into an x402 Money string (e.g., '$0.10')."""
    if value is None:
        return DEFAULT_MAX_PAYMENT
    raw = str(value).strip()
    if not raw:
        return DEFAULT_MAX_PAYMENT
    if raw.startswith("$"):
        return raw
    return f"${raw}"


class MCPClientAdapter:
    """Adapter wrapping `mcp.ClientSession` for the `x402MCPClient` interface."""

    def __init__(self, session: ClientSession) -> None:
        self._session = session

    async def connect(self, transport: Any) -> None:
        """No-op; the session is managed by `X402McpToolset`."""

    async def close(self) -> None:
        """No-op; closing is managed by `X402McpToolset.close()`."""

    async def call_tool(self, params: dict[str, Any], **kwargs: Any) -> MCPToolResult:
        """Invoke an MCP tool and convert the response to `MCPToolResult`."""
        name = params.get("name", "")
        args = params.get("arguments", {})
        meta = params.get("_meta")

        result = await self._session.call_tool(
            name=name,
            arguments=args or {},
            meta=meta,
        )

        content: list[dict[str, Any]] = []
        for item in result.content:
            if hasattr(item, "text"):
                content.append({"type": "text", "text": item.text})
            else:
                content.append(
                    {"type": getattr(item, "type", "text"), "text": str(item)}
                )

        meta_dict: dict[str, Any] = {}
        meta_raw: Any = getattr(result, "meta", None)
        if meta_raw:
            if hasattr(meta_raw, "model_dump"):
                meta_dict = meta_raw.model_dump()
            elif isinstance(meta_raw, dict):
                meta_dict = dict(meta_raw)

        return MCPToolResult(
            content=content,
            is_error=bool(
                getattr(result, "isError", False) or getattr(result, "is_error", False)
            ),
            meta=meta_dict,
        )

    async def list_tools(self) -> Any:
        """List available tools from the connected MCP server."""
        return await self._session.list_tools()


class X402MCPTool(BaseTool):
    """ADK `BaseTool` executing an MCP tool via `x402MCPClient`."""

    def __init__(self, mcp_tool: Any, x402_mcp: x402MCPClient) -> None:
        super().__init__(
            name=mcp_tool.name,
            description=mcp_tool.description or "",
        )
        self._mcp_tool = mcp_tool
        self._x402_mcp = x402_mcp

    def _get_declaration(self) -> types.FunctionDeclaration | None:
        """Return a Gemini/Gemma FunctionDeclaration from the MCP inputSchema."""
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
        logger.info("Calling MCP tool '%s' with args=%s", self.name, args or {})

        try:
            mcp_result: MCPToolCallResult = await self._x402_mcp.call_tool(
                self.name, args or {}
            )

            result_text = "No content returned"
            if mcp_result.content:
                first = mcp_result.content[0]
                if isinstance(first, dict):
                    result_text = first.get("text", json.dumps(first))
                elif hasattr(first, "text"):
                    result_text = first.text
                else:
                    result_text = str(first)

            response: dict[str, Any] = {"result": result_text}
            if mcp_result.payment_made and mcp_result.payment_response:
                response["payment_made"] = True
                tx = getattr(mcp_result.payment_response, "transaction", None)
                network = getattr(mcp_result.payment_response, "network", None)
                if tx:
                    response["transaction"] = tx
                if network:
                    response["network"] = network
                logger.info(
                    "x402 payment settled for tool '%s' (network=%s, tx=%s)",
                    self.name,
                    network,
                    tx,
                )

            return response

        except Exception as exc:
            logger.warning("Error executing MCP tool '%s': %s", self.name, exc)
            return {"error": f"Error executing tool '{self.name}': {exc}"}


class X402McpToolset(BaseToolset):
    """ADK `BaseToolset` that lazily connects to an x402-enabled MCP server."""

    def __init__(
        self,
        *,
        mcp_server_url: str = DEFAULT_MCP_SERVER_URL,
        evm_private_key: str | None = None,
        max_amount_per_payment: str | float | int | None = DEFAULT_MAX_PAYMENT,
        auto_payment: bool = True,
        tool_filter: ToolPredicate | list[str] | None = None,
        tool_name_prefix: str | None = None,
    ) -> None:
        super().__init__(
            tool_filter=tool_filter,
            tool_name_prefix=tool_name_prefix,
        )
        self._mcp_server_url = (mcp_server_url or DEFAULT_MCP_SERVER_URL).rstrip("/")
        self._evm_private_key = evm_private_key
        self._max_amount_per_payment = normalize_max_payment(max_amount_per_payment)
        self._auto_payment = auto_payment

        self._exit_stack: AsyncExitStack | None = None
        self._x402_mcp: x402MCPClient | None = None
        self._tools: list[X402MCPTool] | None = None
        self._lock: asyncio.Lock | None = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _build_payment_client(self) -> x402ClientSync:
        """Create an `x402ClientSync` configured with EVM signer and spend controls."""
        if not self._evm_private_key:
            raise ValueError("EVM_PRIVATE_KEY is required to initialize x402 payments.")

        account = Account.from_key(self._evm_private_key)
        logger.info("Initialized x402 wallet address: %s", account.address)

        payment_client = x402ClientSync()
        payment_client.set_spend_controls(
            SpendControls(max_amount_per_payment=self._max_amount_per_payment)
        )
        register_exact_evm_client(payment_client, EthAccountSigner(account))
        return payment_client

    def _on_payment_requested(self, context: Any) -> bool:
        """Log payment requests and approve automatic settlement."""
        accepts = getattr(context.payment_required, "accepts", None) or []
        if accepts:
            price = accepts[0]
            logger.info(
                "x402 payment requested for tool '%s': amount=%s asset=%s network=%s",
                context.tool_name,
                getattr(price, "amount", "unknown"),
                getattr(price, "asset", "unknown"),
                getattr(price, "network", "unknown"),
            )
        return self._auto_payment

    async def _ensure_connected(self) -> list[X402MCPTool]:
        """Lazily establish SSE connection, initialize MCP, and wrap tools."""
        if self._tools is not None:
            return self._tools

        async with self._get_lock():
            if self._tools is not None:
                return self._tools

            payment_client = self._build_payment_client()
            sse_url = f"{self._mcp_server_url}/sse"
            logger.info("Connecting to x402 MCP server: %s", sse_url)

            exit_stack = AsyncExitStack()
            try:
                read_stream, write_stream = await exit_stack.enter_async_context(
                    sse_client(sse_url)
                )
                session = await exit_stack.enter_async_context(
                    ClientSession(read_stream, write_stream)
                )
                await session.initialize()

                adapter = MCPClientAdapter(session)
                x402_mcp = x402MCPClient(
                    adapter,
                    payment_client,
                    auto_payment=self._auto_payment,
                    on_payment_requested=self._on_payment_requested,
                )

                tools_result = await adapter.list_tools()
                wrapped_tools = [
                    X402MCPTool(mcp_tool, x402_mcp) for mcp_tool in tools_result.tools
                ]
                logger.info(
                    "Discovered %d MCP tools from %s: %s",
                    len(wrapped_tools),
                    sse_url,
                    [t.name for t in wrapped_tools],
                )

                self._exit_stack = exit_stack
                self._x402_mcp = x402_mcp
                self._tools = wrapped_tools
                return self._tools
            except Exception:
                await exit_stack.aclose()
                raise

    async def get_tools(
        self,
        readonly_context: ReadonlyContext | None = None,
    ) -> list[BaseTool]:
        """Return x402-wrapped MCP tools, lazily connecting on first call."""
        try:
            tools = await self._ensure_connected()
        except Exception as exc:
            logger.warning(
                "Unable to load tools from x402 MCP server (%s): %s",
                self._mcp_server_url,
                exc,
            )
            return []

        return [
            tool for tool in tools if self._is_tool_selected(tool, readonly_context)
        ]

    async def close(self) -> None:
        """Close the MCP session and SSE transport cleanly."""
        if self._exit_stack is not None:
            try:
                await self._exit_stack.aclose()
            except Exception as exc:
                logger.debug("Error while closing X402McpToolset: %s", exc)
            finally:
                self._exit_stack = None
                self._x402_mcp = None
                self._tools = None
