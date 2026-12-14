# Contrato de rotas

## O que é

Uma rota nova do NetGuard só está completa quando entra em todos os lugares que o proxy lê. Isso inclui as listas de acesso por papel em `litellm/proxy/_types.py`, o registro lazy em `_lazy_features.py`, o snapshot `_lazy_openapi_snapshot.json` regenerado com `python -m litellm.proxy._lazy_openapi_snapshot`, e os tipos da UI em `schema.d.ts` quando a UI consome a rota. Depois que o sync trouxer `litellm/proxy/route_metadata.py`, toda rota declara também uma `RouteCategory`.

## Quando usar

Em toda rota criada, renomeada ou removida.

## Por que

Faltar um desses lugares quebra o CI (`test-linting` compara o snapshot) ou deixa a rota fora do controle de acesso. No upstream, o teste `test_every_mounted_dataplane_route_declares_its_route_category` falha para rota sem categoria.

## Como verificar

- A rota aparece só nas listas de papel que devem acessá-la.
- O snapshot lazy foi regenerado no mesmo PR.
- O handler valida a entrada (página máxima, intervalo de datas) antes de ir ao banco.
- A rota está em "Rotas" da feature dona no feature map.

## Exemplo

Caso real (PR #28): `/dlp/events` entrou em `_lazy_features.py`, mas o snapshot lazy não foi regenerado no mesmo PR. O check do snapshot pegaria isso.
