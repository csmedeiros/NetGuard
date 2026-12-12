"""CLI: python -m codegraph {index,status,watch,mcp} [--repo PATH]"""
from __future__ import annotations

import argparse
import json
import sys

from . import config, db
from .indexer import is_job_running, run_job


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="codegraph")
    ap.add_argument("--repo", help="repositório (default: $CODEGRAPH_REPO ou a raiz deste repo)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_idx = sub.add_parser("index", help="roda um job de indexação agora (espera o lock)")
    p_idx.add_argument("--full", action="store_true", help="reparseia tudo, ignorando sha1")
    sub.add_parser("status", help="estado do índice e últimos jobs")
    sub.add_parser("watch", help="daemon: observa o repo e enfileira reindexações")
    sub.add_parser("mcp", help="servidor MCP (stdio)")
    p_job = sub.add_parser("_job", help=argparse.SUPPRESS)     # usado pelo daemon
    p_job.add_argument("--job-id", type=int, required=True)
    p_job.add_argument("--paths-file")
    args = ap.parse_args(argv)
    cfg = config.load(args.repo)

    if args.cmd == "index":
        stats = run_job(cfg, "full" if args.full else "incremental", "cli")
        print(json.dumps(stats, indent=2))
    elif args.cmd == "status":
        con = db.connect(cfg.db_path)
        out = {
            "repo": str(cfg.repo), "db": str(cfg.db_path),
            "db_mb": round(cfg.db_path.stat().st_size / 2**20, 1) if cfg.db_path.exists() else 0,
            "job_running": is_job_running(cfg),
            "files": con.execute("SELECT COUNT(*) FROM files").fetchone()[0],
            "nodes_by_kind": dict(con.execute("SELECT kind, COUNT(*) FROM nodes GROUP BY kind")),
            "edges_by_kind": dict(con.execute("SELECT kind, COUNT(*) FROM edges GROUP BY kind")),
            "jobs": [dict(r) for r in con.execute(
                "SELECT id, kind, status, reason, files, stats, error FROM jobs ORDER BY id DESC LIMIT 5")],
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
    elif args.cmd == "watch":
        from .worker import watch
        watch(cfg)
    elif args.cmd == "_job":
        paths = None
        if args.paths_file:
            with open(args.paths_file) as f:
                paths = set(json.load(f))
        stats = run_job(cfg, "incremental", "watch", paths=paths, job_id=args.job_id)
        print(json.dumps(stats))
    elif args.cmd == "mcp":
        from .mcp_server import serve
        serve(cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
