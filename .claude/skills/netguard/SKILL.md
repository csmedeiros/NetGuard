---
name: netguard
description: Roteador de skills do NetGuard (/root/NetGuard). Use no início de qualquer tarefa neste repositório, inclusive qualquer exploração do código, para decidir qual skill carregar.
---

# NetGuard — roteador de skills

Esta skill só decide qual skill chamar. Ache a linha da tarefa e carregue a skill indicada com a Skill tool. Se a tarefa cruza linhas, carregue cada uma.

## Exploração de codebase

Toda exploração usa o codegraph; as skills abaixo exigem isso. Carregue `netguard-explore` primeiro e, junto, a do ramo.

| Pergunta | Skill |
|---|---|
| Onde fica X, quem chama X, quem herda X, onde o componente X é usado | `netguard-explore` |
| Que rota/handler atende esta tela da UI | `netguard-ui-to-backend` |
| Env var, mensagem de erro, log, rota | `netguard-literals` |
| Qual classe atende o provider Y / dispatch por string | `netguard-dispatch` |
| Fluxo A→B, impacto de uma mudança | `netguard-flows` |
| Testes de X, por que está assim, código morto, chave de dict | `netguard-maintenance` |

## Demais tarefas

| Tarefa | Skill |
|---|---|
| Bug difícil, regressão de performance | `mattpocock-skills:diagnosing-bugs` |
| Feature ou fix test-first | `mattpocock-skills:tdd` |
| Desenhar interface de módulo, seams | `mattpocock-skills:codebase-design` |
| Revisar bugs na branch / PR | `code-review` |
| Revisar padrões + spec | `mattpocock-skills:code-review` |
| Limpeza de código alterado | `simplify` |
| Escrever corpo de PR | `mattpocock-skills:pr` |
| Conflito de merge/rebase | `mattpocock-skills:resolving-merge-conflicts` |
| Rodar o proxy/app para ver a mudança | `run` |
| Testar guardrail do CodeMax com histórico real | `codemax-guardrail-replay-test` |
| Publicar release do CodeMax | `codemax-release` |
| Evals | `evals-start` |
| Criar ou editar uma skill | `mattpocock-skills:writing-for-agents` |
