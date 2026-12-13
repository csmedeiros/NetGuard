"""E2E do índice TypeScript (separado): arquivo .tsx novo -> job automático -> MCP espera e vê.

Pré-requisito: serviço codegraph-ts@NetGuard ativo. Remove o arquivo criado ao final.
Também confere que o índice Python NÃO reage a mudanças na UI.
"""
import asyncio
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = "/root/NetGuard/.github/codegraph"
UI = Path("/root/NetGuard/litellm/ui/litellm-dashboard")
TARGET = UI / "src/components/CodegraphProbe.tsx"
QN = "src.components.CodegraphProbe.CodegraphProbe"
BUTTON = "src.components.ui.button.Button"
CG = "/sys/fs/cgroup/system.slice/system-codegraph\\x2dts.slice/codegraph-ts@NetGuard.service"
SRC = '''import { Button } from "@/components/ui/button";

/** Probe temporária do teste e2e do codegraph (TS). */
export default function CodegraphProbe({ label }: { label: string }) {
  return <Button>{label}</Button>;
}
'''


def cg_stats() -> dict:
    cpu = dict(line.split() for line in Path(CG, "cpu.stat").read_text().splitlines())
    return {"mem_mb": int(Path(CG, "memory.current").read_text()) // 2**20,
            "mem_peak_mb": int(Path(CG, "memory.peak").read_text()) // 2**20,
            "cpu_usec": int(cpu["usage_usec"])}


def py_jobs() -> int:
    return sqlite3.connect(f"file:{ROOT}/data/NetGuard.db?mode=ro", uri=True).execute(
        "SELECT MAX(id) FROM jobs").fetchone()[0]


async def call(s, name, args):
    t0 = time.time()
    data = json.loads((await s.call_tool(name, args)).content[0].text)
    return time.time() - t0, data


async def main() -> int:
    problems = []
    env = {**os.environ, "CODEGRAPH_LANG": "ts", "CODEGRAPH_NAME": "NetGuard-ui",
           "CODEGRAPH_REPO": str(UI)}
    params = StdioServerParameters(command=f"{ROOT}/bin/codegraph", args=["mcp"], env=env)
    before, py_before = cg_stats(), py_jobs()
    print("serviço TS antes:", before)
    try:
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                TARGET.write_text(SRC)
                await asyncio.sleep(0.4)
                dt, data = await call(s, "find_callees", {"symbol": QN})
                ok = any(c["symbol"] == BUTTON and c["via"] == "RENDERS" for c in data.get("callees", []))
                print(f"[add] {dt:.2f}s espera={data.get('_index')} renders_button={ok}")
                if not ok:
                    problems.append(f"RENDERS ausente: {data}")
                if not data.get("_index"):
                    problems.append("MCP não registrou espera pelo job")
                dt, data = await call(s, "find_callers", {"symbol": BUTTON, "limit": 2000})
                ok = any(c["symbol"] == QN for c in data["callers"])
                print(f"[callers] {dt:.2f}s probe_entre_quem_renderiza_Button={ok}")
                if not ok:
                    problems.append("aresta reversa RENDERS ausente")
                dt, data = await call(s, "get_symbol", {"symbol": QN})
                print(f"[symbol] {dt:.2f}s kind={data['symbol']['kind']} doc={data['symbol']['doc']!r}")
                TARGET.unlink()
                await asyncio.sleep(0.4)
                dt, data = await call(s, "get_symbol", {"symbol": QN})
                print(f"[remove] {dt:.2f}s espera={data.get('_index')} removido={'error' in data}")
                if "error" not in data:
                    problems.append("probe não foi removida do grafo")
    finally:
        TARGET.unlink(missing_ok=True)
    after = cg_stats()
    print("serviço TS depois:", after, f"CPU no teste: {(after['cpu_usec'] - before['cpu_usec']) / 1e6:.2f}s")
    if py_jobs() != py_before:
        problems.append("índice Python disparou job por mudança na UI")
    print(f"índice Python intocado: {py_jobs() == py_before}")
    print("PROBLEMAS:" if problems else "OK: todos os checks passaram", *problems, sep="\n  ")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
