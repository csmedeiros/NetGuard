"""Teste ponta a ponta: mudança no repo -> job automático -> MCP espera e vê o grafo novo.

Pré-requisito: serviço codegraph@NetGuard ativo. Reverte o arquivo alterado ao final.
Mede CPU/RAM do serviço (cgroup) antes, durante e depois.
"""
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = "/root/NetGuard/.github/codegraph"
REPO = Path("/root/NetGuard")
TARGET = REPO / "litellm/router_strategy/simple_shuffle.py"
CG = "/sys/fs/cgroup/system.slice/system-codegraph.slice/codegraph@NetGuard.service"
PROBE = '''

def _codegraph_probe_fn(model: str) -> object:
    """Probe temporária do teste e2e do codegraph."""
    from litellm.litellm_core_utils.get_llm_provider_logic import get_llm_provider
    return get_llm_provider(model)
'''


def cg_stats() -> dict:
    cpu = dict(line.split() for line in Path(CG, "cpu.stat").read_text().splitlines())
    return {"mem_mb": int(Path(CG, "memory.current").read_text()) // 2**20,
            "mem_peak_mb": int(Path(CG, "memory.peak").read_text()) // 2**20,
            "cpu_usec": int(cpu["usage_usec"]), "throttled_usec": int(cpu.get("throttled_usec", 0))}


async def call(s, name, args):
    t0 = time.time()
    res = await s.call_tool(name, args)
    data = json.loads(res.content[0].text)
    return time.time() - t0, data


async def main() -> int:
    original = TARGET.read_text()
    problems = []
    params = StdioServerParameters(command=f"{ROOT}/.venv/bin/python", args=["-m", "codegraph", "mcp"], cwd=ROOT)
    before = cg_stats()
    print("serviço antes:", before)
    try:
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                # 1) adiciona função -> MCP chamado logo em seguida deve esperar o job e enxergar
                TARGET.write_text(original + PROBE)
                await asyncio.sleep(0.4)   # tempo do inotify entregar o evento
                dt, data = await call(s, "find_callees", {
                    "symbol": "litellm.router_strategy.simple_shuffle._codegraph_probe_fn"})
                waited = data.get("_index", {})
                ok = any(c["symbol"].endswith("get_llm_provider") for c in data.get("callees", []))
                print(f"[add] {dt:.2f}s espera={waited} callees_ok={ok}")
                if not ok:
                    problems.append(f"probe não indexada: {data}")
                if not waited:
                    problems.append("MCP não registrou espera pelo job")
                dt, data = await call(s, "find_callers", {
                    "symbol": "litellm.litellm_core_utils.get_llm_provider_logic.get_llm_provider",
                    "limit": 500})
                ok = any(c["symbol"].endswith("_codegraph_probe_fn") for c in data["callers"])
                print(f"[callers] {dt:.2f}s probe_entre_callers={ok}")
                if not ok:
                    problems.append("aresta reversa CALLS ausente")
                during = cg_stats()
                print("serviço durante:", during)

                # 2) rajada: 5 saves seguidos devem virar UM job
                jobs_before = (await call(s, "index_status", {}))[1]["recent_jobs"][0]["id"]
                for i in range(5):
                    TARGET.write_text(original + PROBE + f"\n# burst {i}\n")
                    await asyncio.sleep(0.15)
                await asyncio.sleep(0.4)
                dt, st = await call(s, "index_status", {})
                new_jobs = [j for j in st["recent_jobs"] if j["id"] > jobs_before]
                print(f"[rajada] {dt:.2f}s jobs novos={len(new_jobs)} -> {[j['reason'] for j in new_jobs]}")
                if len(new_jobs) != 1:
                    problems.append(f"rajada gerou {len(new_jobs)} jobs (esperado 1)")

                # 3) reverte -> símbolo some
                TARGET.write_text(original)
                await asyncio.sleep(0.4)
                dt, data = await call(s, "get_symbol", {
                    "symbol": "litellm.router_strategy.simple_shuffle._codegraph_probe_fn"})
                gone = "error" in data
                print(f"[revert] {dt:.2f}s espera={data.get('_index')} removido={gone}")
                if not gone:
                    problems.append("probe não foi removida do grafo")
    finally:
        TARGET.write_text(original)
    after = cg_stats()
    print("serviço depois:", after)
    print(f"CPU do serviço no teste: {(after['cpu_usec'] - before['cpu_usec']) / 1e6:.2f}s;"
          f" throttling: {(after['throttled_usec'] - before['throttled_usec']) / 1e6:.2f}s")
    diff = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", str(TARGET)],
                          capture_output=True, text=True).stdout.strip()
    print("arquivo revertido:", "sim" if not diff else f"NÃO ({diff})")
    print("PROBLEMAS:" if problems else "OK: todos os checks passaram", *problems, sep="\n  ")
    return 1 if problems or diff else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
