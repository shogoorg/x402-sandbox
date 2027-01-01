"""Unit tests for X402McpToolset, X402MCPTool, and MCPClientAdapter."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from x402.schemas import PaymentRequired, PaymentRequirements, ResourceInfo

from app.tools.x402_mcp_toolset import (
    MCPClientAdapter,
    X402MCPTool,
    X402McpToolset,
    is_connection_error,
    normalize_max_payment,
)

# Deterministic dummy private key for offline unit tests only (never holds funds).
TEST_EVM_PRIVATE_KEY = "0x" + "11" * 32


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, "$0.10"),
        ("", "$0.10"),
        ("0.10", "$0.10"),
        ("$0.25", "$0.25"),
        (0.5, "$0.5"),
    ],
)
def test_normalize_max_payment(raw: str | float | None, expected: str) -> None:
    assert normalize_max_payment(raw) == expected


def test_x402_mcp_tool_declaration() -> None:
    mcp_tool = SimpleNamespace(
        name="get_weather",
        description="Get weather for a city ($0.001).",
        inputSchema={
            "type": "object",
            "properties": {"city": {"type": "string"}},
            "required": ["city"],
        },
    )
    tool = X402MCPTool(mcp_tool=mcp_tool, x402_mcp=MagicMock())
    decl = tool._get_declaration()

    assert decl is not None
    assert decl.name == "get_weather"
    assert decl.description == "Get weather for a city ($0.001)."
    assert decl.parameters_json_schema == mcp_tool.inputSchema


@pytest.mark.asyncio
async def test_x402_mcp_tool_run_async_free_tool() -> None:
    mcp_tool = SimpleNamespace(
        name="ping", description="Health check", inputSchema=None
    )
    x402_mcp = MagicMock()
    x402_mcp.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            content=[{"type": "text", "text": "pong"}],
            payment_made=False,
            payment_response=None,
        )
    )
    tool = X402MCPTool(mcp_tool=mcp_tool, x402_mcp=x402_mcp)

    result = await tool.run_async(args={}, tool_context=MagicMock())

    assert result == {"result": "pong"}
    x402_mcp.call_tool.assert_awaited_once_with("ping", {})


@pytest.mark.asyncio
async def test_x402_mcp_tool_run_async_paid_tool() -> None:
    mcp_tool = SimpleNamespace(name="get_weather", description="Paid", inputSchema=None)
    x402_mcp = MagicMock()
    x402_mcp.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            content=[{"type": "text", "text": '{"city": "Tokyo", "weather": "sunny"}'}],
            payment_made=True,
            payment_response=SimpleNamespace(
                transaction="0xabc123",
                network="eip155:84532",
            ),
        )
    )
    tool = X402MCPTool(mcp_tool=mcp_tool, x402_mcp=x402_mcp)

    result = await tool.run_async(args={"city": "Tokyo"}, tool_context=MagicMock())

    assert result == {
        "result": '{"city": "Tokyo", "weather": "sunny"}',
        "payment_made": True,
        "transaction": "0xabc123",
        "network": "eip155:84532",
    }


@pytest.mark.asyncio
async def test_x402_mcp_tool_run_async_returns_error_dict_on_failure() -> None:
    mcp_tool = SimpleNamespace(name="get_weather", description="Paid", inputSchema=None)
    x402_mcp = MagicMock()
    x402_mcp.call_tool = AsyncMock(side_effect=RuntimeError("Spend limit exceeded"))
    tool = X402MCPTool(mcp_tool=mcp_tool, x402_mcp=x402_mcp)

    result = await tool.run_async(args={"city": "Tokyo"}, tool_context=MagicMock())

    assert "error" in result
    assert "Spend limit exceeded" in result["error"]


@pytest.mark.asyncio
async def test_mcp_client_adapter_call_tool() -> None:
    session = MagicMock()
    session.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            content=[SimpleNamespace(text="pong")],
            isError=False,
            meta={"x402/payment-response": {"success": True}},
        )
    )
    adapter = MCPClientAdapter(session)

    res = await adapter.call_tool({"name": "ping", "arguments": {}, "_meta": None})

    assert res.content == [{"type": "text", "text": "pong"}]
    assert res.is_error is False
    assert res.meta == {"x402/payment-response": {"success": True}}


@pytest.mark.asyncio
async def test_toolset_get_tools_returns_empty_when_key_missing() -> None:
    toolset = X402McpToolset(
        mcp_server_url="http://localhost:4022",
        evm_private_key=None,
    )
    tools = await toolset.get_tools()
    assert tools == []


def test_toolset_build_payment_client_with_spend_controls() -> None:
    toolset = X402McpToolset(
        mcp_server_url="http://localhost:4022",
        evm_private_key=TEST_EVM_PRIVATE_KEY,
        max_amount_per_payment="0.05",
    )
    client = toolset._build_payment_client()
    assert client is not None


def _make_base_sepolia_usdc_payment_required(amount_atomic: str) -> PaymentRequired:
    """Build a realistic Base Sepolia USDC PaymentRequired payload."""
    return PaymentRequired(
        x402_version=2,
        resource=ResourceInfo(url="mcp://tool/get_weather"),
        accepts=[
            PaymentRequirements(
                scheme="exact",
                network="eip155:84532",
                amount=amount_atomic,
                asset="0x036CbD53842c5426634e7929541eC2318f3dCF7e",
                pay_to="0x0000000000000000000000000000000000000001",
                max_timeout_seconds=60,
                extra={"name": "USDC", "version": "2"},
            )
        ],
    )


def test_spend_controls_rejects_payment_above_max_limit() -> None:
    # $0.0001 cap vs $0.001 (1000 atomic USDC) requirement -> must reject.
    toolset = X402McpToolset(
        mcp_server_url="http://localhost:4022",
        evm_private_key=TEST_EVM_PRIVATE_KEY,
        max_amount_per_payment="0.0001",
    )
    client = toolset._build_payment_client()
    payment_required = _make_base_sepolia_usdc_payment_required("1000")

    with pytest.raises(
        Exception, match=r"spend_controls\.max_amount_per_payment"
    ) as exc:
        client.create_payment_payload(payment_required)

    # Spend-control rejections must never trigger SSE reconnect retries.
    assert is_connection_error(exc.value) is False


def test_spend_controls_allows_payment_within_max_limit() -> None:
    # $0.01 cap vs $0.001 (1000 atomic USDC) requirement -> must sign cleanly.
    toolset = X402McpToolset(
        mcp_server_url="http://localhost:4022",
        evm_private_key=TEST_EVM_PRIVATE_KEY,
        max_amount_per_payment="0.01",
    )
    client = toolset._build_payment_client()
    payment_required = _make_base_sepolia_usdc_payment_required("1000")

    payload = client.create_payment_payload(payment_required)
    assert payload is not None


def test_is_connection_error_classification() -> None:
    assert is_connection_error(ConnectionResetError("peer reset")) is True
    assert is_connection_error(RuntimeError("404 Session not found")) is True
    assert is_connection_error(RuntimeError("Spend limit exceeded")) is False


@pytest.mark.asyncio
async def test_x402_mcp_tool_reconnects_once_on_connection_error() -> None:
    mcp_tool = SimpleNamespace(
        name="ping", description="Health check", inputSchema=None
    )
    stale_client = MagicMock()
    stale_client.call_tool = AsyncMock(
        side_effect=ConnectionResetError("SSE stream closed")
    )
    fresh_client = MagicMock()
    fresh_client.call_tool = AsyncMock(
        return_value=SimpleNamespace(
            content=[{"type": "text", "text": "pong"}],
            payment_made=False,
            payment_response=None,
        )
    )
    reconnect_fn = AsyncMock(return_value=fresh_client)

    tool = X402MCPTool(
        mcp_tool=mcp_tool,
        x402_mcp=stale_client,
        reconnect_fn=reconnect_fn,
    )
    result = await tool.run_async(args={}, tool_context=MagicMock())

    assert result == {"result": "pong"}
    reconnect_fn.assert_awaited_once()
    fresh_client.call_tool.assert_awaited_once_with("ping", {})


@pytest.mark.asyncio
async def test_x402_mcp_tool_does_not_reconnect_on_payment_error() -> None:
    mcp_tool = SimpleNamespace(name="get_weather", description="Paid", inputSchema=None)
    client = MagicMock()
    client.call_tool = AsyncMock(side_effect=RuntimeError("Spend limit exceeded"))
    reconnect_fn = AsyncMock()

    tool = X402MCPTool(
        mcp_tool=mcp_tool,
        x402_mcp=client,
        reconnect_fn=reconnect_fn,
    )
    result = await tool.run_async(args={"city": "Tokyo"}, tool_context=MagicMock())

    assert "error" in result
    assert "Spend limit exceeded" in result["error"]
    reconnect_fn.assert_not_awaited()


@pytest.mark.asyncio
async def test_x402_mcp_tool_returns_error_when_retry_also_fails() -> None:
    mcp_tool = SimpleNamespace(
        name="ping", description="Health check", inputSchema=None
    )
    stale_client = MagicMock()
    stale_client.call_tool = AsyncMock(side_effect=ConnectionError("disconnected"))
    fresh_client = MagicMock()
    fresh_client.call_tool = AsyncMock(side_effect=ConnectionError("still down"))
    reconnect_fn = AsyncMock(return_value=fresh_client)

    tool = X402MCPTool(
        mcp_tool=mcp_tool,
        x402_mcp=stale_client,
        reconnect_fn=reconnect_fn,
    )
    result = await tool.run_async(args={}, tool_context=MagicMock())

    assert "error" in result
    assert "still down" in result["error"]
    reconnect_fn.assert_awaited_once()
