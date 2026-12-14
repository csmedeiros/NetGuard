---
name: board-manager
description: Gestão do board do NetGuard no Linear (time CM, projeto NetGuard). Mantém o status do card fiel ao trabalho (In Progress, In Review, Done) e escreve título e descrição de issue no padrão 5W2H, sempre com critérios de sucesso e de falha e, quando o fluxo passa pela UI, com testes de UI gravados pela skill evidence-recording. Use ao criar, editar, começar, abrir PR ou fechar qualquer card, ou quando pedirem para arrumar o board.
---

# board-manager

Dono do estado do board. Outras skills (`netguard-milestone-plan`, `netguard-autopilot`) decidem o que fazer; esta decide como o card é escrito e em que status ele está. Todo card é do time `CM`, projeto **NetGuard**.

## 1. Status

O status reflete o que está acontecendo agora, não o que se planeja. Mova o card no mesmo momento do evento e confirme lendo o card de volta.

| Evento | Status | Regra |
|---|---|---|
| Card criado sem execução | **Backlog** ou **Todo** | Todo só sem perguntas abertas. Pergunta aberta vai para Backlog com label `PoC` |
| Execução começou (primeira investigação, branch ou commit) | **In Progress** | Atribua a quem executa antes de mover. Um card só fica In Progress enquanto alguém trabalha nele |
| PR aberto, ainda não mergeado, esperando review | **In Review** | Link do PR anexado ao card. PR fechado sem merge volta o card para In Progress (ou Canceled, se abandonado) |
| PR mergeado na branch padrão (`master`) | **Done** | Só depois de confirmar o merge no GitHub (`merged: true`). Nunca por PR aberto, aprovado ou mergeado em branch de integração |
| Trabalho abandonado | **Canceled** | Comentário com o motivo |

Proibido:

- Card In Progress sem ninguém trabalhando nele, ou parado há dias sem comentário de bloqueio.
- Card In Review sem PR aberto.
- Card Done sem merge confirmado na branch padrão. Card de milestone mergeado só na branch de integração continua In Review até o PR consolidado entrar.
- Pular estado para trás sem comentário (ex.: Done de volta para In Progress).

Ao arrumar o board, liste os cards do projeto, compare cada status com o estado real do PR (`gh api repos/{owner}/{repo}/pulls?head=<owner>:CM-123&state=all`) e corrija divergências, comentando cada correção.

## 2. Título

Formato: `<escopo> | <resultado observável>`, no imperativo ou como resultado, em português, até cerca de 80 caracteres.

- Escopo é o milestone (`M3 / ...`), a área (`Proxy`, `UI`, `Skill`) ou o tipo (`Bug`).
- O resultado diz o que muda para quem usa, não a tarefa técnica. Bom: `UI | Tela de chaves mostra o budget restante`. Ruim: `Ajustar componente KeyTable`.
- Bug descreve o sintoma corrigido: `Bug | Proxy deixa de cobrar tokens em cache duas vezes`.

## 3. Descrição (5W2H)

Toda issue usa este template, nesta ordem. Nenhuma seção é omitida. Seção sem conteúdo diz explicitamente "Não se aplica" e por quê.

```markdown
## 5W2H
- **O quê:** resultado entregue e comportamento afetado.
- **Por quê:** problema ou objetivo, com evidência (bug report, métrica, card pai).
- **Onde:** módulos, rotas, telas e arquivos envolvidos.
- **Quem:** quem é afetado (usuário, admin, agente) e quem executa.
- **Quando:** gatilho ou prazo, e dependências de outros cards (bloqueado por / bloqueia).
- **Como:** abordagem técnica resumida.
- **Quanto:** tamanho (arquivos, PRs, estimativa) e custo ou impacto relevante.

## Critérios de sucesso
- Condições observáveis e verificáveis que, juntas, fecham o card.

## Critérios de falha
- Condições que reprovam a entrega mesmo que o resto passe (regressão, erro exibido, dado incorreto, limite estourado).

## Testes de UI
- Fluxo na UI, passo a passo (URL, cliques, campos e valores), resultado esperado e evidência gravada com a skill `evidence-recording`.
```

Regras:

- **Critérios de sucesso e de falha são obrigatórios em todo card**, inclusive tarefas internas. Cada critério precisa ser checável por outra pessoa, sem adjetivos vagos ("funciona bem", "mais rápido" sem número).
- **Testes de UI são obrigatórios em bug fix e feature sempre que o fluxo passa pela UI de alguma forma**, mesmo que a mudança seja só no backend (ex.: endpoint consumido por uma tela do dashboard). Os testes de UI são executados e gravados com a skill `evidence-recording`, e a evidência é anexada ao card e ao PR antes do card ir para In Review.
- Só use "Não se aplica" em Testes de UI quando nenhum caminho do usuário passa pela UI, e diga qual foi a verificação (ex.: "mudança só em CLI, sem tela").
- Se a skill `evidence-recording` não estiver disponível, o card não vai para In Review. Registre o bloqueio em comentário e mantenha In Progress.
- Detalhe extenso para agentes (planos, listas de arquivos, logs) vai numa seção recolhível `>>> Agent notes` no fim.

## Concluído quando

O card tem título no formato, descrição com as seções 5W2H, Critérios de sucesso, Critérios de falha e Testes de UI preenchidas, e o status bate com o estado real do trabalho e do PR.
