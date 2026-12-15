# Isolamento por team

## O que é

Toda leitura do NetGuard (eventos de DLP, visões gerais, contagens) aplica o escopo do chamador na própria query do banco. Só `PROXY_ADMIN` e `PROXY_ADMIN_VIEW_ONLY` leem todos os teams. Os demais leem o team da própria key e os teams de que são membros. Pedir um team fora do escopo devolve 403, e nunca uma lista vazia que esconda o erro.

## Quando usar

Em toda rota ou query que lê dado ligado a team, key ou usuário, e em toda mudança em `resolve_team_filter`, `caller_team_scope` ou nas listas de rota de `_types.py`.

## Por que

As listas de acesso de `_types.py` liberam as rotas de DLP para qualquer usuário interno. A única barreira entre teams é o filtro dentro do handler. Um filtro vazio por engano mostra o prompt mascarado de todos os teams.

## Como verificar

- Todo caminho do resolvedor de escopo foi seguido: admin, membro com e sem `team_id`, team fora do escopo, key sem team e sem usuário.
- O filtro chega ao `where` de `find_many` e de `count`, não só à resposta.
- `team_id=""` não vira "sem filtro" para quem não é admin.
- Um teste com linhas de dois teams prova que um membro de um só não vê as do outro.

## Exemplo

Caso real (bug plantado na PoC CM-97): `resolve_team_filter` devolvia `{}` para um membro sem `team_id`, e a query lia todos os teams. Dois slices de review bloquearam o PR. O teste que falta é o que compõe `caller_team_scope`, `resolve_team_filter`, `events_where` e a tabela com linhas de teams diferentes.
