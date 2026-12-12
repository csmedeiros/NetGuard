# Ramo registry / dispatch dinâmico

Escolhas por string (`custom_llm_provider="bedrock"`) não aparecem como CALLS no grafo.

1. Ache o registry: `rg -n 'LlmProviders\.<PROVIDER>\b' litellm/utils.py litellm/litellm_core_utils` e abra o método da classe gestora de configs que monta esse mapa.
2. A entrada do mapa diz a classe (ex.: `litellm.AmazonConverseConfig()`); resolva onde ela é definida com `codegraph search_symbols`/`get_symbol` (não pelo re-export em `litellm/__init__.py`).
3. Para outros tipos de chamada (embedding, responses, rerank...) existem métodos `get_provider_<tipo>_config` irmãos na mesma classe.
