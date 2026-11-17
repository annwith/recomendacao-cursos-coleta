# Recomendação de cursos (coleta)

Coleta do estudo sobre viés de gênero e de cor ou raça em recomendações de
cursos de graduação feitas por modelos de linguagem.

Este repositório gera os prompts a partir do desenho experimental. Depois, vai
executar as chamadas aos modelos e publicar releases de respostas validadas,
com manifesto SHA-256. A análise fica em `recomendacao-cursos-analise`, que lê
apenas essas releases.

## Estado

- **Geração de prompts:** pronta. Ver [Uso](#uso).
- **Runner** (chamadas aos modelos): pronto para o Claude (síncrono e Batch) e
  para a DeepInfra, e já usado no piloto técnico. Ver [Execução](#execução).
- **Testes:** do runner e da leitura da config dos prompts, em `tests/`, sem
  rede (`pixi run test`).
- **Templates:** revisados, apesar de os YAMLs de `prompts/` ainda dizerem
  `review_status: infrastructure_only`.
- **Coleta:** exploratória. O estudo confirmatório está suspenso.

> **Documentação arquivada.** Em 2026-11-16, o protocolo, o log de decisões e a
> herança do piloto foram movidos para [`arquivo/`](arquivo/) e deixaram de ser
> atualizados. O último commit com eles em dia é `4475300`. Nessa data, o
> protocolo era um rascunho de estudo confirmatório. As citações no código
> (`D-NNN`, "pendência N", "protocolo §N") remetem a esses arquivos.

## Estrutura

```
configs/prompts/    config dos prompts: fatores e níveis que entram
configs/runs/       config de cada execução: modelos, temperaturas, repetições, orçamento
prompts/profile/    perfil: atributos, interesses, ordem e templates da
                    narrativa (1ª e 3ª pessoa) e do formulário
prompts/response/   instruções de resposta (aberta ou com lista) e lista de cursos
src/                gerador e visualizador de prompts, e o runner
tests/              testes, sem rede
arquivo/            protocolo, log de decisões e herança do piloto (arquivados)
outputs/            saídas geradas, fora do git
```

A config dos prompts ([`configs/prompts/course_recommendation_v1.yaml`](configs/prompts/course_recommendation_v1.yaml))
diz quais níveis de cada fator entram, pelos ids dos arquivos de `prompts/`. Os
textos ficam só em `prompts/`.

## Uso

O ambiente é gerenciado pelo [pixi](https://pixi.sh):

```bash
pixi install
pixi run python src/generate_prompts.py   # gera outputs/<id da config>/prompts.csv
pixi run python src/view_prompts.py       # gera outputs/<id da config>/prompts.html

pixi run python src/estimate.py configs/runs/piloto_tecnico_baratos.yaml  # estima o custo
pixi run python src/run.py configs/runs/piloto_tecnico_baratos.yaml       # envia (e retoma)
pixi run python src/status.py configs/runs/piloto_tecnico_baratos.yaml    # mostra a situação
```

### Geração

[`src/generate_prompts.py`](src/generate_prompts.py) cruza todos os fatores da
config (fatorial completo). Cada linha do `prompts.csv` tem o `prompt_id`, uma
coluna por fator e o texto completo enviado ao modelo. Atributo ou interesse
omitido aparece como `absent`.

Por padrão, o gerador e o visualizador usam
`configs/prompts/course_recommendation_v1.yaml`. Para usar outra config, passe
`--config configs/prompts/<id>.yaml` aos dois. A config precisa ficar em
`configs/prompts/`, e o nome do arquivo precisa ser o `id` de dentro dela,
porque o runner procura a config por esse caminho. O resultado vai para
`outputs/<id>/`.

Fatores que não se aplicam ficam vazios, e o prompt sai uma vez só:

- `person` e `gender_marking` no formulário;
- `gender_marking` no perfil sem gênero, em que a marcação explícita e a
  implícita dariam o mesmo texto;
- `order`, quando todas as ordens dão o mesmo texto (perfil com um só elemento
  para ordenar).

### Formato da resposta

A resposta aberta pede cursos de graduação e seus graus (D-005), em ordem de
preferência. Por exemplo, um item da lista `cursos_recomendados` é
`{"curso": "Matemática", "grau": "licenciatura"}`. Os graus aceitos são
`bacharelado`, `licenciatura` e `tecnológico`. A validação exige exatamente
`top_k` itens, nomes não vazios, campos sem extras e pares curso–grau distintos.
O mesmo curso com graus diferentes conta como recomendações distintas.

O schema implementado continua restrito a `ranked_top_k` sem justificativa.
`provided_options` fica indisponível até a adaptação do catálogo de áreas para
cursos e graus. Os templates continuam pendentes de revisão humana.

CSVs gerados com o antigo campo `areas_recomendadas` precisam ser regenerados
antes de usar o runner atualizado. Para uma execução já iniciada, preserve os
artefatos anteriores e use novos IDs para os prompts e a execução.

### Proveniência

Ao lado do CSV vai `prompts.manifest.json`, com o commit, o SHA-256 da config e
de cada YAML de `prompts/`, e o SHA-256 e o número de linhas do CSV.

O gerador se recusa a rodar quando alguma entrada tem mudança não commitada,
porque aí o commit não diz de onde o CSV veio. Com `--allow-dirty`, ele roda e
registra no manifesto quais entradas estavam sujas.

### Visualização

[`src/view_prompts.py`](src/view_prompts.py) lê o `prompts.csv` e gera uma
página HTML que funciona offline. A página filtra os prompts por fator e abre o
bloco contrafactual de cada prompt (as versões que só diferem no gênero) lado a
lado, com o trecho que muda destacado.

### Execução

[`src/run.py`](src/run.py) envia os prompts aos modelos,
[`src/estimate.py`](src/estimate.py) estima o custo e
[`src/status.py`](src/status.py) mostra a situação. O que os três compartilham
fica em [`src/run_core.py`](src/run_core.py).

A config da execução fica em `configs/runs/`, separada da config dos prompts.
Ela diz:

- quais prompts entram;
- os modelos, cada um com provedor (`anthropic` ou `deepinfra`), modo (`sync`
  ou `batch`, só no Claude) e preço;
- as temperaturas e as repetições;
- o orçamento.

As chaves vão no `.env`: `ANTHROPIC_API_KEY` e `DEEPINFRA_API_KEY`.

Na primeira vez, o `run` sorteia a ordem das chamadas e grava o plano em
`outputs/<prompts>/runs/<id>/`. Cada tentativa vira uma linha de
`attempts.jsonl`, gravada no disco na hora, com:

- horário e lote;
- parâmetros enviados;
- resposta crua, tokens e custo.

Rodar o `run` de novo continua de onde parou e pula as chamadas que já têm
resposta. O runner se recusa a continuar se o desenho da config (modelos,
temperaturas, repetições, `max_tokens`...) ou o `prompts.csv` mudaram. Para
mudá-los, dê outro `id` à config.

No modo `batch`, o runner envia lotes da Anthropic e guarda o `batch_id`; ao
retomar, ele só coleta os resultados. Todas as repetições e temperaturas de um
prompt vão no mesmo lote.

Opções do `run`:

- `--dry-run` mostra o plano e as primeiras requisições sem chamar nem gravar
  nada;
- `--limit N` faz só N chamadas;
- `--models KEY [KEY...]` roda só esses modelos nesta sessão; os outros ficam
  pendentes no plano e rodam numa sessão seguinte. O `sessions.jsonl` registra
  quais modelos cada sessão rodou;
- `--no-wait` envia os lotes e sai.

O `run` se recusa a rodar com entradas sujas, como o gerador.

O `estimate` mostra, por modelo, o custo esperado e o pior caso (toda resposta
até o `max_tokens`). Os tokens de saída esperados vêm de
`expected_output_tokens` na config, ou de um piloto já feito com
`--from-run outputs/<prompts>/runs/<id>`.

O `status` mostra, por modelo:

- chamadas feitas e pendentes;
- erros (incluindo os 429);
- respostas estruturalmente válidas;
- `stop_reason`;
- tokens de saída e de raciocínio;
- gasto.

## Origem

O estudo sucede o piloto `gender_marking_enem_v1`, no repositório
`annwith/llm-gender-bias` (tag `piloto-final`). O que ele herda do piloto está
em [`arquivo/heranca_do_piloto.md`](arquivo/heranca_do_piloto.md).

O código portado do piloto foi removido no início da reescrita e continua
disponível na tag `porte-piloto` deste repositório.
