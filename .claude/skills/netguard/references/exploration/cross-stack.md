# Ramo UI → endpoint → handler Python

1. Na UI, as chamadas HTTP ficam em `src/components/networking.tsx` (e `src/lib/http/`). `codegraph-ui search_symbols` com o verbo da ação (ex.: `block`, `update`) → função `*Call`.
2. Leia a URL montada na função (ex.: `${proxyBaseUrl}/team/${id}/info`); troque os parâmetros por `{...}`.
3. No backend: `rg -n '@router\.(get|post|put|patch|delete)\(' -A2 litellm/proxy | rg '<segmento fixo da rota>'`; a rota declarada pode usar `{key:path}`. O `async def` logo abaixo do decorator é o handler.
4. Responda com a rota **como declarada no backend**, e confirme o handler com `codegraph get_symbol`.
