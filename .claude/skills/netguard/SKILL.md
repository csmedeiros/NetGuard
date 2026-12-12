---
name: netguard
description: Roteador do NetGuard (fork do LiteLLM em /root/NetGuard). Use no início de qualquer tarefa neste repositório para escolher a skill ou o módulo certo, e sempre que precisar explorar o código — localizar onde algo é feito, listar chamadores antes de mudar uma assinatura, achar subclasses, ver onde um componente da UI é usado, ligar uma tela ao handler Python, achar testes, investigar histórico, confirmar código morto, seguir uma chave de dict, achar onde uma env var ou mensagem de erro aparece, entender um registry/dispatch dinâmico, rastrear um fluxo ou medir impacto de uma mudança.
---

# NetGuard — roteador

Leia a tabela da tarefa, carregue a skill indicada (Skill tool) ou vá à seção. Não responda sobre o código sem passar pela seção **Exploração de codebase**.

## Skills

| Tarefa | Skill |
|---|---|
| Entender, localizar ou medir impacto no código | seção [Exploração de codebase](#exploração-de-codebase) abaixo |
| Bug difícil, regressão de performance | `mattpocock-skills:diagnosing-bugs` |
| Feature ou fix test-first | `mattpocock-skills:tdd` |
| Desenhar interface de módulo, seams | `mattpocock-skills:codebase-design` |
| Revisar a branch / um PR | `code-review` (bugs), `mattpocock-skills:code-review` (padrões + spec), `simplify` (limpeza) |
| Escrever corpo de PR | `mattpocock-skills:pr` (e as regras de PR do `AGENTS.md`) |
| Conflito de merge/rebase | `mattpocock-skills:resolving-merge-conflicts` |
| Rodar o proxy/app para ver a mudança | `run` |
| Testar guardrail do CodeMax com histórico real | `codemax-guardrail-replay-test` |
| Publicar release do CodeMax | `codemax-release` |
| Evals (por onde começar, judges, RAG) | `evals-start` |
| Criar ou editar uma skill | `mattpocock-skills:writing-for-agents` (escrita em `.claude/skills/` exige aprovação humana via hook) |

## Módulos de `litellm/`

| Área | Onde |
|---|---|
| Entrada do SDK (`completion`, `embedding`…) | `main.py`, `utils.py` |
| Router (deployments, retries, fallbacks, estratégias) | `router*.py`, `router_strategy/`, `router_utils/`, `router_rust/` |
| Providers e transformações de request/response | `llms/<provider>/`, `litellm_core_utils/prompt_templates/factory.py` |
| Superfícies de API | `responses/`, `messages/`, `chat/`, `embeddings/`, `images/`, `realtime_api/`, `batches/`, `files/`, `rerank_api/`, `a2a_protocol/` |
| Proxy (servidor, auth, keys, teams, spend) | `proxy/`, `proxy_auth/`, `schema.prisma` |
| Custo e capacidades de modelo | `cost_calculator.py`, `cost/`, `model_prices_and_context_window_backup.json` |
| Cache | `caching/`, `_redis.py` |
| Guardrails, logging, callbacks | `guardrails.py`, `integrations/` |
| MCP | `mcp_client/`, `experimental_mcp_client/` |
| Tipos compartilhados | `types/` |
| Dashboard (Next.js) | `ui/litellm-dashboard/` — índice `codegraph-ui` |
| `enterprise/` | licença comercial: **não usar nem modificar** |

Confirme a localização no grafo antes de agir; esta tabela só aponta por onde começar.

## Exploração de codebase

**O codegraph é obrigatório.** Toda afirmação sobre chamadas, herança, renderização, dispatch ou impacto sai do MCP `codegraph` (Python de `litellm/`) ou `codegraph-ui` (TS do dashboard), nunca da memória do LiteLLM upstream — este fork diverge. Grep/Read entram só depois, para o que o grafo não enxerga (strings, env vars, chaves de dict, testes, `untyped_candidates`) e para conferir. Se o grafo não estiver disponível ou `index_status` mostrar índice desatualizado, diga isso ao usuário (ou rode `request_reindex`) antes de cair para grep, e marque na resposta o que não foi verificado no grafo.

Grafo e texto são cegos um para o outro: o grafo perde chamadas dinâmicas, o grep perde aliases e re-exports. Uma resposta só está pronta depois de conferida nas duas fontes.

| Pergunta | Primeiro passo (grafo) | Detalhe |
|---|---|---|
| "Onde fica a função que faz X?" | `search_symbols` com o vocabulário do domínio | — |
| "Quem chama X?" / vou mudar a assinatura | `find_callers(depth=1)`, depois grep `X(` | — |
| "Quem herda/implementa X?" | `class_hierarchy` | — |
| "Onde o componente X é usado?" | `codegraph-ui` `find_callers` (via RENDERS) | — |
| "Que handler atende esta tela?" | `codegraph-ui` → rota → `codegraph` | [cross-stack](references/exploration/cross-stack.md) |
| env var, mensagem de erro, log, rota | grep acha a linha, `file_outline` dá o símbolo, `find_callers` o contexto | [literals](references/exploration/literals.md) |
| "Qual classe atende o provider Y?" | `search_symbols` do config, `class_hierarchy` | [dispatch](references/exploration/dispatch.md) |
| fluxo A→B, impacto de mudança | `trace_path`, `impact_analysis` | [flows](references/exploration/flows.md) |
| testes, histórico, código morto, chave de dict | `find_callers` + grep | [maintenance](references/exploration/maintenance.md) |

Regras:

- Passe o **nome qualificado** (`litellm.proxy.x.func`) quando já o tiver; nome curto ambíguo traz o homônimo errado (há dois `generate_key_fn`).
- `find_callers` devolve `symbol` (o chamador qualificado) e `at` (arquivo:linha); não reabra o arquivo para descobrir a função que contém a chamada.
- Ignore `in_repo=false` e caminhos sob `tests/`, salvo se a pergunta pedir testes.
- Leia código (`get_symbol include_source`, Read) só do símbolo final, para confirmar.

Concluído quando cada item da resposta tem arquivo + símbolo vindos do grafo, conferidos por texto, e nada de `tests/` entrou sem ser pedido.
