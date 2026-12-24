"""Ask NotebookLM one question through its MCP server and print the reply as JSON.

This file runs with the Python of the separate NotebookLM environment, which has the
``fastmcp`` package, and not with the project's own Python. ``ask_notebook_mcp`` in
``chat/notebook_answerer.py`` starts it. It reads ``{"notebook", "question"}`` from
standard input.
"""

import asyncio
import json
import os
from pathlib import Path
import sys

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

SERVER = Path(sys.executable).parent / "notebooklm-mcp"
TIMEOUT_SECONDS = 140


async def ask(notebook: str, question: str) -> str:
    """Call the server's ``chat_ask`` tool. Without a conversation id, no earlier chat is sent."""
    transport = StdioTransport(
        command=str(SERVER), args=["--log-level", "ERROR"], env=dict(os.environ)
    )
    async with Client(transport, timeout=TIMEOUT_SECONDS) as client:
        result = await client.call_tool(
            "chat_ask", {"notebook": notebook, "question": question}, raise_on_error=False
        )
    text = result.content[0].text if result.content else json.dumps(result.structured_content)
    if result.is_error:
        code, _, message = text.partition(":")
        return json.dumps({"error": True, "code": code.strip(), "message": message.strip()})
    return text


if __name__ == "__main__":
    request = json.load(sys.stdin)
    print(asyncio.run(ask(request["notebook"], request["question"])))
