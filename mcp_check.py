"""A tiny MCP client that starts memory_server.py, lists its tools and calls recall."""

import asyncio
import pathlib
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Start the server with the same Python that runs this file (the one in .venv).
SERVER = StdioServerParameters(
    command=sys.executable,
    args=[str(pathlib.Path(__file__).parent / "memory_server.py")],
)


async def main():
    # stdio_client starts the server and connects to its stdin and stdout.
    async with stdio_client(SERVER) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # What the server offers: each tool's name and description.
            tools = await session.list_tools()
            for tool in tools.tools:
                print(f"{tool.name}: {tool.description}")

            # Call recall, with no inputs, and print the text it returns.
            result = await session.call_tool("recall", {})
            print()
            print("recall ->")
            print("".join(block.text for block in result.content if block.type == "text"))


if __name__ == "__main__":
    asyncio.run(main())
