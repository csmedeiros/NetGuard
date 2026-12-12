---
name: netguard-literals
description: Acha onde um literal aparece no NetGuard (env var, mensagem de erro, log, rota) e o símbolo que o contém. Use quando a pergunta parte de um texto, não de um nome de função.
---

# Ramo literal: env var, erro, log, rota, chave de dict

O grafo não indexa strings: comece pelo texto.

1. `rg -n --type py -F '<trecho exato>' litellm --glob '!**/tests/**'`. Para mensagens longas use um pedaço sem interpolação (f-strings quebram o literal).
2. Env var: procure todas as formas — `os.getenv("X"`, `os.environ.get("X"`, `os.environ["X"]`, `get_secret("X"` e `get_secret_str("X"`. Uma string `"X"` sozinha pode estar numa constante: siga a constante com grep.
3. Para cada linha achada, descubra o símbolo que a envolve com `file_outline(path)` (pegue o def/método cujo intervalo contém a linha); se for método, responda `Classe.metodo`.
4. Exclua `tests/`, docs e `schema.d.ts`, a não ser que a pergunta peça.

Regras gerais de exploração (codegraph obrigatório, conferir nas duas fontes) estão na skill `netguard-explore`.
