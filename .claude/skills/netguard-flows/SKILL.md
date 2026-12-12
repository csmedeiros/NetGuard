---
name: netguard-flows
description: Rastreia fluxo A→B e mede impacto de mudança no NetGuard com o codegraph (trace_path, impact_analysis). Use antes de mudar assinatura ou comportamento compartilhado, ou para explicar um fluxo de ponta a ponta.
---

# Ramo relações: fluxo e impacto

- Fluxo A→B: `trace_path(source, target)`. Se vier vazio, a ligação provavelmente passa por dispatch dinâmico ou router: use `find_callees(A, depth=2)` e procure o ponto onde o grafo para, então siga com o ramo registry.
- Impacto: `impact_analysis(symbol, depth=2)` dá dependentes transitivos (CALLS, INHERITS, OVERRIDES, RENDERS). Para um método de classe base, inclua os overrides (`class_hierarchy`).

Regras gerais de exploração (codegraph obrigatório, conferir nas duas fontes) estão na skill `netguard-explore`.
