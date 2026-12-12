"""Concorrência: job completo longo + edição durante ele + consulta MCP no meio.

Esperado: (a) o job do daemon disparado pela edição espera o lock (um job por vez);
(b) a tool MCP só responde depois que AMBOS terminam; (c) o resultado já reflete a edição.
"""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = "/root/NetGuard/.claude/codegraph"
TARGET = Path("/root/NetGuard/litellm/router_strategy/simple_shuffle.py")
PROBE = "\n\ndef _codegraph_concurrency_probe() -> None:\n    pass\n"


async def main() -> int:
    original = TARGET.read_text()
    full = subprocess.Popen(
        ["systemd-run", "--quiet", "--scope", "-p", "MemoryMax=256M", "-p", "CPUQuota=50%",
         "nice", "-n", "15", f"{ROOT}/.venv/bin/python", "-m", "codegraph", "index", "--full"],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    t_full = time.time()
    await asyncio.sleep(5)
    TARGET.write_text(original + PROBE)        # edição durante o job completo
    await asyncio.sleep(0.5)
    problems = []
    try:
        params = StdioServerParameters(command=f"{ROOT}/.venv/bin/python",
                                       args=["-m", "codegraph", "mcp"], cwd=ROOT)
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                t0 = time.time()
                res = await s.call_tool("search_symbols", {"query": "_codegraph_concurrency_probe"})
                dt = time.time() - t0
                data = json.loads(res.content[0].text)
                full_done_at = None
                if full.poll() is not None:
                    full_done_at = "antes da resposta"
                found = any(x["qn"].endswith("_codegraph_concurrency_probe") for x in data["results"])
                print(f"resposta MCP após {dt:.1f}s; _index={data.get('_index')}; "
                      f"job completo terminou {full_done_at}; probe encontrada={found}")
                if full.poll() is None:
                    problems.append("MCP respondeu com o job completo ainda rodando")
                if not found:
                    problems.append("resposta não reflete a edição feita durante o job")
                st = json.loads((await s.call_tool("index_status", {})).content[0].text)
                jobs = st["recent_jobs"][:3]
                for j in jobs:
                    print(f"  job {j['id']} {j['status']} start={j['started']:.1f} end={j['finished']:.1f}"
                          f" reason={j['reason'][:60]!r}")
                # um job por vez: intervalos [started, finished] não se sobrepõem
                iv = sorted((j["started"], j["finished"]) for j in jobs if j["started"])
                for (a1, b1), (a2, b2) in zip(iv, iv[1:]):
                    if a2 < b1:
                        problems.append(f"jobs sobrepostos: {a1}-{b1} e {a2}-{b2}")
    finally:
        TARGET.write_text(original)
        out = full.communicate()[0]
    print(f"job completo: {time.time() - t_full:.0f}s;", out.strip().splitlines()[-4:])
    print("PROBLEMAS:" if problems else "OK: todos os checks passaram", *problems, sep="\n  ")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
