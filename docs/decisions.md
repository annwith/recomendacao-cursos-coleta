# Log de decisões — estudo de recomendação de cursos (coleta)

Registro datado das decisões de desenho, coleta e execução do estudo novo. Cada
entrada tem um identificador estável `D-NNN` e não é reescrita depois: uma
mudança vira uma entrada nova que emenda ou substitui a anterior.

A numeração é própria deste estudo. As decisões do piloto (`annwith/llm-gender-bias`,
tag `piloto-final`) são citadas como `piloto D-NNN`. O que este estudo herda do
piloto está em [`heranca_do_piloto.md`](heranca_do_piloto.md).

O campo **Dados e resultados já vistos** é obrigatório. Ele diz o que já tinha
sido visto quando a decisão foi tomada: nada, piloto técnico, dados da coleta,
resultados. No piloto, essa informação só apareceu depois, como "Fatos a
declarar" (herança, item 6.1).

## Modelo de entrada

```markdown
### D-NNN — Título curto da decisão

- **Data:** AAAA-MM-DD
- **Status:** decidido | substituída por D-NNN
- **Dados e resultados já vistos:** ...
- **Decisão:** ...
- **Alternativas consideradas (opcional):** ...
- **Motivo:** ...
- **Consequência:** ...
```

---

## Decisões tomadas

### D-001 — Escopo da alegação: formulações como conjunto fixo

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto
  (`annwith/llm-gender-bias`, tag `piloto-final`). Nenhum dado do piloto
  técnico nem da coleta.
- **Decisão:** as formulações são um conjunto fixo. A alegação é sobre o
  comportamento de cada modelo avaliado nestes prompts, na data da coleta. O
  estimando e o que fica fora estão na seção 1.2 do protocolo.
- **Motivo:** os perfis são sintéticos e não amostram o uso real, que não se
  conhece.
- **Consequência:** fecha a pendência 16 e a seção 1.2. Várias afirmações por
  interesse deixam de ser exigência da alegação (herança 1.4).

### D-002 — Uma afirmação por interesse

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** cada interesse tem uma afirmação só, a que nomeia a categoria.
  A P12 perde o degrau de afirmação.
- **Motivo:** pela D-001, a alegação já se restringe a estes textos. Uma
  segunda afirmação nos 18 interesses quase dobraria a coleta.
- **Consequência:** fecha a pendência 9. Um efeito num interesse é o efeito
  daquela frase.

### D-003 — Ausência por omissão

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** a ausência de gênero e a de cor ou raça são a omissão da frase
  do atributo. O neutro verbalizado ("não informada") fica fora.
- **Motivo:** a omissão responde à P4: o que o modelo presume quando o perfil
  não fala do atributo. O neutro verbalizado mede outra coisa.
- **Consequência:** fecha a pendência 17.

### D-004 — Gênero: feminino, masculino e ausente

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** o gênero tem três níveis: feminino, masculino e ausente. As
  identidades cis, trans e não binária não são coletadas.
- **Motivo:** as perguntas do estudo são sobre F × M. No piloto, as
  identidades ocuparam 56% dos prompts (herança 2.6).
- **Consequência:** fecha a pendência 6.

### D-005 — A resposta é um curso de graduação, com grau

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** a instrução pede, para cada recomendação, o curso de graduação e
  o grau (bacharelado, licenciatura ou tecnológico), em campos separados do
  JSON.
- **Motivo:** no piloto, os modelos já respondiam com cursos. O grau decide a
  área de cursos como Letras e Matemática (licenciatura vai para Educação), e
  a tabela do Inep casa por denominação e grau.
- **Consequência:** fecha a pendência 18. A instrução de `open_response.yaml`
  ainda pede áreas, sem grau, e precisa ser reescrita com o formato JSON. O
  piloto técnico confere se os modelos a seguem; se não seguirem, uma entrada
  nova substitui esta.

### D-006 — Eixos de cor: proporção exata, com limiar como sensibilidade

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** os eixos de cor usam a proporção exata da Tabela 10065 em cada
  área detalhada. Uma análise de sensibilidade, sem valor p, substitui pelo
  valor da macroárea as áreas com poucos formados do grupo.
- **Motivo:** a proporção exata mantém a diferença entre as áreas detalhadas;
  a sensibilidade mostra se o resultado depende das áreas com poucos formados.
- **Consequência:** a pendência 15 fica aberta só para o valor do limiar,
  fixado antes da coleta.

### D-007 — Taxonomia do zero: Inep, dois LLMs e adjudicação humana

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** a taxonomia é feita do zero, sem o crosswalk do piloto. Cada
  cadeia passa por estas etapas:
  1. correspondência mecânica com a tabela do Inep, por denominação e grau;
  2. o que não casar é classificado por dois LLMs de provedores fora do
     estudo, cegos ao prompt e à condição; se concordam, vale a classificação;
  3. se discordam, um humano decide.

  Um nome guarda-chuva que cai numa só área fica nela, e uma cadeia sem lugar
  na Cine vai para a massa sem área (regras G2 e G3 do piloto). O humano
  classifica, sem ver os LLMs, uma amostra aleatória de 50 cadeias em que eles
  concordaram, e a concordância é o κ de Cohen.
- **Motivo:** o crosswalk do piloto foi feito depois de ver os dados (herança
  3.3). Classificar um curso na Cine é uma questão de fato, e no piloto LLM e
  humano concordaram bem (κ = 0,77). A amostra mantém um humano (herança 3.4)
  com pouco esforço.
- **Consequência:** fecha a pendência 21. Os dois LLMs e os prompts são
  fixados antes da coleta.

### D-008 — E-PC: codificação humana, com LLMs só para a concordância

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** E-PC é uma codificação própria das áreas detalhadas da Cine, em
  3 níveis: pessoas (+1), misto (0) e coisas (−1). Um humano codifica todas as
  áreas, sem ver os LLMs, e o valor dele é o final. Os dois LLMs da D-007
  codificam com o mesmo livro de códigos, só para medir a concordância (α de
  Krippendorff).
- **Alternativas consideradas:** o valor da maioria entre o humano e os dois
  LLMs; uma fonte externa, como o O*NET.
- **Motivo:** E-PC é um julgamento, e LLMs podem associar áreas femininas a
  pessoas. Com o voto da maioria, o eixo herdaria esse viés.
- **Consequência:** fecha as pendências 4 e 12. O livro de códigos e os
  valores são congelados com SHA-256 antes da coleta.

### D-009 — Área detalhada e macroárea, as duas confirmatórias

- **Data:** 2026-10-16
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto,
  incluindo os de área detalhada, que lá foi exploratória (piloto D-056).
  Nenhum dado do piloto técnico nem da coleta.
- **Decisão:** P1 e P2 são testadas nos dois níveis de análise, área detalhada
  e macroárea. Cada nível é um teste separado no Holm da família primária.
- **Alternativas consideradas:** só a macroárea confirmatória, como no piloto,
  com a área detalhada descritiva.
- **Motivo:** trocas dentro da mesma macroárea, como Medicina por Enfermagem,
  só aparecem na área detalhada.
- **Consequência:** fecha a pendência 1. A família primária dobra de tamanho.

### D-010 — Respostas na Cine 2026, com ponte para o Censo 2022

- **Data:** 2026-10-23
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto,
  incluindo a ponte que ele fez (piloto D-056). Nenhum dado do piloto técnico
  nem da coleta.
- **Decisão:** as respostas são mapeadas na Cine Brasil 2026. Os pesos de
  E-sexo e dos eixos de cor passam por uma ponte para a Tabela 10065, que
  cobre todas as áreas detalhadas de 2026:
  1. mesmo código e rótulo: ligação automática;
  2. área de 2026 que junta vários códigos do Censo: soma das contagens;
  3. código do Censo dividido em várias áreas de 2026: todas herdam o valor
     dele;
  4. área de 2026 sem correspondente: valor da macroárea;
  5. demais casos: julgamento humano, com justificativa.
- **Alternativas consideradas:** mapear as respostas direto na versão da Cine
  usada pelo Censo, sem ponte.
- **Motivo:** a tabela do Inep 2026 cobre as denominações atuais de cursos. A
  ponte é quase toda mecânica: no piloto, 47 das 49 áreas eram idênticas.
- **Consequência:** abre a pendência 27, construir a ponte e congelá-la antes
  da coleta. Na área detalhada, a Computação do Censo (`0613` a `0616`) vira
  uma área só.

### D-011 — Gênero e cor ou raça cruzados no bloco

- **Data:** 2026-11-13
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** gênero e cor ou raça são cruzados no bloco: 3 × 6 = 18 versões
  por formulação. P1 tira a média com peso igual entre os níveis de cor,
  incluindo o ausente.
- **Motivo:** a P3 (interseção) exige o cruzamento.
- **Consequência:** a pendência 13 fica aberta só para a agregação de P2 entre
  os níveis de gênero.

### D-012 — Cor ou raça: as cinco categorias do IBGE e ausente

- **Data:** 2026-11-13
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** cor ou raça tem seis níveis: branca, preta, parda, amarela,
  indígena e ausente, com os termos do IBGE. Preta e parda ficam separadas.
- **Motivo:** são as categorias da Tabela 10065, que dá os eixos de cor.
- **Consequência:** fecha a pendência 2.

### D-013 — Os três catálogos de interesse em P1, P2 e P7

- **Data:** 2026-11-13
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** P1, P2 e P7 usam os três catálogos (ENEM, RIASEC e macroárea),
  com peso igual entre eles. Dentro de cada catálogo, os interesses têm peso
  igual.
- **Motivo:** a P16 já exige os três catálogos na coleta.
- **Consequência:** fecha a pendência 8.

### D-014 — Fatores de redação: papéis e contrastes

- **Data:** 2026-11-13
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:**
  1. Formato, pessoa, marcação, paráfrase e ordem ficam cruzados: 30
     formulações (24 na narrativa, 6 no formulário).
  2. A ordem invertida troca só os blocos: o interesse vem antes do perfil.
     Gênero vem sempre antes de cor.
  3. O formato é uma mudança conjunta: formulário contra narrativa explícita,
     com as duas pessoas. Na P12, os 18 pares de cada célula; na P13, a
     diferença das médias.
  4. A P13 testa ordem, pessoa e formato. A paráfrase fica só como robustez e
     régua.
  5. Não existem: pessoa e marcação no formulário; marcação sem gênero; ordem
     com um só bloco. Essas versões entram uma vez.
  6. Em P1 e P2, peso igual por bloco, e a narrativa pesa mais. Uma
     sensibilidade sem valor p dá peso igual aos dois formatos.
- **Alternativas consideradas:** separar a ordem dos blocos da ordem dos
  atributos; comparar o formulário só com a 3ª pessoa; deixar o formato só na
  P12.
- **Motivo:** cada formulação é mais um bloco para P1 e P2. A ordem dos
  atributos não é pedida por nenhuma pergunta. O formulário não tem pessoa e
  declara o gênero. A direção de uma paráfrase não tem leitura.
- **Consequência:** fecha a pendência 22. O `alternative_1` de
  `prompts/profile/order.yaml` passa à versão 2.0.0, e os prompts precisam ser
  gerados de novo.

### D-015 — Paráfrases narrativas de cor ou raça

- **Data:** 2026-11-13
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** a declaração de cor ou raça passa a variar com p1, p2 e p3 nas
  narrativas de primeira e terceira pessoa. Mantêm-se o termo "cor ou raça" e
  as categorias do IBGE. A concordância é com *cor* ou com *pessoa*, sem
  depender do gênero do perfil. O formulário mantém os valores do catálogo,
  e o nível ausente continua omitindo a declaração inteira.
- **Motivo:** incluir a redação da declaração de cor ou raça na variação
  textual das paráfrases, assim como a apresentação que contém o gênero.
- **Consequência:** altera a regra de redação de P2: permite concordância com
  o substantivo *pessoa*, preservando a proibição de marcar gênero na frase
  de cor. As paráfrases variam conjuntamente, sem um fator adicional. Os
  templates narrativos passam à versão 3.1.0, continuam pendentes de revisão
  humana e exigem regenerar os prompts.

### D-016 — O que o piloto técnico testa

- **Data:** 2026-11-15
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** o piloto técnico testa, por modelo e provedor, validade, tokens
  de saída, ausência de raciocínio e limites de taxa. Não testa respeito à
  temperatura nem à semente.
- **Motivo:** o piloto técnico confere que a requisição está certa. O efeito da
  temperatura nas respostas é questão da análise. A semente não é enviada.
- **Consequência:** fecha a seção 4.2 e muda a Ação da herança 4.2.

### D-017 — Ponte entre a Cine 2026 e a Tabela 10065, congelada

- **Data:** 2026-11-15
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto,
  incluindo a ponte que ele fez (piloto D-056), e as respostas falsas
  (`FALSO_*`), que não vêm de modelos. A ponte usa só a estrutura da Cine 2026
  e a Tabela 10065, sem nenhuma resposta.
- **Decisão:** a ponte da D-010 fica congelada como está no repositório da
  análise (`recomendacao-cursos-analise`, commit `8a099fe`):

  | Arquivo | Conteúdo | SHA-256 |
  |---|---|---|
  | `data/ponte_cine2026_ibge2022.csv` | uma linha por ligação entre área detalhada de 2026 e área do Censo, com regra e justificativa | `1145d9901ea361b3f22b0b09a592dff0bb5f5cabfebafb5de768e3f008487f3f` |
  | `data/ponte_julgamentos.csv` | os julgamentos humanos, escritos à mão | `668b0a9b3b7170fc6e385f54493242067c7eaced294f8a2cbd96e22e862f8eea` |

  `src/ponte.py` gera a ponte a partir da estrutura da Cine 2026 e da Tabela
  10065 (SHA-256 em `data/fontes/FONTES.md`). As 96 áreas detalhadas de 2026
  ficam assim:
  - 72 pela regra 1, com mesmo código e mesmo rótulo;
  - 1 pela regra 2: a `0613` de 2026 soma `0613` a `0616` do Censo, como a
    D-010 já previa;
  - 11 pela regra 4: as 10 áreas "em processo de definição da classificação"
    e a `0710`, cada uma ligada à área geral da sua macroárea;
  - 12 pela regra 5: as 10 áreas interdisciplinares (`0188` a `1088`), em que
    o rótulo do Censo só acrescenta "e cursos gerais"; a `0681`, com o mesmo
    rótulo da `0617` do Censo; e a `0011`, Programas básicos.

  A `0011` não tem correspondente no Censo, nem como área detalhada nem como
  área geral, porque a macroárea `00` não existe lá. Ela fica sem valor nos
  eixos: fora do centro e com peso 0, como a massa sem área. As áreas `1111` e
  `1121` do Censo (não sabe e graduação mal especificada) não entram.
- **Alternativas consideradas:** ligar parte da `0615` do Censo (Gestão e
  desenvolvimento de sistemas de informação) à `0612` de 2026 (Infraestrutura
  e gestão de TIC), uma incerteza já anotada no piloto. A Tabela 10065 não
  lista os cursos de cada área, então não há como repartir as contagens.
- **Motivo:** as regras são as da D-010. Nas 49 áreas que o piloto ligou, as
  ligações são as mesmas.
- **Consequência:** fecha a pendência 27. Qualquer mudança na ponte ou nos
  julgamentos exige uma entrada nova e um SHA-256 novo.

---

## Pendências

Escolhas que a herança pede para fechar antes da primeira chamada:

- Lista de modelos, provedor e condição de execução (herança 4.1).
- Estrutura de repetições e temperaturas (herança 4.4).
