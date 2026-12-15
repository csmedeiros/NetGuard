# Feature map

## O que é

`.github/netguard/FEATURE_MAP.md` é a fonte de verdade das features que o NetGuard acrescenta ao LiteLLM. Cada feature lista seus caminhos próprios, os arquivos do upstream que ela toca, rotas, dados e testes. O mapa muda no mesmo PR que cria, altera ou remove uma feature.

## Quando usar

Em todo PR que muda código de uma feature, cria arquivo novo ou mexe num arquivo do upstream.

## Por que

O sync com o upstream usa o mapa para saber quais features revalidar quando um merge toca um arquivo. Um mapa desatualizado esconde exatamente o ponto em que o merge pode quebrar o NetGuard.

## Como verificar

- O check `feature-map` passa sem label. Use `no-feature-change` só quando cada feature continua exatamente como o mapa descreve, e `upstream-sync` só em merge do upstream.
- O texto da feature ("O quê", "Regra para quem muda") continua verdadeiro depois da mudança, e não só os caminhos.

## Exemplo

Caso real (revisão do PR #39): o mapa dizia que a DLP grava eventos de máscara e que a tendência era por hora. O código só tem ações `block` e `route`, e a tendência é diária. Os caminhos estavam certos e o texto, errado.
