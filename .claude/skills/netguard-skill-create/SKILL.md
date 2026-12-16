---
name: netguard-skill-create
description: Cria ou altera uma skill netguard-* do NetGuard. Toda skill fica em `.claude/skills/<nome>/SKILL.md` dentro do repo NetGuard, nunca em outro repo ou no diretório do usuário. Escreve o SKILL.md no formato das skills existentes e registra a nova skill como rota do roteador `netguard`. Use quando pedirem para criar, adicionar ou ajustar uma skill do NetGuard.
---

# Criar skill do NetGuard

## Regras fixas

- Local único: `.claude/skills/<nome>/SKILL.md` na raiz do repo NetGuard. Nunca em outro repo, em `~/.claude/skills` ou em pasta de plugin. Se o diretório atual não for o NetGuard, pare e reporte.
- Nome em kebab-case com prefixo `netguard-` (ex.: `netguard-perf`). A pasta e o campo `name` são iguais.
- Mudança exige card do Linear no time `CM`, projeto NetGuard, branch com o id em maiúsculas (`CM-123`) e PR. Sem card, crie um antes de editar.

## Passos

1. Resolva o que a skill faz, quando dispara e o limite dela (somente leitura, só planeja, pode editar). Se faltar algo para decidir, faça uma única pergunta.
2. Confira em `.claude/skills/` se já existe skill que cobre a intenção. Se existir, altere aquela em vez de criar outra.
3. Leia uma skill irmã parecida (ex.: `netguard-literals`) e siga o mesmo formato:
   - frontmatter com `name` e `description` (o que faz e quando usar, numa só linha, em português);
   - título `#` curto e passos numerados, objetivos, sem copiar procedimento de outra skill. Se precisar de outra, referencie pelo nome;
   - se a skill explora código, ela depende de `netguard-explore` (codegraph antes de grep).
4. Registre a rota no roteador `.claude/skills/netguard/SKILL.md`, nos três lugares:
   - uma aresta no fluxograma mermaid (`ROUTE -->|intenção| ID[netguard-x]`, e `ID --> EXP` se explora código);
   - uma linha na tabela "Rota principal" com intenção, skill a carregar e limite;
   - um exemplo em "Exemplos de roteamento".
   Atualize também a `description` do roteador se a nova rota sair do escopo descrito ali.
5. Valide: o frontmatter abre e fecha com `---`, o `name` bate com a pasta e a skill aparece na tabela do roteador. `ls .claude/skills` deve mostrar a pasta nova.
6. Commit na branch do card, `git fetch origin` + merge da branch padrão, push e PR. Nunca `--no-verify`.

## Limite

Só cria ou altera arquivos em `.claude/skills/`. Não muda código de produto.
