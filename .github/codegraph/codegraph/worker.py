"""Daemon de reindexação automática.

- Observa o repositório com ``watchfiles`` (inotify via Rust; ~0% CPU parado).
- Mudanças são agrupadas por debounce; cada lote vira **um** job.
- Um job por vez: o loop só volta a consumir eventos quando o job termina; os eventos que chegam
  durante o job ficam acumulados no watcher e formam o próximo lote.
- Cada job roda num **subprocesso** (``python -m codegraph _job``): a memória do job é devolvida
  ao sistema ao final e o daemon fica pequeno quando ocioso.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from watchfiles import watch as fs_watch

from . import db
from .config import HOME, Config
from .indexer import enqueue, is_indexable

log = logging.getLogger("codegraph.worker")
MAX_PATHS_PER_JOB = 500          # acima disso (ex.: git checkout grande) faz varredura completa


def _run_subprocess_job(cfg: Config, job_id: int, paths: list[str] | None) -> int:
    args = [sys.executable, "-m", "codegraph", "--repo", str(cfg.repo), "_job", "--job-id", str(job_id)]
    tmp = None
    if paths is not None:
        tmp = tempfile.NamedTemporaryFile("w", delete=False, suffix=".json", dir=cfg.data_dir)
        json.dump(paths, tmp)
        tmp.close()
        args += ["--paths-file", tmp.name]
    t0 = time.time()
    try:
        proc = subprocess.run(args, capture_output=True, text=True, cwd=str(HOME))
    finally:
        if tmp:
            os.unlink(tmp.name)
    if proc.returncode != 0:
        log.error("job %s falhou (rc=%s): %s", job_id, proc.returncode, proc.stderr[-2000:])
    else:
        log.info("job %s ok em %.1fs: %s", job_id, time.time() - t0, proc.stdout.strip().replace("\n", " "))
    return proc.returncode


def watch(cfg: Config) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    con = db.connect(cfg.db_path)
    # recupera jobs órfãos (daemon morto no meio de um job)
    con.execute("UPDATE jobs SET status='failed', error='interrompido (daemon reiniciado)', finished=?"
                " WHERE status IN ('queued','running')", (time.time(),))
    con.commit()

    # ao subir: varredura para pegar o que mudou enquanto o daemon estava parado
    job = enqueue(con, "incremental", "startup scan")
    _run_subprocess_job(cfg, job, None)

    log.info("observando %s (debounce=%sms)", cfg.repo, cfg.debounce_ms)
    pending: set[str] = set()
    job: int | None = None
    last_event = 0.0
    # watchfiles agrupa por ~100ms e devolve conjunto vazio a cada 'rust_timeout' sem eventos;
    # o debounce de verdade é feito aqui para registrar o job como 'queued' JÁ no 1º evento
    # (o MCP passa a esperar imediatamente, sem janela de grafo desatualizado).
    # sem watch_filter: eventos descartados (ex.: o -shm do próprio banco, tocado pelo MCP enquanto
    # espera o job) não devolvem o controle e o debounce nunca venceria; o filtro é aplicado aqui
    for raw in fs_watch(cfg.repo, watch_filter=None, debounce=100, step=50,
                        rust_timeout=250, yield_on_timeout=True, recursive=True,
                        raise_interrupt=False):
        now = time.time()
        changes = {c for c in raw if is_indexable(cfg, Path(c[1]))}
        if changes:
            pending.update(str(Path(p).resolve().relative_to(cfg.repo)) for _, p in changes)
            last_event = now
            if job is None:
                job = enqueue(con, "incremental", "mudanças detectadas (aguardando debounce)")
                log.info("job %s enfileirado", job)
            continue
        if job is None or (now - last_event) * 1000 < cfg.debounce_ms:
            continue
        rels = sorted(pending)
        reason = f"{len(rels)} arquivo(s): {', '.join(rels[:5])}{' …' if len(rels) > 5 else ''}"
        con.execute("UPDATE jobs SET reason=? WHERE id=?", (reason[:500], job))
        con.commit()
        _run_subprocess_job(cfg, job, None if len(rels) > MAX_PATHS_PER_JOB else rels)
        pending.clear()
        job = None
