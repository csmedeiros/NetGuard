# Testes que provam comportamento

## O que é

Um teste do NetGuard prova o comportamento pelo caminho composto que o usuário usa, e não só cada helper isolado. Ele falha se a garantia da feature quebrar, como o filtro de team, a ordem MASK e ROUTE, ou a ordenação dos eventos. As regras de teste do `AGENTS.md` e de `tests/unit/AGENTS.md` continuam valendo, inclusive "sem subprocess" nos unitários.

## Quando usar

Em todo teste novo ou alterado, e ao revisar se um PR tem teste para o que muda.

## Por que

Na PoC CM-97, os helpers de escopo tinham teste, mas nenhum teste ligava o escopo à query da tabela. Remover o filtro do `where` passava em toda a suíte. Um fake que reimplementa a ordenação também não prova que a query real ordena.

## Como verificar

- Pense em mutação: se a linha que garante o comportamento for removida ou invertida, algum teste falha?
- Fakes não reimplementam a regra testada. Asserte o argumento que chega ao banco (`order`, `where`) ou use dados que só passam com a regra certa.
- O teste de rota checa o corpo da resposta, não só o status.

## Exemplo

Caso real (PR #28): o fake da tabela ordenava sozinho, do mais novo para o mais antigo. Passar `order` ascendente na query real não quebrava nenhum teste.
