"""Job de indexação: varre o repo, reparseia só arquivos alterados (sha1) e re-resolve arestas.

Garantia de "um job por vez": todo job segura um ``flock`` exclusivo em ``<repo>.lock``
durante a execução e registra seu ciclo de vida na tabela ``jobs``. O MCP usa os dois
sinais para esperar o job terminar antes de responder.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import resource
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from . import db
from .config import Config
from . import parser as py_parser


def lang_of(cfg: Config):
    """Módulo da linguagem: precisa de module_name, parse_source, is_source, is_test."""
    if cfg.lang == "ts":
        from . import ts_parser
        return ts_parser
    return py_parser
from .resolver import Resolver


# ---- coordenação de jobs ---------------------------------------------------------
@contextmanager
def job_lock(cfg: Config, wait: bool = True):
    fd = os.open(cfg.lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def is_job_running(cfg: Config) -> bool:
    """True se algum processo segura o lock de indexação agora."""
    if not cfg.lock_path.exists():
        return False
    fd = os.open(cfg.lock_path, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def enqueue(con: sqlite3.Connection, kind: str, reason: str) -> int:
    cur = con.execute("INSERT INTO jobs(kind, status, reason, created) VALUES (?,?,?,?)",
                      (kind, "queued", reason[:500], time.time()))
    con.commit()
    return cur.lastrowid


# ---- varredura -------------------------------------------------------------------
def iter_sources(cfg: Config):
    max_bytes = cfg.max_file_kb * 1024
    lang = lang_of(cfg)
    for root, dirs, files in os.walk(cfg.repo):
        dirs[:] = [d for d in dirs if d not in cfg.ignore_dirs and not d.startswith(".")]
        for f in files:
            if not lang.is_source(f):
                continue
            if not cfg.include_tests and lang.is_test(f):
                continue
            p = Path(root, f)
            try:
                if p.stat().st_size > max_bytes:
                    continue
            except OSError:
                continue
            yield p


def is_indexable(cfg: Config, path: Path) -> bool:
    try:
        rel = path.resolve().relative_to(cfg.repo)
    except ValueError:
        return False
    lang = lang_of(cfg)
    if not lang.is_source(rel.name):
        return False
    if any(part in cfg.ignore_dirs or part.startswith(".") for part in rel.parts[:-1]):
        return False
    if not cfg.include_tests and lang.is_test(rel.name):
        return False
    return True


def _sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


# ---- escrita de um arquivo ---------------------------------------------------------
def _delete_file(cur: sqlite3.Cursor, rel: str) -> None:
    cur.execute("DELETE FROM nodes WHERE file=?", (rel,))
    cur.execute("DELETE FROM refs WHERE file=?", (rel,))
    cur.execute("DELETE FROM imports WHERE file=?", (rel,))
    cur.execute("DELETE FROM edges WHERE file=?", (rel,))
    cur.execute("DELETE FROM files WHERE path=?", (rel,))


def _write_file(cur: sqlite3.Cursor, rel: str, data: bytes, mtime: float, lang=py_parser) -> str | None:
    """Reparseia e grava um arquivo. Retorna mensagem de erro (ou None)."""
    _delete_file(cur, rel)
    module = lang.module_name(rel)
    err = None
    try:
        res = lang.parse_source(data.decode("utf-8", errors="replace"), rel)
    except (SyntaxError, ValueError, RecursionError) as e:
        err = f"{type(e).__name__}: {e}"[:300]
        res = None
    cur.execute("INSERT INTO files(path, module, sha1, mtime, indexed_at, error) VALUES (?,?,?,?,?,?)",
                (rel, module, _sha1(data), mtime, time.time(), err))
    if res is None:
        return err
    cur.executemany(
        "INSERT OR IGNORE INTO nodes(qn, kind, name, file, line, end_line, parent, signature, doc)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        [(n.qn, n.kind, n.name, rel, n.line, n.end_line, n.parent, n.signature, n.doc)
         for n in res.nodes])
    cur.executemany(
        "INSERT INTO refs(src, kind, target, file, line, scope_class) VALUES (?,?,?,?,?,?)",
        [(r.src, r.kind, r.target, rel, r.line, r.scope_class) for r in res.refs])
    cur.executemany(
        "INSERT OR IGNORE INTO imports(module, alias, target, file) VALUES (?,?,?,?)",
        [(module, a, t, rel) for a, t in res.imports.items()])
    cur.executemany(
        "INSERT INTO edges(src, dst, kind, file, line, resolved) VALUES (?,?,?,?,?,1)",
        [(n.parent, n.qn, "CONTAINS", rel, n.line) for n in res.nodes
         if n.parent and n.kind != "module"])
    return None


# ---- job ---------------------------------------------------------------------------
def run_job(cfg: Config, kind: str = "incremental", reason: str = "manual",
            paths: set[str] | None = None, job_id: int | None = None) -> dict:
    """Executa um job completo sob o lock. ``paths`` (relativos) restringe a varredura."""
    with job_lock(cfg):
        con = db.connect(cfg.db_path)
        if job_id is None:
            job_id = enqueue(con, kind, reason)
        t0, cpu0 = time.time(), time.process_time()
        con.execute("UPDATE jobs SET status='running', started=? WHERE id=?", (t0, job_id))
        con.commit()
        try:
            stats = _index(cfg, con, kind, paths)
            stats["seconds"] = round(time.time() - t0, 2)
            stats["cpu_seconds"] = round(time.process_time() - cpu0, 2)
            stats["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
            con.execute("UPDATE jobs SET status='done', finished=?, files=?, stats=? WHERE id=?",
                        (time.time(), stats["parsed"] + stats["deleted"], json.dumps(stats), job_id))
            con.commit()
            return stats
        except Exception as e:
            con.rollback()
            con.execute("UPDATE jobs SET status='failed', finished=?, error=? WHERE id=?",
                        (time.time(), f"{type(e).__name__}: {e}"[:1000], job_id))
            con.commit()
            raise
        finally:
            con.close()


def _index(cfg: Config, con: sqlite3.Connection, kind: str, paths: set[str] | None) -> dict:
    cur = con.cursor()
    known = {r[0]: (r[1], r[2]) for r in cur.execute("SELECT path, sha1, mtime FROM files")}
    force = kind == "full" or not known          # reparseia e re-resolve tudo
    scan_all = force or paths is None             # varre o repo inteiro (mtime/sha1 filtram)
    full = force

    if scan_all:
        candidates = {str(p.relative_to(cfg.repo)): p for p in iter_sources(cfg)}
        removed = set(known) - set(candidates)
    else:
        candidates, removed = {}, set()
        for rel in paths:
            p = cfg.repo / rel
            if p.exists() and is_indexable(cfg, p):
                candidates[rel] = p
            elif rel in known:
                removed.add(rel)

    changed: list[str] = []
    errors = 0
    pending = 0
    for rel, p in sorted(candidates.items()):
        try:
            st = p.stat()
            prev = known.get(rel)
            if prev and prev[1] == st.st_mtime and kind != "full":
                continue                                  # atalho: mtime igual
            data = p.read_bytes()
            if prev and prev[0] == _sha1(data) and kind != "full":
                cur.execute("UPDATE files SET mtime=? WHERE path=?", (st.st_mtime, rel))
                continue                                  # conteúdo igual (touch, checkout)
        except OSError:
            continue
        if _write_file(cur, rel, data, st.st_mtime, lang_of(cfg)):
            errors += 1
        changed.append(rel)
        pending += 1
        if pending >= cfg.commit_every:
            con.commit()
            pending = 0
    for rel in removed:
        _delete_file(cur, rel)
    con.commit()

    # resolução: tudo (full) ou só os arquivos afetados (incremental)
    resolver = Resolver(con)
    resolver.prime_inherits()
    touched_modules = {lang_of(cfg).module_name(r) for r in [*changed, *removed]}
    if full:
        to_resolve = sorted(r[0] for r in cur.execute("SELECT path FROM files"))
    else:
        to_resolve = sorted((set(changed) | resolver.affected_files(touched_modules)) - removed)
    n_edges = 0
    for i in range(0, len(to_resolve), cfg.commit_every):
        n_edges += resolver.resolve_files(to_resolve[i:i + cfg.commit_every])
        con.commit()
    # nós externos órfãos não existem como linhas; nada a limpar além das arestas por arquivo
    if full:
        con.execute("INSERT INTO nodes_fts(nodes_fts) VALUES('optimize')")
        con.commit()
        con.execute("VACUUM")
    # o VACUUM (e jobs grandes) deixam o WAL do tamanho do banco: devolve o espaço em disco
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    counts = dict(cur.execute("SELECT 'nodes', COUNT(*) FROM nodes").fetchall())
    counts.update(cur.execute("SELECT 'edges', COUNT(*) FROM edges").fetchall())
    return {
        "mode": "full" if full else ("scan" if scan_all else "incremental"),
        "scanned": len(candidates), "parsed": len(changed), "deleted": len(removed),
        "parse_errors": errors, "resolved_files": len(to_resolve), "edges_written": n_edges,
        "total_nodes": counts["nodes"], "total_edges": counts["edges"],
    }
