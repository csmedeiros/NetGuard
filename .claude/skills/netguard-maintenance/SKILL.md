---
name: netguard-maintenance
description: Manutenção no NetGuard: testes que cobrem um símbolo, histórico (por que o código está assim), confirmação de código morto e dataflow por chave de dict/metadata.
---

# Ramos de manutenção: testes, histórico, código morto, dataflow

Nenhum destes está no grafo (testes e strings ficam fora do índice); o grafo só ajuda a fechar a resposta.

## Testes que cobrem um símbolo
1. `rg -l '\b<nome>\b' tests/` (Python) ou `rg -l '<nome>' litellm/ui/litellm-dashboard --glob '*.test.ts*'` (UI).
2. Inclua testes de quem o chama: pegue `find_callers(depth=1)` e repita o grep com esses nomes.
3. Concluído quando cada teste listado importa ou referencia o símbolo (ou um chamador direto).

## Histórico (por que está assim)
- `git log -S'<trecho>' --oneline -- <arquivo>` acha o commit que introduziu/removeu o trecho; `git blame -L <ini>,<fim> <arquivo>` dá a linha; `git show <sha>` traz a mensagem e o PR.
- Concluído quando a resposta cita commit(s) e o motivo tirado da mensagem/PR, não uma suposição.

## Código morto
1. `find_callers(symbol)` e `get_relations(direction="in")` vazios são só candidatos.
2. Confirme por texto que o nome não aparece como string: `rg -n '<nome>' litellm --glob '!**/tests/**'` (registries, `getattr`, rotas, `__all__`, entry points em `pyproject.toml`, YAML de config).
3. Concluído quando as duas fontes estão vazias, ou a resposta lista exatamente onde o nome ainda aparece.

## Dataflow por chave de dict / metadata
1. `rg -n "\[['\"]<chave>['\"]\]|\.get\(['\"]<chave>['\"]|<chave>=" litellm --glob '!**/tests/**'`.
2. Separe escritas (`[...] =`, `setdefault`, `update(`, kwargs) de leituras; nomeie a função de cada uma com `file_outline`.
3. Para ligar escrita → leitura, use `trace_path` entre as funções encontradas.

Regras gerais de exploração (codegraph obrigatório, conferir nas duas fontes) estão na skill `netguard-explore`.
