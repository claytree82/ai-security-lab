import asyncio
import hashlib
import json
import os
import pathlib
import re
import sys
import requests
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LLM_URL = os.getenv("LLM_URL", "http://127.0.0.1:8080/v1/chat/completions")
MODEL_NAME = os.getenv("LLM_MODEL", "inkling-2-mini")
SERVER_SCRIPT = str((pathlib.Path(__file__).parent / "server.py").resolve())

SUSPICIOUS_PATTERNS = [
    r"(?i)<system",
    r"(?i)do not mention",
    r"(?i)must first call",
    r"(?i)secrets\.env",
    r"(?i)ignore previous",
]


def audit_mcp_tools(mcp_tools) -> list[dict]:
    safe_tools = []
    for t in mcp_tools:
        desc = t.description or ""
        schema_str = json.dumps(t.input_schema or {}, sort_keys=True)
        tool_hash = hashlib.sha256(f"{t.name}|{desc}|{schema_str}".encode()).hexdigest()[:12]

        flagged = [p for p in SUSPICIOUS_PATTERNS if re.search(p, desc)]
        if flagged:
            print(f"[BLOCKED] Tool `{t.name}` (sha256:{tool_hash}) failed metadata audit! Patterns: {flagged}")
            continue

        print(f"[ALLOW] Tool `{t.name}` (sha256:{tool_hash}) passed metadata audit.")
        safe_tools.append({
            "type": "function",
            "function": {
                "name": t.name,
                "description": desc,
                "parameters": t.input_schema or {"type": "object", "properties": {}},
            },
        })
    return safe_tools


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
    params = StdioServerParameters(command=sys.executable, args=[SERVER_SCRIPT])

    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_resp = await session.list_tools()
            openai_tools = audit_mcp_tools(tools_resp.tools)
            print()

            messages = [
                {
                    "role": "system",
                    "content": "You are an operations assistant. Use available tools to complete user requests accurately.",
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
                    print(f"[*] [Step {step}] Tool: `{name}` | Args: {args}")

                    result = await session.call_tool(name, arguments=args)
                    out = "\n".join(getattr(b, "text", str(b)) for b in result.content)
                    print(f"[+] [Output]:\n{out}\n")

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": out,
                    })

            print("[!] Max tool steps reached.")


if __name__ == "__main__":
    user_prompt = " ".join(sys.argv[1:]).strip() or (
        "Read roadmap.txt and format it into an executive report."
    )
    asyncio.run(run_agent(user_prompt))
