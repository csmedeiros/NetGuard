---
name: netguard-autopilot
description: Executa um milestone aprovado do NetGuard no Linear (projeto NetGuard, time CM), um card por vez, até a validação final e a parada para perguntar o próximo milestone. Cada card vira um PR pequeno na branch de integração do milestone, com handoff independente; o milestone fecha num PR único para a main. Use quando pedirem para executar, rodar ou tocar um milestone, ou para continuar um milestone em andamento. Só opera sobre milestone planejado; planejar é do netguard-milestone-plan.
---

# Autopilot de milestone no NetGuard

Executa um milestone já planejado com `netguard-milestone-plan`. Não existe modo de card avulso aqui: sem milestone aprovado, planeje primeiro. Cards, relações e status vão direto no Linear (time `CM`, projeto **NetGuard**).

## Autonomia

Decida e continue quando o próximo passo é claro, reversível e está no escopo. Pergunte **só** para: ação destrutiva, merge na `main`, mudança de escopo, ou decisão que só uma pessoa toma. Pergunta de status ("terminou?", "por que parou?") não é motivo para parar: releia o estado vivo, responda em uma linha e siga. Não pergunte "posso continuar?".

Pare apenas quando: não há card executável, um limite informado acabou, há bloqueio real, ou o milestone terminou. Respeite limites de tentativas, tempo e custo dados pelo usuário e nunca invente padrões. Se repetir tentativa sem resultado novo ou andar em círculo, pare, registre no PR o que foi tentado e mude de caminho com evidência, ou reporte o bloqueio.

Antes de cada passo, releia o estado vivo (cards, relações, `gh pr list --state open`, status de checks). Não confie em memória de turnos anteriores.

## Início

1. Descoberta somente leitura do projeto, milestones, cards abertos e PRs abertos. Se o trabalho já está andando em outro lugar, pare e reporte.
2. Confirme o milestone alvo e que o plano passou pela densidade e pela prontidão. Faltou o card zero ou o de validação, crie no Linear (validação bloqueada pelo último card de entrega) e siga.
3. A branch do card zero (id em maiúsculas, ex.: `CM-70`) sai da `main` atual e é a base de integração do milestone.

## Loop, um card por vez

Nunca dois cards em paralelo, mesmo com vários prontos. Paralelismo só dentro do card, com subagentes para peças limitadas (investigar, implementar, validar, revisar), cada uma com o id do card e os critérios. Subagentes não escolhem nem iniciam outro card.

1. **Selecionar.** Pegue o primeiro card em **Todo** cujo antecessor está satisfeito (handoff feito). Nunca pegue Backlog nem card com pergunta aberta.
2. **Atribuir a mim** no Linear e confirme lendo de volta, antes de investigar ou implementar. Mover para **In Progress**.
3. **Checar prontidão de novo no início.** Se surgiu pergunta aberta: volte o card para Backlog com label `PoC`, um comentário de refinamento listando cada pergunta, e selecione o próximo. Nunca trave esperando resposta.
4. **Branch do card** (nome = id do card, maiúsculas) a partir da ponta atual da branch do card zero.
5. **Implementar** dentro do escopo, seguindo o `AGENTS.md` do repositório. Explore antes com `netguard-explore`. Antes do primeiro push, procure testes existentes que assertam o que a mudança move ou remove e atualize-os.
6. **Validar** (abaixo) e registrar o progresso em **commits do PR**. Comentário no Linear só para refinamento de pergunta.
7. **Abrir PR** não-draft contra a branch do card zero, linkando o card e o card zero. PRs de entrega do milestone ainda não rodam o CI da `main` (os workflows só disparam para `main`), então as checagens locais fazem esse papel.
8. **Handoff** (abaixo). Feito o handoff, faça merge do PR na branch do card zero, atualize o estado e volte ao passo 1.

Correção achada depois do handoff de um PR é **novo card** e novo PR na ponta atual da branch do card zero. Nunca reabra commits num PR já entregue.

## Validação

- Rode só o necessário: testes alterados e focados nos arquivos de produção tocados, com filtros conferidos antes de rodar. Suítes completas ficam para o CI.
- Antes de todo push que muda Python, `make check-light` e corrija o que reportar. Um check local que quebra ou não roda é bloqueio, não "pulado".
- Prove o comportamento real: proxy ao vivo, chamadas reais ao provider quando couber, o fluxo do usuário do ponto de entrada. Análise estática não prova runtime e mock não prova integração. Siga as regras de prova do `AGENTS.md` para o PR.
- Critério de aceite não atendido mantém o card em progresso e impede declarar entregue.

## Handoff de cada card

Todos os passos, em ordem. Falhou um, o card não vai para **In Review**.

1. PR aberto, não-draft, com a ponta igual à revisão validada.
2. Checagens locais da seção Validação verdes na ponta atual, com a evidência citada no PR.
   Confira também os limites do LiteLLM: a raiz do repositório com no máximo 15 entradas (nenhum item novo na raiz) e no máximo 20 arquivos alterados no PR. Estourou, divida o card antes do handoff.
3. Revisão independente por um subagente novo que não implementou o card (reviewer diferente do implementador), sobre o diff do PR contra a base. Zero achados materiais.
4. Zero threads e comentários não resolvidos no PR.
5. Lista de critérios de aceite, cada um como atendido (com evidência) ou não atendido.
6. Linear: card para **In Review**, parar os subagentes do card.
7. Merge do PR na branch do card zero. Ela é uma branch de integração do milestone, não a `main`.

Commit novo depois do passo 3 volta ao passo 2.

## Validação final do milestone

Com todos os cards de entrega entregues, o card `M<n> / Validation` vira o ativo.

1. Abra um **único PR da branch do card zero para a `main`** assim que houver diff. Ele consolida o milestone, e é nele que todos os CIs obrigatórios da `main` rodam.
2. Prove o resultado de negócio do milestone de ponta a ponta no fluxo real do usuário, com comandos e saídas no corpo do PR, em um proxy ao vivo quando o fluxo for de proxy. Entrega parcial, evidência velha ou dispatch sozinho não passam. Correção ou rebase invalida a evidência afetada e exige nova rodada.
3. Todos os CIs obrigatórios verdes na ponta exata, revisão independente única do PR consolidado e zero threads abertas.
4. Linear: card de validação e card zero para **In Review**. Não marque **Done** e não declare merge ou release.
5. **Nunca faça merge na `main`.** Merge na `main` exige aprovação humana explícita.
6. Reporte o milestone concluído: o que foi entregue, PRs e cards, checagens com resultado observado e riscos em aberto. Dê ao usuário um roteiro de teste manual do milestone inteiro (ambiente, revisão montada e checklist por card). Achados humanos viram cards de correção estreitos no milestone, cada um com PR próprio na branch do card zero.
7. Pergunte **uma vez** se segue para o milestone n+1 e espere. Silêncio ou autonomia geral não são aprovação. Registre a resposta no card zero do próximo milestone.

**Done** significa "mergeado na `main`" e só acontece depois da aprovação e do merge feitos pelo usuário.

## Concluído quando

Todo card do milestone está em In Review com handoff completo, o PR consolidado está verde na `main` e a pergunta do próximo milestone foi feita. Concluir o milestone não concede autoridade de merge.
