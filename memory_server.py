"""An MCP server that shares memory.py's notes with any MCP client (Claude Code, Claude Desktop, ...).

Run it with:  python memory_server.py
It talks over stdin/stdout, so a client starts it; it prints nothing itself.
"""

from mcp.server import MCPServer

import memory

server = MCPServer("memory")


# @server.tool() turns a function into an MCP tool. The docstring becomes the
# tool's description and the type hints become its input schema.
@server.tool()
def recall() -> str:
    """Everything you remember about the user, one note per line with its id. Call this before answering anything about the user."""
    return memory.as_text(memory.load_notes())


@server.tool()
def remember(note: str) -> str:
    """Save one short, lasting fact the user told you about themselves, like 'Vegetarian'. Only what they said. Never passwords or card numbers."""
    return memory.remember(note)


if __name__ == "__main__":
    server.run()
