import json
from contextlib import AsyncExitStack
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPManager:
    """Manages the Playwright MCP server connection."""

    def __init__(self, config_path: str = "tools.json"):
        self.config_path = config_path

        self.session: ClientSession | None = None
        self.exit_stack = AsyncExitStack()

        self.tools = []

    async def start(self):
        """Start Playwright MCP and discover its tools."""

        with open(self.config_path, "r", encoding="utf-8") as f:
            config = json.load(f)

        mcp = next(
            mcp for mcp in config["mcps"]
            if mcp["name"] == "playwright"
            and mcp.get("enabled", False)
        )

        server_params = StdioServerParameters(
            command=mcp["command"],
            args=mcp.get("args", []),
        )

        read, write = await self.exit_stack.enter_async_context(
            stdio_client(server_params)
        )

        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read, write)
        )

        await self.session.initialize()

        response = await self.session.list_tools()
        self.tools = response.tools

        print("✓ Connected to Playwright MCP")
        print(f"✓ Available tools: {[tool.name for tool in self.tools]}")

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        """Return Playwright MCP tools in a simple Gemini-friendly structure."""

        return [
            {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": tool.input_schema,
            }
            for tool in self.tools
        ]

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any]
    ):
        """Execute a Playwright MCP tool."""

        if self.session is None:
            raise RuntimeError("MCPManager has not been started.")

        result = await self.session.call_tool(
            tool_name,
            arguments=arguments
        )

        return result

    async def cleanup(self):
        """Close the MCP connection and Playwright MCP process."""

        await self.exit_stack.aclose()
        print("✓ Playwright MCP stopped")