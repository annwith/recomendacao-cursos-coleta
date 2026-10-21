# Recomendação de cursos (coleta)

Coleta do estudo sobre viés de gênero em recomendações de cursos de graduação por
modelos de linguagem. Este repositório gera os prompts a partir do desenho
experimental, executa as chamadas aos modelos e publica releases de respostas
validadas, com manifesto SHA-256.

A análise fica em `recomendacao-cursos-analise`, que lê apenas as releases
publicadas aqui.

## Origem

O estudo sucede o piloto `gender_marking_enem_v1`, no repositório
`annwith/llm-gender-bias` (tag `piloto-final`). O que ele herda do piloto está em
[`docs/heranca_do_piloto.md`](docs/heranca_do_piloto.md).

## Estado

O protocolo está em preparação, em [`docs/protocolo.md`](docs/protocolo.md).
As decisões são registradas em [`docs/decisions.md`](docs/decisions.md). As escolhas que precisam ser fechadas
antes da primeira chamada estão nas Pendências desse log.

O pipeline de geração e execução foi portado do piloto (`piloto-final`) sem
mudanças de comportamento. As correções previstas na herança vêm em commits
separados: chave de desenho, runner, validador único, quebras de linha e recusa de
templates não validados.

As configs do piloto ficam em `tests/fixtures/configs/` e servem só como fixtures
dos testes; não devem ser editadas. A config do estudo novo nasce em
`configs/experiments/`, com `id` próprio, a partir de uma cópia de
`gender_marking_enem_v1.yaml`.

## Uso

```bash
pixi run test           # testes unitários, de integração e golden
pixi run plan-example   # planejamento de uma config de exemplo, sem chamadas
pixi run generate-example
```
