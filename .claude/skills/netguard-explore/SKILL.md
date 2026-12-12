---
name: netguard-explore
description: Exploração do código do NetGuard com o codegraph (obrigatório). Use para localizar onde algo é feito, listar chamadores antes de mudar uma assinatura, achar subclasses/implementações ou ver onde um componente da UI é usado.
---

# Exploração de código no NetGuard

**O codegraph é obrigatório.** Toda afirmação sobre chamadas, herança, renderização, dispatch ou impacto sai do MCP `codegraph` (Python de `litellm/`) ou `codegraph-ui` (TS de `litellm/ui/litellm-dashboard`), nunca da memória do LiteLLM upstream, porque este fork diverge. Grep/Read entram depois, só para o que o grafo não enxerga (strings, env vars, chaves de dict, testes, `untyped_candidates`) e para conferir. Se o grafo estiver indisponível ou `index_status` mostrar índice desatualizado, avise o usuário (ou rode `request_reindex`) antes de cair para grep, e marque na resposta o que não foi verificado no grafo.

Grafo e texto são cegos um para o outro: o grafo perde chamadas dinâmicas, o grep perde aliases e re-exports. A resposta só está pronta depois de conferida nas duas fontes.

| Pergunta | Primeiro passo |
|---|---|
| "Onde fica a função que faz X?" | `search_symbols` com o vocabulário do domínio |
| "Quem chama X?" / vou mudar a assinatura | `find_callers(depth=1)`, depois grep `X(` |
| "Quem herda/implementa X?" | `class_hierarchy` |
| "Onde o componente X é usado?" | `codegraph-ui` `find_callers` (via RENDERS) |

## Regras

- Passe o **nome qualificado** (`litellm.proxy.x.func`) quando já o tiver; nome curto ambíguo traz o homônimo errado (há dois `generate_key_fn`).
- `find_callers` devolve `symbol` (o chamador qualificado) e `at` (arquivo:linha); não reabra o arquivo para descobrir a função que contém a chamada.
- Ignore `in_repo=false` e caminhos sob `tests/`, salvo se a pergunta pedir testes.
- Use `file_outline` para achar o símbolo que envolve uma linha achada por grep.
- Leia código (`get_symbol include_source`, Read) só do símbolo final, para confirmar.

Concluído quando cada item da resposta tem arquivo + símbolo vindos do grafo, conferidos por texto, e nada de `tests/` entrou sem ser pedido.
