# Privacidade da DLP

## O que é

A DLP do NetGuard existe para que dado sensível não vaze. O prompt bruto nunca é persistido, logado nem enviado a outro provedor. MASK sempre acontece antes de ROUTE, então o provedor de destino só recebe a cópia mascarada. Todo evento gravado em `LiteLLM_DLPEventLogs` tem hora, ação (`block` ou `route`), regra, team e só o prompt mascarado.

## Quando usar

Em mudança em guardrail, content filter, `litellm/integrations/custom_guardrail.py` (`rerouting_after`), `unified_guardrail.py`, `dlp_event_log.py`, ou em qualquer log, span ou resposta que carregue texto do usuário.

## Por que

Um vazamento do prompt bruto num log, num span de OTEL ou numa linha de evento anula a feature. Rotear antes de mascarar manda o dado sensível justamente ao provedor que deveria recebê-lo limpo.

## Como verificar

- Nenhum log, span, exceção ou coluna recebe o texto antes da máscara.
- O reroute acontece depois que o handler escreveu o texto mascarado de volta na requisição.
- O caminho `during_call` e o caminho sem `session_id` passam pela mesma ordem.
- Todo evento gravado preenche ação, regra e team, e a ação é `block` ou `route`.
- Existe teste que falha se a ordem MASK e ROUTE se inverter.

## Exemplo

Caso simulado: um PR adiciona `verbose_proxy_logger.debug(f"blocked: {messages}")` no content filter. O log grava o prompt bruto. A correção é logar só a regra e a ação, ou o texto já mascarado.
