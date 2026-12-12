---
name: netguard-milestone-plan
description: Planeja um milestone do NetGuard no Linear (projeto NetGuard, time CM) antes de qualquer execução. Valida o conceito com uma PoC descartável, aplica o limite de densidade do milestone, escreve os cards no contrato de issue e decide o que vai para Backlog (com label PoC) ou Todo. Use quando pedirem para planejar um milestone, quebrar uma demanda grande em entregas, ou quando houver dúvida de escopo antes de implementar. Não executa o milestone; isso é do netguard-autopilot.
---

# Plano de milestone no NetGuard

Planeja, não executa. Quem executa é `netguard-autopilot`. Toda leitura e escrita de cards, milestones e relações vai direto no Linear (time `CM`, projeto **NetGuard**). Nunca crie projeto: só milestones, e só quando o usuário pedir ou aprovar o milestone proposto.

Ground o plano no código com `netguard-explore`: contratos, chamadores e fluxos reais antes de desenhar cards.

## 1. Descoberta (somente leitura)

Antes de criar qualquer card, branch ou milestone, leia o projeto NetGuard, os milestones, os cards abertos, as relações e `gh pr list --state open`. Se o trabalho já está andando em outro card ou PR, pare e reporte. Leia o `AGENTS.md` da pasta alvo e dos pais.

## 2. PoC primeiro

Quando a incerteza principal não foi resolvida, recomende uma PoC pequena com demo antes de expandir o backlog. Se o usuário pedir a entrega final ou recusar a PoC, registre isso no card e siga.

- Crie ou reaproveite um card de PoC no mesmo milestone, com: pergunta, escopo limitado, demo ou checagem, aprendizado esperado e como descartar.
- Backend: API local descartável com requests, responses e erros de exemplo para fechar o contrato. Frontend: protótipo HTML com dados falsos.
- Rotule o que é mock. Um mock funcionando não prova integração, segurança nem performance.
- Descarte o código temporário depois de registrar os achados, salvo se o usuário o mantiver como fixture num PR próprio.
- Revise a demo com o usuário, ajuste critérios e contratos, e planeje só a próxima fatia validada. Critérios são provisórios.

Não crie cards futuros só para o plano parecer completo.

## 3. Densidade do milestone

Cada milestone é um lote de valor de produto.

1. No máximo **duas** features por milestone. Uma é o preferido.
2. Passou disso, divida em mais milestones, cada um pequeno e validável sozinho.
3. Nomes `M1 — <resultado>`, `M2 — <resultado>`, em ordem de execução, sem lacunas. Normalize prefixos faltando; peça confirmação só se mudar prioridade ou escopo.

Um plano que estoura o limite é rejeitado: redivida e confira de novo antes de criar cards.

## 4. Estrutura de cada milestone

- **Card zero** `M<n> / I:0 | <resultado> integration`: sua branch (nome = id do card, em maiúsculas) sai da `main` atual e é a base de integração. Registre nele os links de todos os PRs do milestone. Reaproveite se existir.
- **Cards de entrega**: um resultado limitado por card e um PR pequeno por card (meta: até 5 arquivos, normalmente no máximo 10; renomear e mover não contam). Limites herdados do LiteLLM: a raiz do repositório tem no máximo 15 entradas (check `root-entry-limit`), então nenhum card cria item novo na raiz, e o teto de arquivos por PR do check `oss-pr-file-cap` é 20. Card que não cabe nisso é dividido. Títulos `M<n> / <resumo>`.
- **Card de validação** `M<n> / Validation | <resultado>`: sempre o último, bloqueado só pelo último card de entrega.
- **Migração de schema (`schema.prisma`) ou de dados**: card e PR isolados, entregues primeiro, compatíveis com o código antigo. Consumidores vêm depois, com bloqueio transitivo.

Ordem: uma cadeia linear de bloqueios. Cada card (menos o primeiro) é bloqueado só pelo antecessor imediato e bloqueia no máximo um sucessor. Forks, joins e ciclos são parados e reconciliados; nunca remova bloqueio externo para formar a cadeia.

## 5. Contrato de cada card de entrega

| Pergunta | Resposta obrigatória |
|---|---|
| O que muda? | Um resultado limitado e o comportamento afetado |
| Por que aqui? | Objetivo do milestone e módulo dono, com evidência do grafo |
| E os dados? | Impacto em Prisma, Redis e spend logs, ou a conclusão "sem impacto" com a evidência inspecionada |
| O que vem antes? | Dependências explícitas de card |
| O que prova? | Checagens observáveis (seção Validação do `netguard-autopilot`) e como rodá-las |
| A `main` fica segura? | Estado intermediário compatível; flag só se o usuário pedir, desligada por padrão |
| Qual o limite do PR? | Um PR, com o mesmo nome de branch do card, dentro dos limites de arquivos e de raiz acima |

Comportamento incompleto fica inacessível: desligue rotas, chamadores e registros ainda não prontos. Menu escondido não basta.

Se o milestone toca persistência, inspecione modelos, queries, `schema.prisma`, migrações e testes (cite arquivos e linhas) e registre no card zero uma seção "Camada de dados e fluxo", com o fluxo atual e o proposto. Mudança de schema ou de contrato persistido exige validação explícita do usuário antes de os cards dependentes irem para Todo. Migração nunca reescreve linhas (regra do `AGENTS.md`).

## 6. Prontidão: Backlog ou Todo

Para cada card de entrega, antes de qualquer `Todo`:

1. Pergunta aberta (decisão, especificação, acesso ou valor faltando) → label **PoC**, status **Backlog**, nunca Todo. Crie a label `PoC` no time `CM` se não existir.
2. Pronto só quando houver: critérios de aceite, limite de PR, método de evidência, dependências e zero perguntas abertas. Aí vai para **Todo**.
3. O autopilot só pega cards em Todo.

Perguntas pequenas (nome dentro da convenção, qual helper existente usar, como rodar uma checagem, local de arquivo que o `AGENTS.md` já define) o agente responde sozinho e registra como suposição no card. Pergunte ao usuário só o que exige uma pessoa: comportamento de produto, escopo, troca irreversível, critério de aceite faltando, exceção de segurança.

## Concluído quando

O milestone passou na densidade, a camada de dados foi revisada, a cadeia de cards está linear com o card de validação por último, cada card está em Todo ou em Backlog com PoC e a pergunta que o segura, e o usuário aprovou o plano. Planejar não inicia execução.
