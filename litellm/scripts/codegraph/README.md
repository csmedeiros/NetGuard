# codegraph-indexer

Indexa uma codebase Python em grafo de conhecimento (SQLite + FTS5) e expõe navegação via MCP.

- Nós: module, class, function, method, variable, attribute.
- Arestas: CONTAINS, IMPORTS, CALLS, INSTANTIATES, INHERITS, OVERRIDES, READS, WRITES, USES_TYPE, DECORATED_BY.
- `systemctl enable --now codegraph@<repo>` (unit em `deploy/`, ajuste o caminho do clone) observa `/root/<repo>`; cada mudança gera um job incremental (um por vez, flock).
- Tools MCP esperam o job terminar antes de responder (`CODEGRAPH_MCP_WAIT_S`, padrão 900 s).

```
bin/codegraph index [--full]   # indexação manual
bin/codegraph status
bin/codegraph mcp              # servidor MCP stdio
```

Os MCPs `codegraph` e `codegraph-ui` já estão declarados no `.mcp.json` da raiz do repo. Ao abrir o Claude Code aqui e aprovar os servidores do projeto, eles ficam disponíveis. Na primeira execução `bin/codegraph` cria `.venv` com `uv` (Python 3.12, `requirements.txt`), e a primeira consulta indexa o repo se ainda não houver banco em `data/`. Para reindexar sozinho a cada mudança, use os serviços systemd abaixo.

## Índice TypeScript (separado)

`CODEGRAPH_LANG=ts` troca o parser (tree-sitter TS/TSX) e grava em banco próprio (`CODEGRAPH_NAME`).
Nós extras: interface, type, enum; aresta extra RENDERS (JSX `<Comp/>`). qn = caminho sem extensão
(`src/components/Teams.tsx` → `src.components.Teams`), `@/` → `src/`.

```
systemctl enable --now codegraph-ts@NetGuard      # lê deploy/NetGuard.ts.env
```

Testes: `tests/e2e_watch_ts.py`, `tests/mcp_smoke.py`, `tests/e2e_watch.py`, `tests/concurrency.py`. Medição: `bin/measure.sh <label> <cmd>`.
Limitação: sem inferência de tipo de variáveis locais (ver `untyped_candidates` em `find_callers`); Python e TypeScript (índices separados).
