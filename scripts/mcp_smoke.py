"""Talk to a reelspec MCP server as a client would and look at one still.

    uv run python scripts/mcp_smoke.py DIR COMMAND [ARG...]

DIR is the server's working directory as seen here (mount it when the server is a container);
the example board is written there. Exits non-zero if a tool is missing or refuses.
"""

import sys
from pathlib import Path

import anyio
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import ImageContent, TextContent


async def smoke(folder: Path, command: str, args: list[str]) -> None:
    params = StdioServerParameters(command=command, args=args, cwd=folder)
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        print("tools:", ", ".join(t.name for t in (await session.list_tools()).tools))
        example = (await session.call_tool("get_example", {"name": "title"})).content[0]
        assert isinstance(example, TextContent)
        (folder / "board.yaml").write_text(example.text)
        still = await session.call_tool("render_still", {"board": "board.yaml", "t": 0.5})
        assert not still.is_error, still.content[0]
        assert isinstance(still.content[1], ImageContent)
        print("still:", still.content[1].mime_type, len(still.content[1].data), "bytes of base64")


if __name__ == "__main__":
    anyio.run(smoke, Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:])
