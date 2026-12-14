---
name: netguard
description: Roteia pedidos de trabalho no NetGuard (/root/NetGuard) para as skills netguard-* de exploração de codebase, de milestone, de criação de skills e de princípios de engenharia. Infere a rota pelo pedido e pelo contexto, pergunta só o que falta para decidir, carrega a skill escolhida sem copiar o procedimento dela e reporta capacidades indisponíveis sem fingir executá-las. Use no início de qualquer tarefa neste repositório, inclusive qualquer pergunta sobre o código.
---

# NetGuard — roteador

O `netguard` é um roteador fino. Carregue a skill escolhida com a Skill tool e siga o contrato dela. Não copie o procedimento dela aqui e não carregue todas as skills.

**Regra obrigatória — card e PR:** toda mudança no repositório tem um card do Linear no time `CM`, sempre no projeto **NetGuard**, e entra na `master` só por PR. A branch se chama exatamente como o card, em maiúsculas (`CM-123`). Não use o nome em minúsculas que o botão de branch do Linear gera (`cm-123`): o check recusa. Sem card, crie ou peça um antes de editar. O ruleset da `master` recusa push direto e só libera o merge com todos os CIs obrigatórios verdes, incluindo `linear-branch-name`.

**Regra obrigatória — sync com a master:** o hook `pre-push` (`litellm/scripts/githooks/pre-push`, ativado por `make install-hooks`) busca a branch padrão do remote e recusa o push de branch que não a contenha. Antes do push, faça `git fetch origin master` e `git merge origin/master` (ou rebase) na branch. Nunca contorne com `--no-verify`. Em clone ou worktree novo, rode `make install-hooks`, senão o hook não dispara.

## Fluxo

```mermaid
flowchart TD
  START(["Pedido no NetGuard"]) --> RESOLVE{Intenção clara?}
  RESOLVE -->|não| ASK[Uma pergunta sobre o que falta]
  ASK --> RESOLVE
  RESOLVE -->|sim| ROUTE{Rota principal}
  ROUTE -->|onde fica, quem chama, quem herda, uso de componente| EXP[netguard-explore]
  ROUTE -->|tela da UI para handler| UI[netguard-ui-to-backend]
  ROUTE -->|env var, erro, log, rota| LIT[netguard-literals]
  ROUTE -->|provider ou dispatch por string| DIS[netguard-dispatch]
  ROUTE -->|fluxo A para B, impacto| FLO[netguard-flows]
  ROUTE -->|testes, histórico, código morto, chave de dict| MAN[netguard-maintenance]
  ROUTE -->|planejar milestone, PoC, quebrar demanda grande| PLAN[netguard-milestone-plan]
  ROUTE -->|executar ou continuar milestone| AUTO[netguard-autopilot]
  ROUTE -->|criar, escrever ou mover card, arrumar o board| BOARD[board-manager]
  ROUTE -->|criar ou alterar skill do NetGuard| SKL[netguard-skill-create]
  ROUTE -->|princípios para planejar, implementar ou revisar| FND[netguard-foundation]
  FND --> EXP
  PLAN --> EXP
  AUTO --> EXP
  UI --> EXP
  LIT --> EXP
  DIS --> EXP
  FLO --> EXP
  MAN --> EXP
  ROUTE -->|sem rota| NONE[Reportar que não há skill e seguir sem roteador]
```

## Resolver e passar adiante

1. Resolva a intenção, o alvo e a ação pedida a partir do pedido atual e da conversa. Nunca exija que o usuário nomeie a skill.
2. Escolha **uma** rota principal na tabela abaixo. Toda rota de exploração carrega também `netguard-explore`, que torna o codegraph obrigatório.
3. Diga em uma linha qual skill foi escolhida e por quê.
4. Se a intenção continuar ambígua, faça uma única pergunta sobre o que falta e segure o trabalho dependente. Não invente alvo.
5. Respeite o limite da rota. Uma rota de leitura não autoriza editar código sem um pedido novo.
6. Se nenhuma rota servir, diga que o roteador não cobre a tarefa e siga sem ele. Não substitua por uma skill sem relação.

## Rota principal

| Intenção | Carregar | Limite |
|---|---|---|
| Onde fica X, quem chama X, quem herda X, onde o componente X é usado | `netguard-explore` | Somente leitura. Codegraph antes de grep |
| Que rota ou handler atende uma tela ou ação da UI | `netguard-ui-to-backend` + `netguard-explore` | Somente leitura. Responde com a rota como declarada no backend |
| Onde uma env var, mensagem de erro, log ou rota aparece | `netguard-literals` + `netguard-explore` | Somente leitura. Exclui `tests/` e docs, salvo pedido |
| Qual classe atende o provider Y, dispatch por string | `netguard-dispatch` + `netguard-explore` | Somente leitura. Resolve a classe na definição, não no re-export |
| Fluxo A para B, impacto de uma mudança | `netguard-flows` + `netguard-explore` | Somente leitura. Medir impacto não autoriza a mudança |
| Testes de X, por que está assim, código morto, chave de dict | `netguard-maintenance` + `netguard-explore` | Somente leitura. Código morto só se as duas fontes vierem vazias |
| Planejar um milestone, validar conceito com PoC, quebrar demanda grande em entregas | `netguard-milestone-plan` + `netguard-explore` | Só planeja e escreve cards. Não executa nem cria projeto |
| Gravar vídeo de evidência de uma jornada da UI | `evidence-recording` | Não salva nada em produção. Segredos só por env |
| Executar ou continuar um milestone planejado | `netguard-autopilot` + `netguard-explore` | Só sobre milestone com plano pronto. Nunca faz merge na `master` |
| Criar, escrever ou mover card no Linear, arrumar o board | `board-manager` | Só mexe no Linear. Done só com merge confirmado |
| Criar ou alterar uma skill do NetGuard | `netguard-skill-create` | Só escreve em `.claude/skills/` do repo NetGuard e registra a rota aqui |
| Que princípios do NetGuard valem para esta mudança (upstream, DLP, isolamento, rotas, feature map, testes) | `netguard-foundation` + `netguard-explore` | Só orienta. Escolher princípios não autoriza mudar código |

## Disponibilidade

A tabela acima é o único índice de capacidades do roteador. Confirme que a skill escolhida está instalada (aparece na lista de skills) antes de passar adiante. Se não estiver, reporte como indisponível e não diga que ela rodou.

## Exemplos de roteamento

- "Onde o proxy valida a virtual key?" -> `netguard-explore`.
- "Vou mudar a assinatura de `completion`, quem chama?" -> `netguard-explore`, depois `netguard-flows` para o impacto.
- "Que endpoint o botão de bloquear team chama?" -> `netguard-ui-to-backend`.
- "De onde vem `LITELLM_MASTER_KEY`?" -> `netguard-literals`.
- "Quem trata `custom_llm_provider=bedrock` no embedding?" -> `netguard-dispatch`.
- "Essa função ainda é usada?" -> `netguard-maintenance` (código morto).
- "Por que esse retry foi adicionado?" -> `netguard-maintenance` (histórico).
- "Quero entregar o rate limit por team em duas etapas" -> `netguard-milestone-plan`.
- "Toca o M1" ou "continua o milestone" -> `netguard-autopilot`.
- "Cria uma skill para medir performance" -> `netguard-skill-create`.
- "O que preciso cuidar ao mexer no content filter?" -> `netguard-foundation`.
- "Corrija esse bug" -> sem rota de entrega neste roteador. Explore com a rota adequada e reporte que a correção fica fora dele.
