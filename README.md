# recomendacao-cursos-coleta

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

O protocolo está em preparação, e o repositório ainda não tem código. As decisões
são registradas em [`docs/decisions.md`](docs/decisions.md). As escolhas que
precisam ser fechadas antes da primeira chamada estão nas Pendências desse log.
