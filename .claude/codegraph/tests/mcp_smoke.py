"""Smoke test do MCP via cliente stdio real. Uso: python tests/mcp_smoke.py"""
import asyncio
import json
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = "/root/NetGuard/.claude/codegraph"


async def main() -> int:
    params = StdioServerParameters(command=f"{ROOT}/.venv/bin/python", args=["-m", "codegraph", "mcp"],
                                   cwd=ROOT)
    calls = [
        ("index_status", {}),
        ("search_symbols", {"query": "budget limiter", "limit": 5}),
        ("get_symbol", {"symbol": "litellm.router.Router.acompletion", "max_source_lines": 5}),
        ("find_callees", {"symbol": "get_llm_provider", "limit": 8}),
        ("find_callers", {"symbol": "litellm.litellm_core_utils.get_llm_provider_logic.get_llm_provider",
                          "limit": 5}),
        ("class_hierarchy", {"symbol": "litellm.llms.base_llm.chat.transformation.BaseConfig"}),
        ("impact_analysis", {"symbol": "litellm.types.utils.ModelResponse", "depth": 1, "limit": 10}),
        ("trace_path", {"source": "litellm.main.completion",
                        "target": "litellm.litellm_core_utils.get_llm_provider_logic.get_llm_provider"}),
        ("file_outline", {"path": "litellm/router_strategy/simple_shuffle.py"}),
        ("graph_query", {"sql": "SELECT kind, COUNT(*) FROM edges WHERE resolved=1 GROUP BY kind"}),
    ]
    failures = 0
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("tools:", [t.name for t in tools.tools])
            for name, args in calls:
                t0 = time.time()
                res = await s.call_tool(name, args)
                text = res.content[0].text if res.content else ""
                try:
                    ok = not res.is_error and "error" not in json.loads(text)
                except ValueError:
                    ok = False
                failures += 0 if ok else 1
                print(f"\n=== {name} ({time.time() - t0:.2f}s) {'OK' if ok else 'FALHOU'}")
                try:
                    print(json.dumps(json.loads(text), ensure_ascii=False)[:700])
                except Exception:
                    print(text[:700])
    print(f"\nfalhas: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
