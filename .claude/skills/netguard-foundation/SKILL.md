---
name: netguard-foundation
description: Princípios de engenharia próprios do NetGuard (compatibilidade com o upstream LiteLLM, privacidade da DLP, isolamento por team, contrato de rotas, feature map e testes que provam comportamento), com a tabela do que ler por mudança e por slice de review. Use ao planejar, implementar ou revisar mudança no NetGuard, e como critério de cada slice do netguard-pr-review.
---

# Foundation do NetGuard

O `AGENTS.md` da raiz, herdado do LiteLLM, continua valendo inteiro (tipagem, imutabilidade, testes, migrações, prova, texto). Esta skill acrescenta só o que é do NetGuard. Quando os dois falam do mesmo assunto, vale o mais restritivo.

## Princípios

- [Compatibilidade com o upstream](references/upstream-compat.md): mudar o mínimo em arquivo do LiteLLM e registrar o ponto de contato.
- [Privacidade da DLP](references/dlp-privacy.md): prompt bruto nunca sai da requisição, MASK antes de ROUTE, evento completo.
- [Isolamento por team](references/team-isolation.md): toda leitura do NetGuard aplica o escopo do chamador na própria query.
- [Contrato de rotas](references/route-contracts.md): rota nova entra nas listas de acesso, no snapshot e na categoria exigida.
- [Feature map](references/feature-map.md): o mapa muda no mesmo PR que a feature.
- [Testes que provam comportamento](references/behavioral-tests.md): o teste passa pelo caminho composto que o usuário usa.

## O que ler por mudança

| A mudança toca | Ler |
|---|---|
| Arquivo que veio do LiteLLM (não está em "Próprios" do feature map) | Compatibilidade com o upstream, Feature map |
| Guardrail, content filter, `custom_guardrail.py`, `LiteLLM_DLPEventLogs` | Privacidade da DLP, Testes que provam comportamento |
| Rota ou query que lê dado de team, key ou evento | Isolamento por team, Contrato de rotas |
| Rota nova ou alterada (`@router.get`, `_types.py`, `_lazy_features.py`) | Contrato de rotas, Isolamento por team |
| Qualquer feature nova, alterada ou removida | Feature map |
| Teste novo ou alterado | Testes que provam comportamento |
| `schema.prisma` ou migração | Regras de migração do `AGENTS.md`, Compatibilidade com o upstream |

## Princípios por slice do netguard-pr-review

O `netguard-pr-review` chega no card CM-102 e lê esta tabela. Até lá, ela serve para uma revisão manual por slice.

| Slice | Lê por inteiro | Confere pelo índice |
|---|---|---|
| auth e isolamento | Isolamento por team, Contrato de rotas | Testes que provam comportamento |
| DLP e guardrails | Privacidade da DLP | Isolamento por team, Testes que provam comportamento |
| dados | Regras de migração do `AGENTS.md` | Privacidade da DLP, Compatibilidade com o upstream |
| compatibilidade com o upstream | Compatibilidade com o upstream, Feature map | Contrato de rotas |
| UI do dashboard | `litellm/ui/litellm-dashboard/AGENTS.md` | Isolamento por team |
| CI e ferramentas | `.github/AGENTS.md` e a seção de supply chain do `AGENTS.md` da raiz | Feature map |
| qualidade de testes | Testes que provam comportamento | os demais |

"Confere pelo índice" quer dizer: o revisor guarda a linha de resumo acima e só abre a referência quando o código parece quebrar o princípio.

## Como aplicar

1. Ache no feature map (`.github/netguard/FEATURE_MAP.md`) a feature dona de cada arquivo tocado.
2. Leia as referências da tabela "O que ler por mudança".
3. Antes de mudar comportamento, descubra contratos e chamadores reais com `netguard-explore`.
4. Se nenhum princípio daqui se aplica, diga isso. Escolher princípios não autoriza mudar código.
