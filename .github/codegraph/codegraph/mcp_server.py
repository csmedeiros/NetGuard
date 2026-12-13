"""Servidor MCP (stdio) para navegar a codebase pelo grafo de conhecimento.

Toda tool, antes de consultar, espera qualquer job de reindexação terminar (lock do job ou
job 'queued'/'running' na tabela ``jobs``). Assim o Claude nunca lê um grafo pela metade.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import time
from collections import deque
from functools import wraps
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from . import db
from .config import HOME, Config
from .indexer import is_job_running

EDGE_KINDS = ["CONTAINS", "IMPORTS", "DECORATED_BY", "CALLS", "INSTANTIATES", "INHERITS",
              "OVERRIDES", "READS", "WRITES", "USES_TYPE", "RENDERS"]
IMPACT_KINDS = ("CALLS", "INSTANTIATES", "RENDERS", "INHERITS", "OVERRIDES", "READS", "WRITES", "USES_TYPE",
                "DECORATED_BY")
WAIT_TIMEOUT = float(os.environ.get("CODEGRAPH_MCP_WAIT_S", "900"))
STALE_QUEUED_S = 600


def serve(cfg: Config) -> None:
    if cfg.lang == "ts":
        desc = (f"Grafo de conhecimento do código TypeScript/React de {cfg.repo} (índice separado do "
                "Python; nós: module, function (inclui componentes React), class, method, interface, "
                "type, enum, variable, attribute; arestas: CONTAINS, IMPORTS, CALLS, INSTANTIATES, "
                "INHERITS (extends/implements), RENDERS (JSX <Comp/>), USES_TYPE). Identificadores são "
                "qn derivados do caminho, ex.: 'src.components.Teams.Teams' (pasta.arquivo.símbolo; "
                "'.' no nome do arquivo vira '_', index = pasta). find_callers inclui quem renderiza.")
    else:
        desc = (f"Grafo de conhecimento do código Python de {cfg.repo} (nós: module, class, function, "
                "method, variable, attribute; arestas: CONTAINS, IMPORTS, DECORATED_BY, CALLS, "
                "INSTANTIATES, INHERITS, OVERRIDES, READS, WRITES, USES_TYPE). Identificadores são nomes "
                "qualificados (qn) como 'litellm.router.Router'.")
    mcp = MCPServer(
        "codegraph-ui" if cfg.lang == "ts" else "codegraph",
        instructions=desc + (
            " Comece por search_symbols, depois use get_symbol / find_callers / find_callees / "
            "class_hierarchy / impact_analysis. O índice é atualizado automaticamente a cada mudança; "
            "as tools esperam a reindexação em curso terminar antes de responder. Resolução é estática "
            "(sem inferência de tipo de variáveis locais): chamadas como obj.metodo() com obj local "
            "aparecem como 'untyped_candidates'."),
    )

    # ---- infraestrutura ---------------------------------------------------------
    def _pending_job(con: sqlite3.Connection) -> sqlite3.Row | None:
        return con.execute(
            "SELECT id, status, reason, created FROM jobs WHERE status IN ('queued','running')"
            " AND created > ? ORDER BY id LIMIT 1", (time.time() - STALE_QUEUED_S,)).fetchone()

    async def wait_for_index() -> dict:
        """Bloqueia (assíncrono) enquanto houver job de indexação rodando ou enfileirado."""
        t0 = time.time()
        waited_on: list[int] = []
        while True:
            if not cfg.db_path.exists():
                if time.time() - t0 > WAIT_TIMEOUT:
                    raise RuntimeError("índice ainda não existe; rode `python -m codegraph index`")
                await asyncio.sleep(1)
                continue
            # enquanto o lock estiver ocupado, não abre o banco: leitores abertos impedem o
            # checkpoint do WAL e deixam o job mais lento
            if is_job_running(cfg):
                pass
            else:
                con = db.connect(cfg.db_path, readonly=True)
                try:
                    job = _pending_job(con)
                finally:
                    con.close()
                if job is None and not is_job_running(cfg):
                    return {"waited_s": round(time.time() - t0, 2), "waited_jobs": waited_on}
                if job is not None and job["id"] not in waited_on:
                    waited_on.append(job["id"])
            if time.time() - t0 > WAIT_TIMEOUT:
                raise RuntimeError(
                    f"reindexação ainda em andamento após {WAIT_TIMEOUT:.0f}s (job {waited_on}); tente de novo")
            await asyncio.sleep(1.0 if is_job_running(cfg) else 0.25)

    def tool(fn):
        """Registra a tool; espera o índice ficar ocioso e abre conexão read-only nova (snapshot WAL)."""
        @wraps(fn)
        async def wrapper(*args, **kwargs):
            meta = await wait_for_index()
            con = db.connect(cfg.db_path, readonly=True)
            try:
                result = fn(con, *args, **kwargs)
            finally:
                con.close()
            if meta["waited_s"] >= 0.5:
                result = {"_index": {"waited_for_reindex_s": meta["waited_s"],
                                     "jobs": meta["waited_jobs"]}, **result}
            return json.dumps(result, ensure_ascii=False, default=str)
        # o MCPServer lê a assinatura; remove o parâmetro 'con' da assinatura exposta
        import inspect
        sig = inspect.signature(fn)
        params = list(sig.parameters.values())[1:]
        wrapper.__signature__ = sig.replace(parameters=params, return_annotation=str)
        wrapper.__annotations__ = {k: v for k, v in fn.__annotations__.items()
                                   if k not in ("con", "return")} | {"return": str}
        return mcp.tool()(wrapper)

    def _resolve(con: sqlite3.Connection, ident: str) -> tuple[str | None, list[dict]]:
        """Aceita qn exato, sufixo (Router.completion) ou nome simples. Retorna (qn, candidatos)."""
        ident = ident.strip()
        r = con.execute("SELECT qn FROM nodes WHERE qn=?", (ident,)).fetchone()
        if r:
            return r[0], []
        name = ident.rsplit(".", 1)[-1]
        rows = con.execute(
            "SELECT qn, kind, file, line FROM nodes WHERE name=? AND (qn=? OR qn LIKE ?) LIMIT 20",
            (name, ident, f"%.{ident}")).fetchall()
        if len(rows) == 1:
            return rows[0]["qn"], []
        return None, [dict(x) for x in rows]

    def _not_found(ident: str, cands: list[dict]) -> dict:
        if cands:
            return {"error": f"'{ident}' é ambíguo; use um qn", "candidates": cands}
        return {"error": f"símbolo '{ident}' não encontrado; use search_symbols"}

    def _node(con: sqlite3.Connection, qn: str) -> dict | None:
        r = con.execute("SELECT qn, kind, name, file, line, end_line, parent, signature, doc"
                        " FROM nodes WHERE qn=?", (qn,)).fetchone()
        return dict(r) if r else None

    def _kinds(kinds: list[str] | None, default) -> tuple[str, ...]:
        if not kinds:
            return tuple(default)
        bad = [k for k in kinds if k.upper() not in EDGE_KINDS]
        if bad:
            raise ValueError(f"tipos de aresta inválidos: {bad}; válidos: {EDGE_KINDS}")
        return tuple(k.upper() for k in kinds)

    def _in(kinds: tuple[str, ...]) -> str:
        return ",".join("?" * len(kinds))

    # ---- tools --------------------------------------------------------------------
    @tool
    def index_status(con) -> dict:
        """Estado do índice: contagens por tipo de nó/aresta e últimos jobs de reindexação."""
        jobs = []
        for r in con.execute("SELECT id, status, reason, created, started, finished, stats, error"
                             " FROM jobs ORDER BY id DESC LIMIT 5"):
            j = dict(r)
            j["stats"] = json.loads(j["stats"]) if j["stats"] else None
            jobs.append(j)
        return {
            "repo": str(cfg.repo),
            "files": con.execute("SELECT COUNT(*) FROM files").fetchone()[0],
            "files_with_parse_errors": con.execute(
                "SELECT COUNT(*) FROM files WHERE error IS NOT NULL").fetchone()[0],
            "nodes_by_kind": dict(con.execute("SELECT kind, COUNT(*) FROM nodes GROUP BY kind").fetchall()),
            "edges_by_kind": dict(con.execute("SELECT kind, COUNT(*) FROM edges GROUP BY kind").fetchall()),
            "recent_jobs": jobs,
        }

    @tool
    def search_symbols(con, query: str, kind: str | None = None, limit: int = 20) -> dict:
        """Busca símbolos por nome, nome qualificado ou docstring (full-text).

        query: palavras ou trecho de nome (ex.: 'budget limiter', 'Router.completion', 'get_llm_provider').
        kind: filtra por module|class|function|method|variable|attribute.
        """
        limit = max(1, min(limit, 100))
        terms = [t for t in re.split(r"[^\w]+", query) if t]
        rows: list[sqlite3.Row] = []
        if terms:
            fts = " ".join(f'"{t}"*' for t in terms)
            sql = ("SELECT n.qn, n.kind, n.file, n.line, n.signature, n.doc FROM nodes_fts f"
                   " JOIN nodes n ON n.rowid=f.rowid WHERE nodes_fts MATCH ?")
            args: list[Any] = [fts]
            if kind:
                sql += " AND n.kind=?"
                args.append(kind)
            # prioriza nome exato, depois bm25
            sql += " ORDER BY (n.name=?) DESC, bm25(nodes_fts, 2.0, 5.0, 1.0) LIMIT ?"
            args += [terms[-1], limit]
            rows = con.execute(sql, args).fetchall()
        return {"query": query, "results": [dict(r) for r in rows]}

    @tool
    def get_symbol(con, symbol: str, include_source: bool = True, max_source_lines: int = 120) -> dict:
        """Detalhes de um símbolo: tipo, arquivo/linhas, assinatura, docstring, membros, bases,
        contagem de relações e (opcional) o código-fonte atual do arquivo."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        node = _node(con, qn)
        out: dict[str, Any] = {"symbol": node}
        out["members"] = [dict(r) for r in con.execute(
            "SELECT qn, kind, line, signature FROM nodes WHERE parent=? ORDER BY line LIMIT 200", (qn,))]
        out["relations_out"] = dict(con.execute(
            "SELECT kind, COUNT(*) FROM edges WHERE src=? GROUP BY kind", (qn,)).fetchall())
        out["relations_in"] = dict(con.execute(
            "SELECT kind, COUNT(*) FROM edges WHERE dst=? GROUP BY kind", (qn,)).fetchall())
        if include_source and node and node["kind"] != "module":
            try:
                lines = (cfg.repo / node["file"]).read_text(errors="replace").splitlines()
                a, b = node["line"] - 1, min(node["end_line"], node["line"] - 1 + max_source_lines)
                out["source"] = "\n".join(f"{i + 1:5d}  {lines[i]}" for i in range(a, min(b, len(lines))))
                if node["end_line"] > b:
                    out["source_truncated_at_line"] = b
            except OSError as e:
                out["source_error"] = str(e)
        return out

    @tool
    def get_relations(con, symbol: str, direction: str = "both",
                      edge_kinds: list[str] | None = None, limit: int = 100) -> dict:
        """Arestas de um símbolo no grafo. direction: out (o que ele usa), in (quem o usa) ou both.
        edge_kinds: subconjunto de CONTAINS, IMPORTS, DECORATED_BY, CALLS, INSTANTIATES, INHERITS, RENDERS,
        OVERRIDES, READS, WRITES, USES_TYPE."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        kinds = _kinds(edge_kinds, EDGE_KINDS)
        limit = max(1, min(limit, 500))
        out: dict[str, Any] = {"symbol": qn}
        if direction in ("out", "both"):
            out["outgoing"] = [dict(r) for r in con.execute(
                f"SELECT kind, dst AS target, resolved AS in_repo, file, line FROM edges"
                f" WHERE src=? AND kind IN ({_in(kinds)}) ORDER BY kind, line LIMIT ?",
                (qn, *kinds, limit))]
        if direction in ("in", "both"):
            out["incoming"] = [dict(r) for r in con.execute(
                f"SELECT kind, src AS source, file, line FROM edges"
                f" WHERE dst=? AND kind IN ({_in(kinds)}) ORDER BY kind, file, line LIMIT ?",
                (qn, *kinds, limit))]
        return out

    def _traverse(con, start: str, kinds: tuple[str, ...], reverse: bool, depth: int, limit: int):
        col_from, col_to = ("dst", "src") if reverse else ("src", "dst")
        seen = {start: 0}
        layers: list[dict] = []
        q = deque([start])
        while q and len(layers) < limit:
            cur = q.popleft()
            d = seen[cur]
            if d >= depth:
                continue
            for r in con.execute(
                    f"SELECT {col_to} AS n, kind, file, line, resolved FROM edges"
                    f" WHERE {col_from}=? AND kind IN ({_in(kinds)}) ORDER BY resolved DESC, file, line"
                    f" LIMIT ?", (cur, *kinds, limit - len(layers) + len(seen))):
                n = r["n"]
                if n in seen:
                    continue
                seen[n] = d + 1
                layers.append({"depth": d + 1, "symbol": n, "via": r["kind"], "from": cur,
                               "at": f"{r['file']}:{r['line']}", "in_repo": bool(r["resolved"])})
                if r["resolved"]:
                    q.append(n)
                if len(layers) >= limit:
                    break
        return layers

    @tool
    def find_callers(con, symbol: str, depth: int = 1, limit: int = 100) -> dict:
        """Quem chama/instancia o símbolo (transitivo até 'depth'). Inclui também
        'untyped_candidates': chamadas obj.nome() onde o tipo de obj não é estático."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        depth = max(1, min(depth, 6))
        callers = _traverse(con, qn, ("CALLS", "INSTANTIATES", "RENDERS", "OVERRIDES"), True, depth, limit)
        name = qn.rsplit(".", 1)[-1]
        untyped = [dict(r) for r in con.execute(
            "SELECT src AS caller, target AS expression, file, line FROM refs"
            " WHERE kind='CALLS' AND target LIKE ? AND target NOT LIKE 'self.%'"
            " AND target NOT LIKE 'cls.%' LIMIT 50", (f"%.{name}",))
            if not any(c["symbol"] == r["caller"] for c in callers)] if "." in qn else []
        return {"symbol": qn, "callers": callers, "untyped_candidates": untyped}

    @tool
    def find_callees(con, symbol: str, depth: int = 1, limit: int = 100) -> dict:
        """O que o símbolo chama/instancia (transitivo até 'depth'); in_repo=false = biblioteca externa."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        return {"symbol": qn, "callees": _traverse(con, qn, ("CALLS", "INSTANTIATES", "RENDERS"), False,
                                                   max(1, min(depth, 6)), limit)}

    @tool
    def class_hierarchy(con, symbol: str) -> dict:
        """Ancestrais (MRO aproximada), subclasses diretas e indiretas, e métodos sobrescritos."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        anc = _traverse(con, qn, ("INHERITS",), False, 10, 100)
        desc = _traverse(con, qn, ("INHERITS",), True, 10, 300)
        overrides = [dict(r) for r in con.execute(
            "SELECT e.src AS method, e.dst AS overrides FROM edges e JOIN nodes n ON n.qn=e.src"
            " WHERE e.kind='OVERRIDES' AND n.parent=?", (qn,))]
        overridden_by = [dict(r) for r in con.execute(
            "SELECT e.dst AS method, e.src AS overridden_in FROM edges e JOIN nodes n ON n.qn=e.dst"
            " WHERE e.kind='OVERRIDES' AND n.parent=? LIMIT 200", (qn,))]
        return {"symbol": qn, "ancestors": anc, "descendants": desc,
                "overrides": overrides, "overridden_by": overridden_by}

    @tool
    def impact_analysis(con, symbol: str, depth: int = 3, limit: int = 200) -> dict:
        """O que pode quebrar se o símbolo mudar: dependentes transitivos via CALLS, INSTANTIATES,
        INHERITS, OVERRIDES, READS, WRITES, USES_TYPE e DECORATED_BY, agrupados por arquivo."""
        qn, cands = _resolve(con, symbol)
        if not qn:
            return _not_found(symbol, cands)
        dependents = _traverse(con, qn, IMPACT_KINDS, True, max(1, min(depth, 6)), limit)
        by_file: dict[str, int] = {}
        for d in dependents:
            f = d["at"].rsplit(":", 1)[0]
            by_file[f] = by_file.get(f, 0) + 1
        return {"symbol": qn, "dependents": dependents, "files_affected": by_file,
                "truncated": len(dependents) >= limit}

    @tool
    def trace_path(con, source: str, target: str, max_depth: int = 6,
                   edge_kinds: list[str] | None = None) -> dict:
        """Caminho mais curto no grafo de 'source' até 'target' (default: CALLS, INSTANTIATES,
        OVERRIDES, INHERITS). Útil para entender como uma entrada chega a uma implementação."""
        s, sc = _resolve(con, source)
        t, tc = _resolve(con, target)
        if not s:
            return _not_found(source, sc)
        if not t:
            return _not_found(target, tc)
        kinds = _kinds(edge_kinds, ("CALLS", "INSTANTIATES", "RENDERS", "OVERRIDES", "INHERITS"))
        prev: dict[str, tuple[str, str] | None] = {s: None}
        q = deque([(s, 0)])
        while q:
            cur, d = q.popleft()
            if cur == t:
                break
            if d >= max_depth:
                continue
            for r in con.execute(f"SELECT dst, kind FROM edges WHERE src=? AND kind IN ({_in(kinds)})"
                                 f" AND resolved=1", (cur, *kinds)):
                if r["dst"] not in prev:
                    prev[r["dst"]] = (cur, r["kind"])
                    q.append((r["dst"], d + 1))
            # sobe para a classe-mãe virtual: método -> mesmo método na base (já coberto por OVERRIDES)
        if t not in prev:
            return {"source": s, "target": t, "path": None,
                    "note": f"sem caminho até profundidade {max_depth} com {list(kinds)}"}
        path, cur = [], t
        while prev[cur] is not None:
            p, k = prev[cur]
            path.append({"from": p, "via": k, "to": cur})
            cur = p
        return {"source": s, "target": t, "path": list(reversed(path))}

    @tool
    def file_outline(con, path: str) -> dict:
        """Estrutura de um arquivo (caminho relativo ao repo): classes, funções, métodos,
        variáveis, imports e o que o importa."""
        path = path.lstrip("./")
        f = con.execute("SELECT path, module, error FROM files WHERE path=?", (path,)).fetchone()
        if not f:
            rows = con.execute("SELECT path FROM files WHERE path LIKE ? LIMIT 10", (f"%{path}",)).fetchall()
            return {"error": f"arquivo '{path}' não indexado", "candidates": [r[0] for r in rows]}
        return {
            "file": dict(f),
            "symbols": [dict(r) for r in con.execute(
                "SELECT qn, kind, line, end_line, signature FROM nodes WHERE file=? ORDER BY line", (path,))],
            "imports": [dict(r) for r in con.execute(
                "SELECT alias, target FROM imports WHERE file=? ORDER BY alias", (path,))],
            "imported_by": [r[0] for r in con.execute(
                "SELECT DISTINCT file FROM imports WHERE target=? OR target LIKE ? LIMIT 100",
                (f["module"], f["module"] + ".%"))],
        }

    @tool
    def graph_query(con, sql: str, limit: int = 200) -> dict:
        """SQL somente-leitura (SELECT/WITH) sobre o grafo. Tabelas: nodes(qn, kind, name, file, line,
        end_line, parent, signature, doc), edges(src, dst, kind, file, line, resolved),
        imports(module, alias, target, file), files(path, module, sha1, mtime, error),
        refs(src, kind, target, file, line, scope_class), nodes_fts (FTS5), jobs."""
        if not re.match(r"^\s*(select|with)\b", sql, re.I) or ";" in sql.strip().rstrip(";"):
            return {"error": "apenas uma instrução SELECT/WITH é permitida"}
        cur = con.execute(sql.strip().rstrip(";"))
        cols = [c[0] for c in cur.description or []]
        rows = cur.fetchmany(max(1, min(limit, 1000)))
        return {"columns": cols, "rows": [list(r) for r in rows], "truncated": len(rows) == limit}

    @mcp.tool()
    async def request_reindex(full: bool = False) -> str:
        """Pede uma reindexação (normalmente desnecessário: o daemon reindexa a cada mudança).
        full=true reparseia tudo. Espera o job terminar e devolve as estatísticas."""
        import subprocess
        import sys
        await wait_for_index()
        args = [sys.executable, "-m", "codegraph", "--repo", str(cfg.repo), "index"]
        if full:
            args.append("--full")
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(HOME))
        out, err = await proc.communicate()
        if proc.returncode != 0:
            return json.dumps({"error": err.decode()[-2000:]})
        return out.decode()

    if os.environ.get("CODEGRAPH_WATCH") == "1":
        _start_watcher(cfg)
    elif not cfg.db_path.exists():
        import subprocess
        import sys
        subprocess.Popen(
            [sys.executable, "-m", "codegraph", "--repo", str(cfg.repo), "index"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(HOME), start_new_session=True)

    mcp.run("stdio")


def _start_watcher(cfg: Config) -> None:
    """Sobe `codegraph watch` como filho do MCP: reindexa a cada mudança e morre junto com a sessão."""
    import atexit
    import ctypes
    import signal
    import subprocess
    import sys

    def die_with_parent() -> None:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG

    log = open(cfg.data_dir / f"{cfg.name}.watch.log", "ab")
    proc = subprocess.Popen(
        [sys.executable, "-m", "codegraph", "--repo", str(cfg.repo), "watch"],
        stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=str(HOME), preexec_fn=die_with_parent)
    atexit.register(proc.terminate)
