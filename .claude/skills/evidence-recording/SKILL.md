---
name: evidence-recording
description: Grava em MP4 uma jornada da UI do NetGuard como evidência, com ffmpeg num Xvfb próprio e memória e CPU limitadas. Use para provar o antes e depois de uma mudança na UI, anexar vídeo a PR ou card, ou mostrar o que uma tela oferece hoje.
---

# Gravação de evidência da UI

`scripts/record.mjs` sobe um Xvfb num display livre, grava a tela inteira com ffmpeg `x11grab` e roda a jornada (um script Node com Playwright em modo headed) com `DISPLAY` apontando para ele. ffmpeg e jornada rodam cada um num scope do `systemd-run` com `MemoryMax`, `MemorySwapMax=0` e `CPUQuota`. Sem systemd, cai para `prlimit --as` e `nice -n 15`, e aí não há teto rígido de CPU.

## Pré-requisitos

`Xvfb`, `ffmpeg` e `ffprobe` no PATH. Playwright vem de `tests/e2e/ui/node_modules` (rode `npm ci` lá). Num worktree sem esse diretório, aponte `NETGUARD_E2E_UI_DIR` para o checkout que o tem.

## Procedimento

1. Escreva a jornada. Ela abre o Chromium com `headless: false`, `viewport: null` e `--window-size=${RECORD_WIDTH},${RECORD_HEIGHT}`, faz pausas curtas para o vídeo ser legível e sai com 0 só se a verificação passar. Imprima o que foi observado numa linha JSON.
2. Grave:

   ```bash
   node .claude/skills/evidence-recording/scripts/record.mjs --out /caminho/take.mp4 --journey jornada.mjs
   ```

   Opções: `--memory 512M --cpu 50%` (ffmpeg), `--journey-memory 2G --journey-cpu 100%`, `--width 1920 --height 1080 --fps 15 --threads 2`, `--max-seconds 600`. Argumentos depois de `--` vão para a jornada.
3. Leia a última linha. `ok: true` exige jornada com saída 0 e vídeo com duração. Com `ok: false`, `stopReason` diz se a jornada falhou (`journey_exit`), o ffmpeg morreu (`ffmpeg_exit`) ou estourou o tempo (`max_seconds`).
4. Confira o vídeo antes de usá-lo como prova: extraia o quadro final com `ffmpeg -sseof -1 -i take.mp4 -frames:v 1 fim.png` e olhe.

## Regras

- Segredos só por variável de ambiente. Nunca digite um valor de `.env` em texto visível na tela nem o imprima no JSON.
- A jornada não salva nada em produção. Para provar uma opção de formulário, abra o formulário e feche sem enviar.
- Vídeos ficam fora do git.

## Exemplo

`examples/decision-model-actions.mjs` responde se o guardrail Decision Model oferece a ação ROUTE. Loga como `admin`, abre Guardrails, Add Provider Guardrail, escolhe Decision Model, avança, adiciona uma pergunta e abre o select de ação. Sai com 1 se alguma opção contiver "route".

```bash
NETGUARD_MASTER_KEY="$LITELLM_MASTER_KEY" node .claude/skills/evidence-recording/scripts/record.mjs \
  --out /tmp/dm-actions.mp4 --journey .claude/skills/evidence-recording/examples/decision-model-actions.mjs --max-seconds 120
```

Em 2026-12-13 imprimiu `{"decisionModelActions":["Block","Log only"]}`.
