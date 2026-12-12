"""Schema SQLite do grafo de conhecimento.

Nós são identificados pelo nome qualificado (qn), ex.: ``litellm.router.Router.completion``.
Arestas guardam o qn de destino mesmo quando ele não existe no repo (externo), marcado em
``resolved=0``; isso permite reindexar um arquivo sem reescrever as arestas que apontam para ele.

Tipos de nó:   module, class, function, method, variable, attribute
Tipos de aresta (sintáticas): CONTAINS, IMPORTS, DECORATED_BY
Tipos de aresta (semânticas): CALLS, INSTANTIATES, INHERITS, OVERRIDES, READS, WRITES, USES_TYPE
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS files (
    path TEXT PRIMARY KEY, module TEXT NOT NULL, sha1 TEXT NOT NULL,
    mtime REAL NOT NULL, indexed_at REAL NOT NULL, error TEXT
);
CREATE TABLE IF NOT EXISTS nodes (
    qn TEXT PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
    file TEXT NOT NULL, line INTEGER, end_line INTEGER,
    parent TEXT, signature TEXT, doc TEXT
);
CREATE INDEX IF NOT EXISTS nodes_file ON nodes(file);
CREATE INDEX IF NOT EXISTS nodes_name ON nodes(name);
CREATE INDEX IF NOT EXISTS nodes_parent ON nodes(parent);

-- referências cruas extraídas pelo parser; o resolver as converte em arestas
CREATE TABLE IF NOT EXISTS refs (
    src TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL,
    file TEXT NOT NULL, line INTEGER, scope_class TEXT
);
CREATE INDEX IF NOT EXISTS refs_file ON refs(file);

-- mapa de imports por módulo: alias local -> qn importado (usado p/ resolver e re-exports)
CREATE TABLE IF NOT EXISTS imports (
    module TEXT NOT NULL, alias TEXT NOT NULL, target TEXT NOT NULL, file TEXT NOT NULL,
    PRIMARY KEY (module, alias)
);
CREATE INDEX IF NOT EXISTS imports_target ON imports(target);
CREATE INDEX IF NOT EXISTS imports_file ON imports(file);

CREATE TABLE IF NOT EXISTS edges (
    src TEXT NOT NULL, dst TEXT NOT NULL, kind TEXT NOT NULL,
    file TEXT NOT NULL, line INTEGER, resolved INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS edges_src ON edges(src, kind);
CREATE INDEX IF NOT EXISTS edges_dst ON edges(dst, kind);
CREATE INDEX IF NOT EXISTS edges_file ON edges(file);

CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
    qn, name, doc, content='nodes', content_rowid='rowid', tokenize='unicode61'
);
CREATE TRIGGER IF NOT EXISTS nodes_ai AFTER INSERT ON nodes BEGIN
  INSERT INTO nodes_fts(rowid, qn, name, doc) VALUES (new.rowid, new.qn, new.name, new.doc);
END;
CREATE TRIGGER IF NOT EXISTS nodes_ad AFTER DELETE ON nodes BEGIN
  INSERT INTO nodes_fts(nodes_fts, rowid, qn, name, doc) VALUES('delete', old.rowid, old.qn, old.name, old.doc);
END;

-- fila de jobs de reindexação (um por vez; ver worker.py)
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, status TEXT NOT NULL,
    reason TEXT, files INTEGER DEFAULT 0, created REAL NOT NULL,
    started REAL, finished REAL, stats TEXT, error TEXT
);
CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status);
"""


def connect(path: Path, readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30, check_same_thread=False)
    else:
        con = sqlite3.connect(path, timeout=30, check_same_thread=False)
        con.executescript(SCHEMA)
    con.row_factory = sqlite3.Row
    # limites de memória do SQLite: cache de 16 MiB, mmap desligado, temp em disco
    con.execute("PRAGMA cache_size=-16000")
    con.execute("PRAGMA mmap_size=0")
    con.execute("PRAGMA temp_store=FILE")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=30000")
    return con
