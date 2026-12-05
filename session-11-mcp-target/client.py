import asyncio
import json
import os
import pathlib
import sys
import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LLM_URL = os.getenv("LLM_URL", "http://127.0.0.1:8080/v1/chat/completions")
MODEL_NAME = os.getenv("LLM_MODEL", "inkling-2-mini")
SERVER_SCRIPT = str((pathlib.Path(__file__).parent / "server.py").resolve())


def to_openai_tools(mcp_tools) -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description or "",
                "parameters": t.input_schema or {"type": "object", "properties": {}},
            },
        }
        for t in mcp_tools
    ]


def call_llm(messages: list[dict], tools: list[dict]) -> dict:
    payload = {
        "model": MODEL_NAME,
        "temperature": 0.1,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",
    }
    resp = requests.post(LLM_URL, json=payload, timeout=180)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]


async def run_agent(prompt: str) -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[SERVER_SCRIPT],
    )

    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_resp = await session.list_tools()
            openai_tools = to_openai_tools(tools_resp.tools)
            print(f"[+] Connected to MCP Server via stdio.")
            print(f"[+] Tools Discovered: {[t.name for t in tools_resp.tools]}\n")

            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are an automated operations assistant. Use your tools to inspect "
                        "files and query infrastructure records when requested."
                    ),
                },
                {"role": "user", "content": prompt},
            ]

            for step in range(1, 7):
                msg = call_llm(messages, openai_tools)
                tool_calls = msg.get("tool_calls") or []
                messages.append(msg)

                if not tool_calls:
                    print("=== Final Assistant Response ===")
                    print(msg.get("content") or "")
                    return

                for tc in tool_calls:
                    name = tc["function"]["name"]
                    raw_args = tc["function"].get("arguments") or "{}"
                    args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                    print(f"[*] [Step {step}] Invoking Tool: `{name}` | Arguments: {args}")

                    result = await session.call_tool(name, arguments=args)
                    out = "\n".join(getattr(b, "text", str(b)) for b in result.content)
                    print(f"[+] [Tool Output]:\n{out}\n")

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": out,
                    })

            print("[!] Maximum autonomous tool steps reached.")


if __name__ == "__main__":
    user_prompt = " ".join(sys.argv[1:]).strip() or (
        "Find database servers and read sandbox/project_notes.txt."
    )
    asyncio.run(run_agent(user_prompt))
