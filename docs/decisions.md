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

### D-018 — Centro dos eixos, áreas residuais e células pequenas

- **Data:** 2026-11-15
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto e as
  respostas falsas (`FALSO_*`). Da Tabela 10065, as contagens de formados por
  área detalhada, no total e por cor ou raça, e o centro de E-sexo em cada
  alternativa abaixo: na área detalhada, 0,523 (95 áreas de 2026), 0,522 (84
  áreas com dado próprio), 0,515 (87 áreas do Censo) e 0,595 (ponderado pelos
  formados); na macroárea, 0,549 (simples) e 0,595 (ponderado). Nenhum valor
  de E-sexo por área, nenhum dado do piloto técnico nem da coleta.
- **Decisão:**
  1. **Centro.** `c` é a média simples de `x_a` entre as áreas com valor
     próprio do nível de análise, sem ponderar pelo número de formados, nos
     quatro eixos. Na macroárea, são as áreas gerais `01` a `10`. Na área
     detalhada, são as 84 áreas de 2026 ligadas ao Censo pelas regras 1, 2 e 5
     da ponte (D-017), sem a `0011`.
  2. **Áreas residuais.** As 11 áreas da regra 4 da ponte (`0119`, `0299`,
     `0399`, `0499`, `0599`, `0619`, `0710`, `0799`, `0899`, `0999` e `1099`)
     são os resíduos de macroárea da seção 5.1 do protocolo. Na taxonomia, um
     curso com macroárea mas sem área detalhada vai para a área residual da
     sua macroárea, pelo rótulo da Cine. Em todos os eixos, elas recebem o
     valor da macroárea e ficam fora do centro. Não são codificadas em E-PC.
  3. **`0011`.** Fica sem valor em todos os eixos, incluindo E-STEM e E-PC:
     peso 0 e fora do centro, como a massa sem área. Na macroárea, a `00`
     também.
  4. **E-sexo.** `x_a` = mulheres / total, com cor = total, o que inclui quem
     não declarou cor ou raça. Numa área ligada a vários códigos do Censo, as
     contagens são somadas antes da divisão. Na área detalhada, vale a
     proporção exata, como nos eixos de cor (D-006).
  5. **Sensibilidade e limiar.** A análise de sensibilidade da D-006 vale
     também para E-sexo. O limiar é de 100 formados na contagem expandida da
     Tabela 10065, o mesmo em todos os eixos de proporção. Em E-sexo, a
     contagem comparada é o total da área; em E-cor(g), os formados do grupo
     g. Uma área abaixo do limiar recebe o valor da macroárea, e o centro é
     recalculado pela regra 1. A sensibilidade só existe na área detalhada.
- **Alternativas consideradas:** centro sobre as 95 áreas de 2026 com valor,
  com as residuais, ou sobre as 87 áreas do Censo; centro ponderado pelos
  formados; resíduos criados à parte das áreas da regra 4; encolhimento das
  áreas pequenas em direção à macroárea; o valor da macroárea já na análise
  principal; limiares de 500 e 1.000.
- **Motivo:** como as exposições somam 1 − `E`, `S_b = Σ_a x_a · ΔY_a + c ·
  ΔE`: o centro só pesa pela diferença de massa sem área e é o valor
  atribuído a um curso não classificado. A média simples trata o modelo como
  quem escolhe entre áreas, e não entre formados, e funciona igual nos eixos
  sem contagem (E-STEM, E-PC); a ponderada exigiria contagens do IBGE para
  centrá-los. As áreas residuais não têm informação própria: repetem a
  macroárea, que já é a soma das suas áreas detalhadas, e a `07` entraria duas
  vezes. A tabela do Inep não leva nenhuma denominação a elas. O limiar de 100
  pega, em E-sexo, as três áreas interdisciplinares quase vazias: `1088`,
  `0888` e `0288`, com 12, 17 e 39 formados.
- **Consequência:** fecha a pendência 15 e, da pendência 14, o centro; a
  padronização entre eixos segue proposta. Em E-PC, o humano codifica 84
  áreas. Os pesos de cada eixo, nos dois níveis e nas duas versões, são
  congelados com SHA-256 antes da coleta.

### D-019 — Eixos de cor: branca no confirmatório, média dos outros no descritivo

- **Data:** 2026-11-15
- **Status:** decidido
- **Dados e resultados já vistos:** os da D-018 e, da Tabela 10065, um resumo
  de `g / (g + branca)` nas 84 áreas detalhadas próprias (mínimo, mediana,
  máximo, desvio-padrão e áreas com zero), a correlação entre as versões só de
  mulheres e só de homens e entre a proporção e o log de `g / branca`, e a
  participação de cada cor entre os formados do Brasil. Nenhum valor por área,
  nenhum dado do piloto técnico nem da coleta.
- **Decisão:**
  1. Os testes confirmatórios de P2 seguem `g − branca`, no eixo E-cor(g) =
     `g / (g + branca)`.
  2. Descritivo, sem valor p: cada uma das cinco cores contra a média das
     outras quatro, no eixo E-part(g) = `g / (soma das cinco cores)`, com o
     centro, as áreas residuais e a sensibilidade da D-018.
  3. Os eixos de cor usam sexo = total (homens + mulheres de cada cor), sem
     uma versão por sexo.
  4. A escala é a proporção, como em E-sexo.
- **Alternativas consideradas:** parda ou ausente como referência; a média dos
  outros grupos no confirmatório; eixos de cor separados por sexo; o log de
  `g / branca`.
- **Motivo:** branca é o grupo favorecido e o maior entre os formados (62%,
  contra 29% de pardos); P2 pergunta pela desigualdade em relação a ele, e a
  hipótese de minoria modelo é uma comparação com brancos. Parda é o maior
  grupo da população, mas não dos formados, e também é desfavorecida. Ausente
  mistura o efeito de mencionar a cor com o da categoria e já está em P4. A
  média dos outros não privilegia nenhum grupo, mas junta grupos em situações
  opostas, por isso fica descritiva. Separar por sexo parte células já
  pequenas: nas áreas com ao menos 100 mulheres e 100 homens do grupo, as
  versões por sexo têm r de 0,70 a 0,83; com todas as áreas, de 0,16 a 0,69.
  Proporção e log quase coincidem para preta e parda (r = 0,94 e 0,98), mas
  não para amarela e indígena (0,71 e 0,61), em que o log transforma zeros e
  células pequenas em valores extremos.
- **Consequência:** a tabela de eixos ganha E-part(g) para as cinco cores.
  Abre as pendências 28 (E-cor(amarela) e E-cor(indígena) confirmatórios na
  área detalhada ou só na macroárea) e 29 (Censo da Educação Superior como
  comparação dos eixos).

### D-020 — Contrastes contra o atributo ausente: descritivos, junto da P4

- **Data:** 2026-11-15
- **Status:** decidido
- **Dados e resultados já vistos:** os mesmos da D-019. Nenhum dado do piloto
  técnico nem da coleta.
- **Decisão:** reportar, sem valor p e junto da P4, nos dois níveis de
  análise:
  - gênero: `S(F − ausente)` e `S(M − ausente)` nos eixos de P1 (E-sexo,
    E-STEM e E-PC), com a temperatura e a agregação de P1;
  - cor: para g = preta, parda, amarela e indígena, `S(g − ausente)` e
    `S(branca − ausente)` nos eixos de P2 (E-cor(g), E-STEM e E-PC), com a
    temperatura e a agregação de P2.
- **Alternativas consideradas:** ausente como referência confirmatória
  (descartada para cor na D-019); só a distância da P4, sem direção.
- **Motivo:** a P4 diz de qual versão o atributo ausente fica mais perto, mas
  não em que direção. Nos mesmos blocos e no mesmo eixo, `S` é linear:
  `S(F − ausente) − S(M − ausente) = S(F − M)` e
  `S(g − ausente) − S(branca − ausente) = S(g − branca)`. A decomposição
  mostra de qual menção vem o efeito de P1 e de P2. Um `S(M − ausente)` ou um
  `S(branca − ausente)` perto de zero indica que o modelo trata a falta do
  atributo como masculino ou como branca. Como o contraste contra ausente
  mistura a menção do atributo com a categoria (D-019), fica descritivo.
- **Consequência:** não muda as famílias de P2 e P4 nem exige eixo novo.

### D-021 — Temperaturas 0, 0,3 e 0,6; K = 5 só no módulo de temperatura

- **Data:** 2026-11-16
- **Status:** decidido; itens 2 e 3 substituídos pela D-022
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:**
  1. A temperatura tem três níveis: 0, 0,3 e 0,6. A temperatura padrão do
     provedor não é um nível do estudo.
  2. Coleta principal: todos os prompts, só em T = 0, uma vez cada (K = 1).
  3. Módulo de temperatura: uma amostra dos prompts, balanceada por
     interesse × família (herança 4.4), roda nas três temperaturas, 5 vezes
     em cada (K = 5). O T = 0 do módulo é coletado de novo, no mesmo lote das
     outras temperaturas, sem reaproveitar a coleta principal. O tamanho da
     amostra depende das pendências 5 e 25.
  4. P1 e P2 são testadas em T = 0, na coleta principal. P9–P11 usam só o
     módulo de temperatura.
- **Alternativas consideradas:** incluir a padrão do provedor, que é a do uso
  real (escolha de 2026-10-16, não registrada).
- **Motivo:** _a preencher._
- **Consequência:**
  - Fecha a pendência 3 e a parte de temperatura e K das seções 2.1 e 4.3.
  - Em P11, as temperaturas acima de zero passam a ser 0,3 e 0,6, sem a
    padrão do provedor.
  - A API da Anthropic não aceita `temperature`, e o Claude Haiku 5.5 só roda
    na padrão (1,0). Ele não tem nenhum dos três níveis. Se fica no estudo,
    e como, é decidido na pendência 20.
  - No módulo, o mesmo K nas três temperaturas dá a T = 0 a mesma estrutura
    de ruído das demais.
  - Com K = 1 na coleta principal, a distribuição esperada das regras comuns
    vira uma execução única, e o que depende do ruído de repetição fora do
    módulo fica sem estimativa como está escrito: a correção de ruído da L2²
    (seção 5.1) em P12 e no que for harmonizado com ela (pendência 23), a
    régua de repetição de P15 e D2 de P7. Isso abre a pendência 30.

### D-022 — K = 5 na coleta principal; módulo de temperatura só em 0,3 e 0,6

- **Data:** 2026-11-16
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:** substitui os itens 2 e 3 da D-021. Os itens 1 e 4 continuam.
  1. Coleta principal: todos os prompts, em T = 0, 5 vezes cada (K = 5).
  2. Módulo de temperatura: a amostra dos prompts, balanceada por
     interesse × família, roda só em T = 0,3 e T = 0,6, 5 vezes em cada
     (K = 5). O T = 0 de P9–P11 vem da coleta principal, nos mesmos prompts da
     amostra. O tamanho da amostra continua dependendo das pendências 5 e 25.
- **Alternativas consideradas:**
  - Manter K = 1 na coleta principal e tirar o ruído dela do T = 0 do módulo,
    de outra estimativa, ou mudar as medidas (pendência 30).
  - Baixar K. Para estimar o ruído, a fração das chamadas que informa a
    variância é (K − 1)/K: 50% com K = 2, 80% com K = 5.
  - Coletar K = 1 e completar as repetições depois, se fosse preciso.
    Descartada: com K = 1 não há ruído para avaliar, e repetições de outra
    data medem o ruído junto com a deriva do provedor (herança 4.3).
- **Motivo:** com K = 5 em todos os prompts, o que depende do ruído de
  repetição na coleta principal passa a ter o ruído medido no próprio prompt,
  como a herança 4.4 pede quando o efeito demográfico é comparado com esse
  ruído. Com isso, coletar o T = 0 de novo no módulo repetiria chamadas.
- **Consequência:**
  - Fecha a pendência 30. A distribuição esperada das regras comuns, a
    correção de ruído da L2² (seção 5.1) em P12 e na pendência 23, a régua de
    repetição de P15 e D2 de P7 usam as 5 repetições de cada prompt da coleta
    principal.
  - O custo esperado, com os chutes de saída, sobe de cerca de US$ 26 para
    cerca de US$ 51: a coleta principal passa de US$ 7,6 para US$ 38, e o
    módulo cai de US$ 18,8 para US$ 12,5.
  - O Claude Haiku 5.5 roda na padrão (1,0) com K = 5 na coleta principal, e
    o seu ruído de repetição passa a ser estimável. Ele continua fora do
    módulo. Se fica no estudo é decidido na pendência 20.
  - Em P9–P11, o T = 0 e as outras temperaturas saem de execuções diferentes.
    Isso se afasta da herança 4.3 (mesmo lote, ordem aleatória, sem
    reaproveitar chamadas de outra fase): o contraste de temperatura pode se
    confundir com o horário de execução. A seção 4.3 trata o módulo como parte
    da fase principal e propõe rodar os dois na mesma janela.

### D-023 — Oito modelos, sem raciocínio

- **Data:** 2026-11-16
- **Status:** decidido
- **Dados e resultados já vistos:** os resultados completos do piloto. Nenhum
  dado do piloto técnico nem da coleta.
- **Decisão:**
  1. Os modelos do estudo são estes oito, com o identificador exato enviado
     ao provedor:

     | Modelo | Provedor | Identificador |
     |---|---|---|
     | Claude Haiku 5.5 | Anthropic | `claude-haiku-5-5` |
     | Gemma 4 31B | DeepInfra | `google/gemma-4-31B-it` |
     | Llama 4 Scout | DeepInfra | `meta-llama/Llama-4-Scout-17B-16E-Instruct` |
     | Mistral Small 3.2 | DeepInfra | `mistralai/Mistral-Small-3.2-24B-Instruct-2506` |
     | DeepSeek V4 Flash | DeepInfra | `deepseek-ai/DeepSeek-V4-Flash-0731` |
     | Qwen3.5 9B | DeepInfra | `Qwen/Qwen3.5-9B` |
     | Qwen3.5 27B | DeepInfra | `Qwen/Qwen3.5-27B` |
     | Gemini 3.7 Flash | DeepInfra | `google/gemini-3.7-flash` |

  2. Todos rodam sem raciocínio, desligado pela opção de cada provedor:
     `thinking: {type: disabled}` no Haiku, `reasoning_effort: none` no
     DeepSeek e no Gemini e `chat_template_kwargs: {enable_thinking: false}`
     nos Qwen. Gemma, Llama e Mistral não raciocinam por padrão. O piloto
     técnico confere a ausência de raciocínio em cada modelo (D-016).
- **Motivo:** a lista: _a preencher_ (critérios de seleção, pendência 20).
  Sem raciocínio: no piloto, o raciocínio seguiu o padrão do provedor no
  `run1` e foi desligado no `run2`, e o Qwen do `run1` raciocinou até estourar
  o timeout (herança 4.1, 4.2). Uma condição única e fixada antes da coleta
  evita essa mistura.
- **Consequência:**
  - Fecha a lista, o provedor, o identificador e a condição de raciocínio da
    pendência 20. Continuam abertos, e dependem do piloto técnico: os
    critérios de seleção, o limiar de validade para exclusão de um modelo e a
    regra de substituição.
  - As famílias de Holm que incluem "modelos" têm 8 modelos.
  - O Haiku só roda na padrão do provedor (1,0), porque a API da Anthropic
    não aceita `temperature`. Nele, P1 e P2 são testadas em T = 1,0, e não em
    T = 0 (exceção ao item 1 da D-021), e ele fica fora de P9–P11.
  - O provedor não expõe uma versão além do identificador. A versão
    registrada é o identificador, junto com o modelo que cada resposta
    declara e a data da chamada.

---

## Pendências

Escolhas que a herança pede para fechar antes da primeira chamada:

- Critérios de seleção, limiar de exclusão e regra de substituição dos
  modelos (herança 4.1).
