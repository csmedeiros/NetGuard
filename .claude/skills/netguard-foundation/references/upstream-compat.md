# Compatibilidade com o upstream

## O que é

O NetGuard é um fork do LiteLLM e recebe commits dele por merge. Todo arquivo que veio do LiteLLM muda o mínimo possível. O código do NetGuard vive em módulos próprios, e o arquivo do upstream só ganha o ponto de ligação (um import, um `include_router`, uma entrada numa lista).

## Quando usar

Em toda mudança num arquivo que não está em "Próprios" de nenhuma feature do feature map.

## Por que

Cada linha mudada num arquivo do upstream é um conflito possível no próximo sync. Renomear um símbolo do upstream espalha a mudança por todos os chamadores e testes, e todo chamador novo que o upstream trouxer quebra.

## Como verificar

- A lógica nova está num módulo próprio do NetGuard, e o arquivo do upstream só faz a ligação.
- Nenhum símbolo do upstream foi renomeado. Para expor um helper privado, importe pelo nome original.
- O arquivo tocado está em "Contato com o upstream" da feature dona, no feature map.
- Workflow novo vindo do upstream troca `main` por `master` (seção "Adaptações do fork" do mapa).

## Exemplo

Caso real (PR #28): `_get_user_team_ids` virou `get_user_team_ids` em `guardrail_endpoints.py`, o que mudou 5 chamadores e 10 alvos de patch nos testes. A ligação mínima teria sido importar `_get_user_team_ids` dentro de `dlp_events_endpoints.py` e deixar o upstream intacto. O rename já está na `master`, então hoje o nome é `get_user_team_ids`, e desfazer isso é decisão de um card próprio.
