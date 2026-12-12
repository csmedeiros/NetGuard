# Ramo relações: fluxo e impacto

- Fluxo A→B: `trace_path(source, target)`. Se vier vazio, a ligação provavelmente passa por dispatch dinâmico ou router: use `find_callees(A, depth=2)` e procure o ponto onde o grafo para, então siga com o ramo registry.
- Impacto: `impact_analysis(symbol, depth=2)` dá dependentes transitivos (CALLS, INHERITS, OVERRIDES, RENDERS). Para um método de classe base, inclua os overrides (`class_hierarchy`).
- Testes que cobrem algo estão fora do índice: `rg -l '<nome>' tests/`.
- Histórico: `git log -S'<trecho>' --oneline -- <arquivo>` e `git blame -L`.
