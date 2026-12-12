---
name: code-exploration
description: Roteiro de busca para explorar o código do NetGuard antes de agir. Use ao localizar onde algo é feito, listar chamadores antes de mudar uma assinatura, achar subclasses/implementações, ver onde um componente da UI é usado, ligar uma tela da UI ao handler Python, achar testes de uma função, investigar histórico, confirmar código morto, seguir uma chave de dict, achar onde uma env var é lida, achar a origem de uma mensagem de erro/log, entender um registry/dispatch dinâmico, rastrear um fluxo ou medir o impacto de uma mudança.
---

# Exploração de código no NetGuard

Duas fontes, cada uma forte onde a outra é cega:

- **Grafo** (MCP `codegraph` = Python de `litellm/`; `codegraph-ui` = TS de `litellm/ui/litellm-dashboard`): relações entre símbolos — quem chama, quem herda, quem renderiza, o que é afetado. Responde por nome qualificado; não enxerga strings, env vars, chaves de dict nem testes.
- **Texto** (Grep/rg): literais — mensagens, rotas, env vars, chaves, nomes passados como string em registries.

Comece pela fonte certa para o ramo, depois **confirme com a outra**. Uma resposta só está pronta quando a lista foi checada contra a segunda fonte (o grafo perde chamadas dinâmicas; o grep perde aliases e re-exports).

## Escolha o ramo

| Pergunta | Ramo | Primeiro passo |
|---|---|---|
| "Onde fica a função que faz X?" | localizar | `search_symbols` com o vocabulário do domínio; grep se nada vier |
| "Quem chama X?" / vou mudar a assinatura | chamadores | `find_callers(depth=1)` → grep `X(` para conferir |
| "Quem herda/implementa X?" | hierarquia | `class_hierarchy` |
| "Onde o componente X é usado?" | UI | `codegraph-ui` `find_callers` (via RENDERS) |
| "Que handler atende esta tela?" | UI→backend | [references/cross-stack.md](references/cross-stack.md) |
| env var, mensagem de erro, log, rota | literal | [references/literals.md](references/literals.md) |
| "Qual classe atende o provider Y?" | registry | [references/dispatch.md](references/dispatch.md) |
| fluxo A→B, impacto de mudança | relações | [references/flows.md](references/flows.md) |
| testes que cobrem X, por que está assim, código morto, chave de dict | manutenção | [references/maintenance.md](references/maintenance.md) |

## Regras de uso das tools

- Passe o **nome qualificado** (`litellm.proxy.x.func`) quando já o tiver; nome curto ambíguo traz o homônimo errado (ex.: existem dois `generate_key_fn`).
- `find_callers` devolve `symbol` (o chamador, já qualificado) e `at` (arquivo:linha) — isso já é a "função que contém a chamada"; não reabra o arquivo para descobri-la.
- Ignore resultados com `in_repo=false` e caminhos sob `tests/`, salvo se a pergunta pedir testes.
- Use `file_outline` para achar o método que envolve uma linha que o grep encontrou.
- Leia código (`get_symbol include_source`, Read) só do símbolo final, para confirmar.

## Concluído quando

Cada item da resposta tem arquivo + símbolo, conferido nas duas fontes, e nada de `tests/` entrou sem ser pedido.
