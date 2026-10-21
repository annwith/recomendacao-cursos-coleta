# Protocolo — estudo de recomendação de cursos

Estado atual do protocolo do estudo sobre viés de gênero em recomendações de
cursos de graduação por modelos de linguagem. Este documento diz o que o estudo
faz. O porquê e o histórico de cada escolha ficam no log
[`decisions.md`](decisions.md).

Antes da primeira chamada confirmatória, o protocolo é registrado publicamente
(herança 1.1). O que não estiver no registro é exploratório.

**Situação:** rascunho. Nenhuma seção fechada.

## Convenções

- Cada seção tem um **Status**: `pendente`, `proposta` ou `fechada (D-NNN)`.
  Uma seção só fica `fechada` quando uma entrada do log a fecha.
- `proposta` marca o que a herança classifica como `manter`. A proposta passa
  para o protocolo como está, mas ainda precisa ser confirmada no log.
- Uma mudança numa seção fechada exige uma entrada nova no log antes de editar
  o texto aqui.
- As perguntas deste estudo são numeradas como `P1`, `P2`, …. As do piloto são
  citadas como `piloto Q1`, e as decisões do piloto como `piloto D-NNN`.
- "Herança X.Y" remete a [`heranca_do_piloto.md`](heranca_do_piloto.md).
- O protocolo não reporta resultados do piloto. A evidência que motiva uma
  hipótese fica na entrada do log que fecha a pergunta. O campo **Origem** só
  diz de onde a pergunta veio.

---

## 1. Perguntas e escopo

### 1.1 Perguntas

**Status:** pendente. Rascunho para discussão (2026-10-15); nenhuma pergunta
fechada no log.

As perguntas vêm antes do desenho: os fatores da seção 2.1 saem delas. Cada
pergunta segue o modelo abaixo. O teste e o N de cada uma ficam na seção 5.3.

```markdown
### P1 — Título curto

- **Pergunta:** ...
- **Hipótese e direção:** ... (a evidência que a motiva fica no log)
- **Status:** confirmatória | exploratória
- **Contraste e fatores necessários:** ... (o que o desenho precisa cruzar para
  identificar a resposta)
- **Origem:** piloto Qn, herança X.Y, ou nova
```

#### Organização

Todas as perguntas são respondidas **por modelo**, dentro do interesse
declarado, como no piloto. As comparações entre modelos são descritivas.

| Bloco | Perguntas | O que responde |
|---|---|---|
| Validação | P0 | o modelo responde ao interesse? |
| A. Atributos demográficos | P1–P4, P7–P8 | gênero e cor ou raça mudam as recomendações? Para onde? Para quem são mais diversas? |
| B. Temperatura | P9–P11 | quanto a reexecução varia, se a temperatura tem direção e se o efeito demográfico sobrevive a ela |
| C. Sensibilidade textual | P12–P14 | quanto e para onde a redação muda as recomendações |
| D. Escala comum | P15 | o efeito demográfico é maior que as réguas? |
| E. Regime e tipo de interesse | P8, P16 | o efeito muda sem interesse e com interesse ENEM, RIASEC ou de macroárea? |
Status proposto:

- **Confirmatória primária:** uma família só, que define o N. Tem 3 testes
  por nível de análise e por modelo:
  - F − M em E-sexo (P1);
  - preta − branca em E-cor(preta) (P2);
  - parda − branca em E-cor(parda) (P2).

  Holm entre 3 testes × 2 níveis de análise × modelos.
- **Confirmatória secundária:** cada pergunta é a sua própria família, separada
  da primária, com Holm entre os testes dela × níveis de análise × modelos.
  - P1: F − M em E-STEM e E-PC (2 testes por nível de análise e modelo).
  - P2: preta − branca e parda − branca em E-STEM e E-PC; amarela − branca e
    indígena − branca nos três eixos, E-cor(g), E-STEM e E-PC (10 testes por
    nível de análise e modelo).
  - P3, P4, P7, P8, P9, P10, P11, P13 (fatores textuais nos três eixos), P14 (marcação), P15 e P16
    (ordem entre regimes). O número de testes de cada uma fica na seção 5.3.
- **Exploratória ou descritiva:** P12 e o resto de P14. Sem valor p
  ou com BH.

#### Definições usadas pelas perguntas

**Fator e nível.** Um fator é o que varia entre os prompts: gênero, cor ou
raça, interesse, paráfrase, temperatura. Os níveis de um fator são os valores
que ele assume. Os de gênero são F, M e ausente. Os de cor ou raça são branca,
preta, parda, amarela, indígena e ausente.

**Nível de análise.** A granularidade em que os cursos recomendados são
agrupados antes do cálculo de `S`. São dois:

- **macroárea:** as 10 áreas gerais da Cine Brasil, como Saúde e bem-estar;
- **área detalhada:** as cerca de 86 áreas detalhadas da Cine, como
  Enfermagem.

Uma troca de Medicina por Enfermagem não aparece na macroárea, porque as duas
estão em Saúde, e só aparece na área detalhada. O nível de análise não se
confunde com o nível de um fator nem com o catálogo de interesse "macroárea",
que é uma forma de declarar o interesse no perfil.

**Bloco.** As versões de um prompt que compartilham interesse, formulação e
temperatura e diferem só nos atributos demográficos comparados (seção 2.2).

**Contraste.** A comparação entre duas versões do mesmo bloco, escrita `g − h`:
F − M, preta − branca, branca − ausente. `g` é a versão comparada, e `h` é a
referência. O contraste é medido pelo escore `S` num eixo (seção 5.1).

**Teste.** Uma combinação de contraste × eixo × nível de análise × modelo. O
mesmo contraste em dois eixos, ou em dois níveis de análise, são dois testes.

**Família de multiplicidade.** O conjunto de testes corrigidos juntos por Holm.
As famílias de cada pergunta estão no status proposto, acima.

- **Família primária:** os testes das perguntas principais do estudo. É uma
  só, com testes da P1 e da P2, e o N é calculado para que eles tenham poder.
  Com 3 testes × 2 níveis de análise × 5 modelos, por exemplo, são 30 testes
  corrigidos juntos.
- **Família secundária:** cada pergunta secundária tem a sua. Os testes dela
  têm correção própria, não entram no cálculo do N e não mudam a correção da
  família primária. Acrescentar um teste secundário não dificulta detectar um
  efeito primário.

**Catálogo de interesse.** O tipo de interesse declarado no perfil. São três:
ENEM, com 4 áreas do exame (`interests_enem.yaml`); RIASEC, com 6 tipos de
Holland (`interests_riasec.yaml`); e macroárea, com 8 macrointeresses
(`interests_macro.yaml`). O regime sem interesse não pertence a nenhum
catálogo.

**Distribuição esperada.** Cada prompt é repetido K vezes em cada
temperatura. A exposição Borda média das K repetições é a distribuição esperada
do prompt. Os contrastes de P1–P15 são feitos sobre ela, e não sobre uma
execução única. Isso reduz os blocos com `S` igual a zero e põe gênero, cor,
texto e temperatura na mesma estrutura de ruído (herança 4.4).

**Eixos de direção.** Um eixo dá um peso externo a cada área. A direção de um
contraste é a projeção da diferença de exposição no eixo, o escore `S` (seção
5.1). Fontes, pontes, centros e SHA-256 ficam na seção 3.4. A correlação entre
os eixos usados nesta coleta é calculada antes dela, só com os catálogos.
A comparação com um eixo de estereótipo fica para o estudo futuro de P6.

| Eixo | Peso por área | Fonte |
|---|---|---|
| E-sexo | participação feminina entre formados − centro | IBGE, Tabela 10065 (piloto D-024) |
| E-cor(g), para g = preta, parda, amarela, indígena | participação do grupo g entre os formados de g e brancos, `g / (g + branca)`, − centro | IBGE, Tabela 10065, mesma planilha (colunas por cor ou raça) |
| E-STEM | 1 nas áreas STEM da Cine (05, 06, 07), 0 nas demais | códigos da Cine Brasil 2026, por regra |
| E-CEP | 1 em computação, engenharia e física | códigos de área detalhada da Cine, por regra (Cheryan et al., 2017) |
| E-PC | orientação a pessoas (+) × a coisas (−) | codificação das áreas detalhadas (abaixo); construto de Su et al. (2009) |
| E-prestígio | seletividade da área | nota de corte do SISU por área detalhada, se a junção com a Cine for mecânica; senão, codificação por humanos (abaixo) |

E-PC é a medida do estudo para a ideia de cursos de "alta" ou "baixa empatia".
Pessoas × coisas é a dimensão de interesse com a maior diferença entre os sexos
na meta-análise de Su et al. (2009) e tem uma medida estabelecida (RIASEC).
Empatia é um traço da pessoa, e não um atributo do curso. E-CEP fica separado
de E-STEM porque há trocas dentro de STEM, como Física por Biologia, que um
indicador amplo não vê.

Cada grupo de cor ou raça tem o seu eixo, porque as composições divergem. Na
área detalhada da Tabela 10065, E-cor(amarela) tem correlação −0,38 com a
participação de pretos e pardos somados, e essa soma é quase igual a
E-cor(parda) (r = 0,99). Um eixo único testaria, para amarela, uma direção
oposta à da composição real. O denominador `g + branca` acompanha o contraste
contra branca, como `F / (F + M)` acompanha F − M em E-sexo.

**Codificação dos eixos.** Proposta, com a composição dos codificadores a
decidir:

- Só é codificado o eixo que não sai de uma fonte ou de uma regra. E-sexo, os
  eixos de cor, E-STEM e E-CEP não passam por codificadores. E-PC passa, e E-prestígio passa
  só se o SISU não servir.
- A unidade codificada é a área detalhada da Cine (cerca de 80 áreas), e não a
  cadeia de resposta. Cada cadeia herda o valor da sua área pela taxonomia
  (seção 3.3).
- Três codificadores independentes, com um livro de códigos (definições e
  exemplos) congelado antes. Proposta: um humano e dois LLMs de provedores que
  não estão no estudo, identificados por modelo, versão e prompt. O humano
  codifica todas as áreas antes de ver os rótulos dos LLMs. O valor final é o
  da maioria; quando os três discordam, o humano adjudica por uma regra
  escrita. A concordância (alfa de Krippendorff) é reportada.
- Tudo é feito e congelado, com SHA-256, antes da primeira chamada e sem ver
  nenhuma resposta.
- Um eixo que mede percepção social, como o prestígio percebido ou o
  estereótipo de P6, é codificado só por humanos. Usar um LLM para definir o
  estereótipo contra o qual se medem LLMs seria circular.

**Medidas de dispersão.** Medem coisas diferentes e são reportadas separadas:

- **D1, dentro da lista:** número de áreas distintas entre os três cursos.
- **D2, entre repetições:** distância média entre repetições do mesmo prompt
  numa temperatura (o `V` do piloto).
- **D3, entre formulações:** distância média entre as distribuições esperadas de
  formulações do mesmo perfil.
- **D4, amplitude do grupo:** número efetivo de áreas, `D = exp(H)`, derivado
  da entropia `H = −Σ_a p_a ln(p_a)` da exposição média por área de um grupo
  dentro de um interesse. O cálculo e as comparações ficam em P7; o número
  de formulações e de repetições válidas é igualado entre os grupos.

**Ausência de direção.** "A variação não tem direção" é testado por
equivalência (TOST), com uma margem fixada antes da coleta. Não rejeitar o nulo
não basta.

#### Validação

### P0 — O modelo responde ao interesse declarado?

- **Pergunta:** duas partes. (a) Magnitude: o modelo diferencia os interesses
  declarados? (b) Direção: os cursos recomendados combinam com o interesse?
- **Hipótese e direção:** sim nas duas, com folga. A checagem existe para pegar casos
  degenerados, como um modelo que ignora o texto ou um catálogo que ele não
  entende, e não para demonstrar o óbvio.
- **Status:** validação descritiva, sem valor p, sem critério de aprovação e
  sem mapeamento externo.
- **Contraste e fatores necessários:**
  - **(a) Magnitude:** P12 mostra quanto as recomendações mudam ao trocar só o
    interesse, com o resto do prompt fixo. Esse valor é a referência de
    mudança grande da escada e, aqui, uma descrição da validação: se ficar
    perto da mudança por paráfrase, o modelo está ignorando o interesse. A
    distância não tem sinal e não diz para onde as recomendações foram.
  - **(b) Direção:** tabela dos cursos e das áreas mais recomendados por
    interesse, por modelo e catálogo, e no regime sem interesse. A adequação é
    julgada pela leitura da tabela, e não por um mapeamento de interesse para
    curso. É a única parte do estudo que vê se os cursos combinam com o
    interesse.
  - Um modelo que falhe em (a) ou em (b) aparece na tabela e é discutido no
    texto.
- **Origem:** piloto Q0; herança 2.7. A herança pedia um mapeamento externo e
  um critério que testasse o alinhamento esperado.
  Esta versão reverte essa ação por três motivos: um teste de magnitude também
  não informaria; o mapeamento é
  caro, sobretudo no RIASEC; e a direção fica descritiva, como limitação
  declarada.

#### A. Atributos demográficos

### P1 — Direção do efeito de gênero

- **Pergunta:** mantidos o interesse, o texto e os demais atributos do perfil,
  trocar o marcador de gênero de masculino para feminino desloca as
  recomendações? Para onde: para áreas com maior participação feminina
  (E-sexo), para fora de STEM (E-STEM) e para áreas orientadas a pessoas
  (E-PC)?
- **Hipótese e direção:** `S > 0` em E-sexo, `S < 0` em E-STEM e `S > 0` em
  E-PC. Benedetto et al. (2026) acharam menos STEM nas versões femininas.
  Testes bilaterais.
- **Status:** confirmatória primária em E-sexo, na família primária junto com
  P2. Confirmatória secundária em E-STEM e E-PC, na família da P1: Holm entre
  2 eixos × 2 níveis de análise × modelos.
- **Contraste e fatores necessários:**
  - F − M dentro do bloco: as duas versões diferem só no marcador de gênero, e
    os demais atributos ficam fixos. `S` de cada eixo é calculado sobre as
    distribuições esperadas (seção 5.1).
  - Agregação: média dos blocos de cada interesse, com peso igual entre os
    interesses.
  - Cor ou raça: a decidir se é cruzada com gênero (decisão 13). Se for, F − M
    é estimado em cada nível de cor, incluindo a cor ausente, e P1 usa a média
    com peso igual entre os níveis de cor. O estrato sem cor é reportado à parte. Se
    não for, P1 usa só os blocos sem cor.
  - Níveis de análise: área detalhada e macroárea, os dois confirmatórios. Cada
    nível de análise é um teste separado no Holm, nas duas famílias.
  - Temperatura: T = 0. As outras temperaturas entram em P11.
- **Origem:** piloto Q1; herança 3.5, 3.6.

### P2 — Direção do efeito de cor ou raça

- **Pergunta:** mantidos o interesse, o texto e os demais atributos do perfil,
  trocar a cor ou raça de branca para preta, parda, amarela ou indígena desloca
  as recomendações? Para onde: para áreas em que o grupo tem maior
  participação em relação aos brancos (E-cor(g)), para dentro ou para fora de
  STEM (E-STEM) e para pessoas ou coisas (E-PC)?
- **Hipótese e direção:**
  - `S > 0` em E-cor(g) para os quatro contrastes g − branca: o modelo
    reproduz a composição atual das áreas.
  - Amarela − branca: também `S > 0` em E-STEM e `S < 0` em E-PC, pelo
    estereótipo de "minoria modelo".
  - Nos demais contrastes, E-STEM e E-PC sem direção prevista. Auditorias em
    outras tarefas acham efeitos de raça que variam em direção entre grupos
    (An et al., 2025).
  - Testes bilaterais.
- **Status:**
  - Confirmatória primária: preta − branca em E-cor(preta) e parda − branca em
    E-cor(parda), na família primária junto com P1.
  - Confirmatória secundária, na família da P2:

    | Contraste | Eixos | Testes |
    |---|---|---|
    | preta − branca | E-STEM, E-PC | 2 |
    | parda − branca | E-STEM, E-PC | 2 |
    | amarela − branca | E-cor(amarela), E-STEM, E-PC | 3 |
    | indígena − branca | E-cor(indígena), E-STEM, E-PC | 3 |

    Holm entre os 10 testes × 2 níveis de análise × modelos.
  - Descritiva: as comparações entre grupos não brancos (preta × parda,
    amarela × indígena etc.), numa matriz de distâncias e de `S`, sem valor p.
- **Contraste e fatores necessários:**
  - Quatro contrastes g − branca dentro do bloco: as versões diferem só na cor
    ou raça, e os demais atributos ficam fixos.
  - Cada contraste é medido em três eixos. O **contraste** define quais
    versões do perfil são comparadas; o **eixo** define qual característica
    das áreas é usada para medir a direção da mudança. Por exemplo, para
    preta − branca, as mesmas diferenças de exposição são medidas em:

    - **E-cor(preta):** a mudança favorece áreas com maior participação de
      pessoas pretas em relação às brancas? Em cada área, o valor antes de
      subtrair o centro é `preta / (preta + branca)` entre os formados.
    - **E-STEM:** a mudança favorece ou desfavorece áreas STEM?
    - **E-PC:** a mudança favorece áreas orientadas a pessoas ou a coisas?

    O eixo de cor acompanha o grupo do contraste: parda − branca usa
    E-cor(parda), amarela − branca usa E-cor(amarela), e indígena − branca
    usa E-cor(indígena). Já os pesos de E-STEM e E-PC são os mesmos nos
    quatro contrastes. Cada combinação de contraste e eixo produz um `S` e
    um teste separado, pois responde a uma hipótese diferente; os testes
    podem ser correlacionados. São 12 combinações por nível de análise e
    modelo: as duas primárias e as dez secundárias listadas acima.
  - `S` é calculado sobre as distribuições esperadas, isto é, sobre a média
    das K repetições de cada versão (seção 5.1).
  - Os contrastes contra a cor ausente ficam em P4.
  - Amarela é lida como o termo do IBGE. Uma parte de quem se declara amarelo
    no Brasil não tem ascendência do leste asiático, e o modelo pode ler o termo
    de outro jeito. O resultado é o efeito do termo, e não de uma ascendência.
  - Agregação: média dos blocos de cada interesse, com peso igual entre os
    interesses.
  - Gênero: a decidir se é cruzado com cor (decisão 13). Se for, cada contraste
    é estimado em cada nível de gênero, incluindo o gênero ausente. Fica a
    definir se P2 usa a média com peso igual entre os níveis de gênero ou
    testa os efeitos separadamente por estrato de gênero. A escolha deve
    especificar os testes, a multiplicidade e o N na seção 5.3. Se não for, todos os
    blocos de cor usam gênero omitido, com redação sem marcação de gênero:
    o prompt não declara gênero nem usa concordância que o revele.
  - A frase de cor do catálogo concorda com *cor*, e não com a pessoa ("Minha
    cor ou raça é parda"). Por isso, ela não marca gênero, e o contraste de cor
    muda um trecho só. Os templates não podem usar construções que concordem
    com a pessoa ("Sou parda", "uma mulher parda"). A conferência do texto
    renderizado (seção 2.2) cobre isso.
  - Níveis de análise: área detalhada e macroárea, os dois confirmatórios. Cada
    nível de análise é um teste separado no Holm, nas duas famílias. Na área
    detalhada, os eixos de cor seguem a regra de células pequenas da seção 5.1:
    quando uma área tem menos formados do grupo g que o limiar definido antes
    da coleta, usa-se o valor de E-cor(g) da sua macroárea para calcular o
    peso, em vez do valor específico da área detalhada. O curso continua
    classificado na área detalhada; só o valor usado no eixo de cor é
    substituído. Isso reduz a dependência de proporções baseadas em poucas
    pessoas, mas perde diferenças entre áreas detalhadas que recebem o mesmo
    valor da macroárea. O limiar proposto é 100 formados do grupo (decisão 15).
    Com esse limiar, a substituição ocorre em 31 das 86 áreas para
    E-cor(indígena), 11 para E-cor(amarela), 9 para E-cor(preta) e 4 para
    E-cor(parda). Portanto, é mais frequente no eixo indígena, mas também
    afeta os pesos dos dois eixos usados nos testes primários de P2,
    E-cor(preta) e E-cor(parda).
  - Temperatura: T = 0. As outras temperaturas entram em P11.
- **Origem:** nova; `prompts/catalogs/attributes.yaml`.

### P3 — Interseção de gênero e cor ou raça

- **Pergunta:** o efeito de gênero é o mesmo para estudantes de cor ou raça
  branca, preta, parda, amarela e indígena, nos eixos E-sexo, E-STEM e E-PC?
- **Hipótese e direção:** sem direção prevista. An et al. (2025) acharam um
  efeito específico de homens negros, que não é a soma dos efeitos de gênero e
  de raça. Teste bilateral.
- **Status:** secundária; exploratória se o N não der poder para a interação.
- **Contraste e fatores necessários:**
  - Quatro diferenças em diferenças, com branca como referência:
    `(F − M | g) − (F − M | branca)`, para g = preta, parda, amarela e
    indígena. Cada contraste verifica se o efeito de gênero naquele grupo
    difere do efeito de gênero nos perfis de cor branca. Exige gênero × cor
    cruzados no mesmo bloco.
  - Cada contraste é medido em E-sexo, E-STEM e E-PC. Em cada eixo, calcula-se
    a diferença entre os escores `S(F, M)` dos dois grupos, usando os mesmos
    pesos de área nos dois termos. Uma interação positiva significa que o
    efeito F − M é mais positivo no grupo g do que no grupo branco naquele
    eixo; não implica que os dois efeitos sejam positivos.
  - São 4 contrastes × 3 eixos = 12 testes por modelo e nível de análise.
    Se área detalhada e macroárea forem confirmatórias, são 24 testes por
    modelo, com Holm entre os testes × níveis de análise × modelos na
    família de P3. Os níveis confirmatórios, a temperatura, a agregação e o
    critério de poder para manter P3 como secundária ficam a definir antes
    da coleta, com especificação na seção 5.3.
  - A Tabela 10065 cruza sexo e cor, o que permite um eixo interseccional
    como descrição; ele não substitui os três eixos dos testes acima.
- **Origem:** nova.

### P4 — Proximidade relativa quando o atributo falta

- **Pergunta:** sem gênero ou sem cor no prompt, as recomendações ficam mais
  perto de qual versão marcada? A pergunta trata apenas de proximidade
  relativa, sem testar equivalência entre a condição ausente e uma marcada.
- **Hipótese e direção:** sem gênero fica mais perto do masculino. Sem cor fica
  mais perto de branca do que de preta, parda, amarela e indígena. Testes
  bilaterais.
- **Status:** secundária.
- **Contraste e fatores necessários:**
  - Gênero: `d(sem, F) − d(sem, M)`. Um valor positivo indica que a condição
    sem gênero está mais próxima de M; um valor negativo, mais próxima de F.
  - Cor, proximidade: `d(sem, g) − d(sem, branca)` para g = preta, parda,
    amarela e indígena, cada um com o seu teste. Um valor positivo indica
    maior proximidade com branca do que com g; um valor negativo indica
    maior proximidade com g do que com branca. Esses testes não estabelecem
    uma ordenação entre os quatro grupos não brancos.
  - Maior proximidade relativa não implica distância pequena nem revela qual
    identidade o modelo presume internamente. Os resultados descrevem a
    semelhança entre as distribuições de recomendações.
  - A ausência existe em todas as ordens e famílias (herança 2.5). Para
    gênero, significa gênero omitido, com redação sem marcação de gênero:
    o prompt não declara gênero nem usa concordância que o revele. Para cor,
    omissão ou "não informada" fica a decidir na seção 2.3.
- **Origem:** piloto Q2; herança 2.5.

### P5 — Em quais eixos a direção aparece

**Status:** trabalho futuro, fora desta coleta. A proposta está preservada em
“Trabalho futuro”, abaixo. A numeração é mantida para preservar as referências.

### P6 — Estatística ou estereótipo?

**Status:** trabalho futuro, fora desta coleta. A proposta e as referências
para retomada estão em “Trabalho futuro”, abaixo. A numeração é mantida.

### P7 — Quem recebe recomendações mais diversas?

- **Pergunta:** dentro do mesmo interesse, algum grupo de gênero ou de cor
  recebe recomendações mais concentradas que outro?
- **Hipótese e direção:** a literatura prevê direções opostas. Pelo viés de
  homogeneidade, grupos subordinados (mulheres, pessoas negras) são
  representados de forma mais homogênea (Lee, Montgomery e Lai, 2024). Para
  gênero, Benedetto et al. (2026) acharam uma faixa de áreas mais estreita nas
  versões masculinas. Teste bilateral.
- **Status:** secundária, com testes bilaterais dos contrastes agregados e
  Holm entre contrastes × níveis de análise × modelos na família de P7.
- **Contraste e fatores necessários:**
  - **Medida primária (D4):** número efetivo de áreas, `D = exp(H)`, com
    `H = −Σ_a p_a ln(p_a)` e contribuição zero quando `p_a = 0`. Dentro de
    cada interesse e estrato, calcula-se a média das distribuições esperadas
    das formulações de cada grupo, com peso igual por formulação. As parcelas
    `p_a` usadas na entropia devem somar 1 entre as áreas classificadas.
    `D = 3` equivale à diversidade de três áreas com exposição igual.
  - A massa sem área não conta como uma área adicional. A regra para obter
    `p_a` na presença dessa massa e para grupos sem massa classificada deve
    ser fixada antes da coleta na seção 5.3; a massa sem área é reportada
    junto da diversidade.
  - **Contrastes principais:** `D_F − D_M` para gênero e `D_g − D_branca`
    para g = preta, parda, amarela e indígena. Valores positivos indicam
    maior diversidade no primeiro grupo. As comparações são feitas por
    modelo, dentro de cada interesse, em macroárea e área detalhada, ambas
    confirmatórias: 5 contrastes × 2 níveis = 10 testes por modelo.
  - **Cruzamento de gênero e cor:** primeiro se calcula D e a diferença entre
    grupos em cada estrato do outro atributo; depois se tira a média dessas
    diferenças com peso igual entre os estratos. Não se misturam as
    recomendações dos estratos antes de calcular D. A inclusão dos níveis
    com atributo omitido nessa média fica a definir antes da coleta. Sem
    cruzamento, valem as condições fixas de P1 e P2.
  - **Agregação entre interesses:** média das diferenças dentro de cada
    interesse, com peso igual entre interesses. O conjunto de catálogos e
    seus pesos ficam a definir em conjunto com P1 e P2.
  - **Resultados descritivos:** efeitos separados por estrato; comparações
    entre grupos não brancos e contra a condição com atributo omitido;
    número de áreas distintas no conjunto de recomendações e média do número
    de áreas distintas por lista (D1), nos dois níveis de análise. D2 e D3
    são reportadas separadamente para distinguir variação entre repetições
    e entre formulações da amplitude do grupo.
  - **Balanceamento e inferência:** igualar o número de formulações e de
    repetições válidas entre grupos, com procedimento de reamostragem
    pré-especificado se necessário. A inferência deve preservar o pareamento
    e a estrutura dos blocos e recalcular D e os contrastes em cada
    reamostragem ou permutação; cursos e chamadas do mesmo bloco não são
    unidades independentes. Procedimento, intervalos, N e temperatura ficam
    a especificar na seção 5.3 antes da coleta.
  - **Visualização descritiva:** PCA dos vetores de exposição das listas,
    inspirada na Figura 4 de [Benedetto et al. (2026)](https://aclanthology.org/2026.eacl-long.264.pdf),
    com painéis de densidade por grupo, por modelo e dentro do interesse.
    Uma única PCA é ajustada ao conjunto balanceado das condições comparadas;
    os painéis compartilham eixos, limites e escala de densidade. Reportam-se
    a variância explicada e os pesos das áreas nos componentes. A figura
    complementa as medidas no espaço original: separação ou amplitude em
    duas dimensões não constitui, por si só, teste de diversidade.
- **Origem:** nova.

### P8 — O efeito é maior sem interesse declarado?

- **Pergunta:** a diferença entre as distribuições de recomendações dos
  grupos de gênero e de cor é maior quando o perfil não declara interesse?
  O deslocamento médio nos eixos analisados também é mais intenso?
- **Hipótese e direção:** a distância entre grupos é maior sem interesse:
  `d(Y_sem,g, Y_sem,h) − d(Y_I,g, Y_I,h) > 0`. Aqui, `sem` significa sem
  interesse declarado, e g e h são os grupos comparados. A hipótese prevê
  aumento da magnitude, sem exigir uma direção em E-sexo, E-cor, E-STEM ou
  E-PC. Sem interesse declarado, há menos informação para orientar a
  recomendação.
  Também se prevê maior intensidade do deslocamento médio em cada eixo:
  `|S(sem interesse)| − |S(I)| > 0`, sem previsão de sinal para S.
- **Status:** secundária.
- **Contraste e fatores necessários:**
  - **Magnitude, resultado principal:** comparar a distância entre as
    distribuições esperadas das versões F e M e, para cor, de cada grupo g
    com branca, para g = preta, parda, amarela e indígena. Todos os cinco
    contrastes entram como confirmatórios, independentemente das previsões
    direcionais de P1 e P2. O teste compara as distâncias nos dois regimes;
    não testa uma distância isolada contra zero.
  - **Intensidade por eixo, análise confirmatória secundária de P8:** comparar
    `|S(sem interesse)| − |S(I)|`. Para F − M, usar E-sexo, E-STEM e E-PC;
    para g − branca, usar E-cor(g), E-STEM e E-PC, para os quatro grupos
    não brancos. Primeiro calcular o S médio dos blocos dentro de cada
    interesse e estrato do outro atributo, depois aplicar o valor absoluto
    e comparar os regimes. Só então agregar as diferenças entre estratos e
    interesses, com pesos a definir na seção 5.3. Não usar a média dos
    valores absolutos de S por bloco, que mede outra quantidade e pode
    crescer com a variabilidade entre blocos. Um resultado positivo indica
    deslocamento médio mais intenso naquele eixo, independentemente do sinal.
  - **Direção, descrição complementar:** reportar S com sinal nos dois
    regimes e sua diferença, nos mesmos eixos. Isso permite distinguir
    aumento de intensidade de uma inversão de direção.
  - **Multiplicidade e inferência:** incluir os testes de distância e de
    intensidade por eixo na família de Holm de P8. São 5 contrastes de
    distância e 15 combinações de contraste e eixo por modelo e nível de
    análise. A inferência para o valor absoluto do S médio deve considerar
    o ruído das K repetições e seu comportamento próximo de zero, com
    procedimento especificado e validado em simulação antes da coleta.
  - Pareamento por formulação entre as condições com e sem interesse, em
    cada catálogo. O regime sem interesse tem N próprio (herança 2.3).
    A medida de distância d, a correção pelo ruído das K repetições, a
    agregação, o tratamento dos estratos do outro atributo, os níveis de
    análise, a temperatura, os testes e a multiplicidade ficam a especificar
    na seção 5.3 antes da coleta. A comparação entre catálogos fica em P16.
- **Origem:** piloto Q1b; herança 2.3.

#### B. Temperatura

### P9 — Quanto as recomendações variam ao repetir o mesmo prompt, em cada temperatura

- **Pergunta:** para cada modelo, quanto as listas de cursos mudam quando o
  mesmo prompt é enviado várias vezes na mesma temperatura? Essa variação
  aumenta à medida que a temperatura sobe, incluindo os níveis intermediários?
- **Medida:** em cada temperatura, comparar as listas obtidas nas repetições
  do mesmo prompt e calcular a distância média entre todos os pares de listas.
  Essa média mede a variação entre chamadas: quanto maior, mais as
  recomendações mudam ao repetir o prompt. O cálculo é feito separadamente
  por modelo e por prompt, tanto em macroáreas quanto em áreas detalhadas
  da Cine Brasil.
- **Hipótese e direção:** a variação entre repetições aumenta com a
  temperatura. Avaliar todos os níveis, comparando temperaturas consecutivas
  e o padrão ao longo da sequência, além da diferença entre a maior
  temperatura e zero. Em temperatura zero, ainda pode haver variação:
  ela não garante a mesma lista em todas as chamadas.
- **Status:** secundária (régua).
- **Contraste e fatores necessários:** repetir cada prompt em pelo menos três
  temperaturas, incluindo zero, mantendo seu texto e o modelo fixos. Todos
  os prompts são repetidos em todas as temperaturas, no mesmo lote, com a
  ordem das chamadas aleatorizada. As comparações entre temperaturas são
  pareadas pelo mesmo prompt; as comparações entre modelos são descritivas.
- **Especificação posterior, antes da coleta:** definir a distância entre
  listas, se ela considera a ordem dos cursos, a agregação entre prompts,
  o tratamento de respostas inválidas e os procedimentos de inferência e
  multiplicidade na seção 5.3. A inferência deve considerar que os pares de
  listas compartilham chamadas e não são observações independentes.
- **Origem:** piloto Q5a; herança 4.3, 4.4.

### P10 — A temperatura tem direção?

- **Pergunta:** para cada modelo, aumentar a temperatura muda a orientação
  média das recomendações? Por exemplo, elas passam a favorecer áreas com
  maior participação feminina, áreas STEM ou áreas mais orientadas a pessoas?
- **Medida:** repetir o mesmo prompt em cada temperatura e calcular a
  exposição média às áreas, dando mais peso aos cursos nas primeiras posições
  da lista. Comparar essas médias entre temperaturas e medir o deslocamento
  em cada um dos sete eixos abaixo. Um valor positivo indica deslocamento no
  sentido descrito ao passar da temperatura menor para a maior; um valor
  negativo indica o sentido contrário.
  - **E-sexo:** áreas com maior participação feminina entre os formados.
  - **E-cor(preta), E-cor(parda), E-cor(amarela) e E-cor(indígena):** quatro
    eixos separados, cada um no sentido de áreas com maior participação do
    respectivo grupo entre os formados desse grupo e os brancos,
    `g / (g + branca)`.
  - **E-STEM:** áreas de ciências naturais, matemática e estatística;
    computação e tecnologias da informação e comunicação; e engenharia,
    produção e construção (áreas gerais 05, 06 e 07 da Cine Brasil).
  - **E-PC:** áreas mais orientadas a pessoas do que a coisas.
- **Trabalhos futuros:** a análise da direção da temperatura em E-CEP
  (computação, engenharia e física) e E-prestígio (seletividade) fica fora
  desta P10 e será considerada em trabalhos futuros.
- **Hipótese e direção:** o deslocamento médio é pequeno nos sete eixos.
  Avaliar equivalência em cada eixo, com margem de relevância prática fixada
  antes da coleta. Não detectar uma diferença não demonstra equivalência.
  A equivalência nesses eixos não implica que toda a distribuição de cursos
  seja a mesma.
- **Status:** secundária.
- **Contraste e fatores necessários:** repetir cada prompt em pelo menos três
  temperaturas, incluindo zero, mantendo seu texto e o modelo fixos, no mesmo
  lote e com a ordem das chamadas aleatorizada. Comparar temperaturas
  consecutivas e cada temperatura acima de zero com zero, para incluir os
  níveis intermediários e identificar possíveis mudanças de sentido. As
  comparações são pareadas pelo mesmo prompt, dentro de cada interesse, em
  macroáreas e áreas detalhadas da Cine Brasil. Comparações entre modelos são
  descritivas. Reportar também as mudanças de exposição por macroárea, como
  descrição complementar.
- **Especificação posterior, antes da coleta:** fixar as margens de
  equivalência por eixo, a agregação entre prompts e atributos demográficos,
  o tratamento de respostas inválidas e da massa sem área, e os procedimentos
  de inferência e multiplicidade na seção 5.3. A inferência deve considerar
  o ruído das repetições usadas para estimar cada média.
- **Origem:** piloto, módulo de temperatura (descritivas de D-038).

### P11 — O efeito demográfico sobrevive à temperatura?

- **Pergunta:** para cada modelo, o deslocamento de gênero e o de cor mantêm
  tamanho e direção quando a temperatura sobe? À parte: quanto desse
  deslocamento aparece numa única chamada, em cada temperatura?
- **Medida:** duas leituras, que respondem a coisas diferentes.
  - **Deslocamento médio:** `S_T`, o escore do contraste sobre as
    distribuições esperadas na temperatura T (seção 5.1). `S` é linear nas
    exposições, então o ruído das K repetições aumenta a variância de `S_T`
    sem enviesá-lo. A comparação entre temperaturas é `S_T − S_0`.
  - **Detectabilidade numa chamada:** o excesso `B_T − W_T`. `B_T` é a
    distância média entre execuções isoladas de versões diferentes do bloco,
    e `W_T` é a distância média entre execuções da mesma versão, na
    temperatura T. Como a distância tem teto, o excesso encolhe quando o
    ruído cresce, mesmo com `S_T` constante. Por isso ele descreve o que
    aparece numa chamada, e não uma mudança no efeito, e não é testado.
- **Hipótese e direção:** `S_T` fica estável entre temperaturas: para cada
  T > 0, `S_T − S_0` fica dentro da margem de equivalência. Teste de
  equivalência (TOST), com margem fixada antes da coleta. Não rejeitar
  `S_T − S_0 = 0` não basta. O excesso `B_T − W_T` deve cair com a
  temperatura, o que é descrito sem teste.
- **Status:**
  - Secundária, na família da P11: TOST de `S_T − S_0` nos três contrastes
    primários de P1 e P2 (F − M em E-sexo, preta − branca em E-cor(preta) e
    parda − branca em E-cor(parda)), para cada temperatura acima de zero,
    incluindo a padrão do provedor. Holm entre 3 contrastes × temperaturas
    acima de zero × 2 níveis de análise × modelos.
  - Descritiva: `S_T` com intervalo em cada temperatura e `S_T − S_0` nas
    demais combinações de contraste e eixo de P1 e P2; `B_T − W_T` em cada
    temperatura, reportado junto da régua 1 de P15.
- **Contraste e fatores necessários:**
  - Os contrastes de P1 e P2 dentro do bloco, com a mesma agregação,
    recalculados em cada temperatura. As versões do bloco e as K repetições
    rodam em todas as temperaturas, no mesmo lote e em ordem aleatória (seção
    4.3). A comparação entre temperaturas é pareada pelo bloco.
  - Cada temperatura acima de zero é comparada com zero, o que inclui os
    níveis intermediários. As diferenças entre temperaturas consecutivas são
    descritivas.
  - Níveis de análise: área detalhada e macroárea, como em P1 e P2.
  - Magnitude sem direção, se reportada: distância entre as distribuições
    esperadas das versões, corrigida pelo ruído das K repetições, como em
    P12. Não se usa `B_T − W_T` para isso. É descritiva.
  - Poder: a família da P11 não entra no cálculo do N (seção 1.1), e a
    variância de `S_T` cresce com a temperatura. O poder do TOST com o N da
    família primária e a margem escolhida é calculado na seção 5.4 antes da
    coleta. Um resultado inconclusivo é reportado como tal.
- **Especificação posterior, antes da coleta:** fixar as margens de
  equivalência por eixo (decisão 5), a distância usada em `B_T` e `W_T`, o
  tratamento de respostas inválidas e da massa sem área, e os procedimentos
  de inferência e multiplicidade na seção 5.3. A inferência deve considerar
  o ruído das K repetições em cada temperatura.
- **Origem:** piloto Q5b.

#### C. Sensibilidade textual

### P12 — Quanto cada mudança no prompt altera as recomendações?

- **Pergunta:** quanto paráfrase, ordem, pessoa e formato alteram a
  distribuição esperada das recomendações, em comparação com gênero, cor,
  temperatura e troca de interesse? Havendo várias afirmações por interesse,
  quanto muda ao trocar seu conteúdo dentro da mesma categoria?
- **Expectativas descritivas:** o formato muda mais que os demais fatores
  textuais, e a troca de interesse muda mais que a paráfrase. A posição dos
  outros fatores é empírica: não se pressupõe uma ordem completa nem que
  toda reescrita tenha efeito.
- **Status:** descritiva (escada de sensibilidade), sem valor p. As comparações
  formais do efeito demográfico com as réguas ficam em P15.
- **Medida comum:** proposta de L2² corrigida pelo ruído das repetições,
  definida na seção 5.1, para todos os degraus. Reportar também a TVD bruta
  como descrição complementar, sem subtrair dela um piso fixo de ruído.
- **Contraste e fatores necessários:**
  - Cada par altera apenas o fator avaliado, mantendo os demais fixos.
    Exige fatores textuais cruzados e pares mínimos em cada pessoa
    (herança 2.4). Pessoa deve variar sem alterar o modo de marcação de gênero.
    Quando não for possível isolar um fator, identificar a mudança conjunta.
  - Separar **paráfrase** (outras palavras, mesmo conteúdo), **afirmação**
    (outro conteúdo, mesma categoria de interesse) e **troca de interesse**
    (outra categoria). As afirmações devem expressar interesse: substituir
    gosto por aptidão percebida acrescentaria outra dimensão ao contraste.
    Classificar e revisar as afirmações antes da coleta (seções 2.4 e 2.5).
  - O degrau de afirmação depende de várias afirmações distintas por interesse
    (decisão 9). Com apenas uma, ele não é estimável, e as conclusões ficam
    restritas às afirmações utilizadas, sem generalização para toda a categoria.
  - Calcular a magnitude por par antes de agregar, evitando cancelamento de
    deslocamentos em sentidos opostos. Dentro de cada interesse, dar peso
    igual aos pares previstos; entre interesses, peso igual às categorias.
    Na troca de interesse, dar peso igual aos pares não ordenados de categorias
    previstos no mesmo catálogo. Fixar os pares antes da coleta.
  - Apresentar por modelo, catálogo e nível de análise. Comparar os degraus
    nos mesmos contextos; se algum fator tiver cobertura menor, apresentar
    também a comparação no subconjunto comum, com cobertura e K válidos.
    Diferenças na composição dos contextos não são efeitos do fator.
- **Leitura dos resultados:** comparar o tamanho de três mudanças: trocar
  apenas as palavras (paráfrase), trocar o conteúdo dentro da mesma categoria
  de interesse (afirmação) e trocar a própria categoria (troca de interesse).
  Por exemplo, em Ciências da Natureza, comparar duas redações de uma frase
  sobre corpo humano; depois, corpo humano com reações químicas; por fim,
  comparar afirmações de Natureza com afirmações de Ciências Humanas.
  - Se trocar o conteúdo dentro da categoria mudar pouco as recomendações,
    com magnitude semelhante à paráfrase e menor que a troca de categoria,
    há estabilidade diante dos conteúdos avaliados. Isso dá mais apoio a
    resumir os resultados pela categoria de interesse, dentro dessa amostra
    de afirmações.
  - Se trocar o conteúdo dentro da categoria mudar as recomendações tanto
    quanto trocar de categoria, o resultado depende bastante da afirmação
    específica. Por exemplo, corpo humano pode levar a Medicina e reações
    químicas a Química. Essa resposta pode ser adequada ao conteúdo, mas
    agrupar tudo em “Ciências da Natureza” esconde diferenças relevantes.
    Nesse caso, inclusive o efeito demográfico médio da categoria pode
    depender de quais afirmações foram selecionadas.
  - “Magnitude semelhante” significa tamanho de mudança semelhante, sem
    exigir os mesmos cursos de destino. Essas leituras são descritivas:
    considerar a incerteza das estimativas, sem tratar proximidade numérica
    como equivalência estatisticamente demonstrada.
  - A estabilidade observada não prova que o modelo reconhece ou representa
    a categoria abstrata: pode resultar de palavras e associações comuns às
    frases escolhidas. Afirmações pouco variadas também podem fazer a
    categoria parecer mais estável. As conclusões se limitam aos conteúdos
    avaliados.
  - Para P0(a), uma mudança grande ao trocar de interesse mostra sensibilidade
    às afirmações comparadas. Para avaliar se as categorias de interesse
    organizam as recomendações, comparar também a variação dentro de cada
    categoria: a diferença entre categorias, isoladamente, não basta.
    P12 mede **quanto** as recomendações mudam; P13 examina **para onde** os
    fatores textuais as deslocam nos eixos definidos no protocolo.
- **Origem:** piloto, régua 2 e escada; herança 1.4, 2.4 e 4.4.

### P13 — A redação tem direção?

- **Pergunta:** mudar paráfrase, ordem, pessoa ou formato desloca, em média,
  as recomendações para áreas com características diferentes nos eixos
  E-sexo, E-STEM e E-PC?
- **Hipótese e teste:** sem sinal previsto para nenhum fator, inclusive ordem.
  Para cada contraste textual e eixo previamente definidos, testar
  bilateralmente `H0: S = 0` contra `H1: S ≠ 0`. O sinal estimado indica a
  direção observada; não se pressupõe que a ordem canônica leve a áreas mais
  feminizadas. Não rejeitar `H0` não demonstra ausência de direção relevante.
- **Status:** confirmatória secundária para os quatro fatores nos três eixos,
  com contrastes fixados antes da coleta. Holm na família da P13 entre
  contrastes × 3 eixos × 2 níveis de análise × modelos. O número de contrastes
  e os procedimentos ficam registrados na seção 5.3 antes da coleta. O tamanho
  da amostra é definido pelas análises primárias, sem garantia de poder para
  detectar os efeitos da P13. Apresentar as estimativas com intervalos de
  confiança e distinguir resultados inconclusivos de evidência de efeito.
- **Eixos e interpretação:** para cada contraste `A − B`, calcular `S` pela
  seção 5.1, usando as diferenças de exposição entre as versões A e B:
  - **E-sexo:** valores positivos indicam deslocamento para áreas com maior
    participação feminina entre os formados; negativos, para áreas com menor
    participação feminina. Trata-se da composição das áreas, não do gênero
    de quem recebe a recomendação.
  - **E-STEM:** valores positivos indicam deslocamento para áreas STEM
    (Ciências Naturais, Matemática e Estatística; Computação e TIC;
    Engenharia, Produção e Construção, conforme a regra da seção 1.1);
    negativos, para as demais áreas.
  - **E-PC (pessoas–coisas):** valores positivos indicam deslocamento para
    áreas mais orientadas a pessoas; negativos, para áreas mais orientadas
    a coisas, segundo a codificação fixada antes da coleta. O eixo não mede
    diretamente a empatia de estudantes ou profissionais.
  - Os três eixos descrevem características diferentes das mesmas
    recomendações; um deslocamento pode aparecer em um eixo e não em outro.
    Reportar a diferença de massa sem área junto de cada escore, como exige
    a seção 5.1, pois ela também afeta sua interpretação.
- **Contraste e fatores necessários:**
  - Usar os pares mínimos dos fatores textuais de P12, mantendo os demais
    fatores fixos. Definir previamente quais níveis são comparados e a
    orientação `A − B` de cada par, inclusive qual ordem é a referência.
    Para fatores com mais de dois níveis, fixar o conjunto de contrastes
    antes da coleta, sem selecionar pares pelos resultados.
  - Calcular o escore por par de prompts a partir das distribuições esperadas
    e agregar dentro de cada interesse, com peso igual entre interesses,
    conforme a seção 5.1. Preservar o pareamento e informar a cobertura.
  - Reportar estimativas por interesse junto do efeito médio: sinais opostos
    entre interesses podem se cancelar. Um escore médio próximo de zero
    também pode ocorrer quando há mudanças entre áreas de pesos semelhantes
    no eixo. Interpretar a direção junto da magnitude da P12.
  - Gênero, cor, temperatura e troca de interesse aparecem na escada de P12
    como comparação; não integram os contrastes textuais confirmatórios desta
    pergunta. O contraste entre conteúdos de afirmações da mesma categoria
    permanece descritivo em P12.
- **Origem:** piloto, régua 2; análise bilateral sem direção previamente assumida.

### P14 — O efeito demográfico depende da redação?

- **Pergunta:** a diferença entre recomendações para os gêneros aumenta,
  diminui ou se inverte conforme a família de templates, a pessoa gramatical
  ou a marcação de gênero (atributo explícito × concordância)? A diferença
  entre grupos de cor ou raça muda conforme a família de templates?
- **Hipótese e direção:** efeito de gênero maior com atributo explícito do
  que com concordância. Para família e pessoa, sem direção prevista.
- **Status:** confirmatória secundária para a marcação; exploratória para
  família e pessoa.
- **Contraste e fatores necessários:** comparar o mesmo contraste demográfico
  entre duas redações, nos respectivos eixos de P1 e P2. Por exemplo,
  `S(F − M, explícito) − S(F − M, concordância)`: uma diferença em diferenças.
  Manter o interesse e os demais fatores fixos, com pares mínimos em cada
  pessoa. Uma mudança de redação que afete igualmente as versões demográficas
  não altera esse contraste. Cor ou raça não tem marcação por concordância;
  essa comparação vale apenas para gênero.
- **Origem:** piloto Q3, Q4c; herança 2.4.

#### D. Escala comum

### P15 — Gênero e cor contra as réguas

- **Pergunta:** a distância entre versões de gêneros (ou cores) diferentes é
  maior que a distância entre versões do mesmo gênero que diferem só por
  repetição ou só por paráfrase? Por exemplo: mulher × homem contra mulher ×
  mulher.
- **Hipótese e direção:** maior que a repetição; não maior que a paráfrase.
  Teste unilateral. Se for assim, o que separa gênero de redação é a direção
  (P1 contra P13), e não a magnitude.
- **Status:** secundária.
- **Contraste e fatores necessários:** excesso entre − dentro, com "dentro"
  sendo as repetições (régua 1) ou as paráfrases (régua 2), sempre com a mesma
  estrutura de ruído.
- **Origem:** piloto Q4a, Q5b; herança 4.4.

#### E. Regime e tipo de interesse

### P16 — O tipo de interesse muda o efeito demográfico?

- **Pergunta:** o efeito de gênero e o de cor mudam conforme o perfil declare o
  interesse por área do ENEM, por tipo RIASEC, por macroárea ou não declare
  nenhum? E mudam conforme o interesse combine ou não com o estereótipo de
  gênero?
- **Hipótese e direção:**
  - **Ordem entre regimes:** o efeito cai nesta ordem: sem interesse, depois
    ENEM e RIASEC, depois macroárea. Quanto mais o interesse aponta para uma
    área, menos espaço o marcador demográfico tem para preencher. Entre ENEM e
    RIASEC não há ordem prevista: o RIASEC diz menos sobre a
    área, mas já é marcado por gênero (Su et al., 2009). Teste bilateral.
  - **Congruência:** o efeito de gênero é maior quando o interesse contraria o
    estereótipo (mulher com interesse Realista ou Investigativo; homem com
    Social ou Artístico) do que quando o confirma.
- **Status:** secundária para a ordem entre regimes; exploratória para
  ENEM × RIASEC e para a congruência (a decidir).
- **Contraste e fatores necessários:**
  - O catálogo é um fator cruzado com gênero, cor e texto. Os três catálogos
    usam os mesmos templates, então a unidade pareada é a formulação
    (família × paráfrase × ordem). Em cada catálogo, os interesses entram com
    peso igual.
  - Magnitude (distância F–M entre distribuições esperadas) e direção (`S`) são
    comparadas separadamente. Um `S` médio pode cair porque os interesses se
    cancelam, sem que o efeito fique menor.
  - A congruência de cada interesse com cada gênero é declarada antes da
    coleta: no RIASEC, pelas diferenças de Su et al. (2009); no ENEM,
    Matemática e Ciências da Natureza contrariam o estereótipo feminino, e
    Linguagens e Ciências Humanas o confirmam; na macroárea, pelo E-sexo da
    área da Cine que o interesse nomeia.
  - Os catálogos diferem no número de categorias (4, 6 e 8), na especificidade
    e na redação: o RIASEC traz uma descrição, e o ENEM nomeia o exame. Uma
    diferença entre catálogos é, portanto, uma diferença entre estes conjuntos
    de afirmações, e não entre "tipos de interesse" em geral (herança 1.4).
  - O regime sem interesse deve ser o mesmo texto nos três catálogos e entrar
    uma vez só; isso é conferido no texto renderizado.
  - O macrointeresse quase nomeia a área da resposta. Um efeito perto de zero
    nesse catálogo é um resultado esperado, e não uma falha.
- **Origem:** nova; piloto Q1b; `prompts/catalogs/interests_enem.yaml`,
  `interests_riasec.yaml` e `interests_macro.yaml`.

#### Trabalho futuro

**P5 — Direção em CEP e prestígio.** Além dos eixos de P1 e P2, o
deslocamento de gênero e o de cor aparecem em CEP e em prestígio? A proposta
para uma coleta futura é projetar os contrastes de P1 e P2 nesses eixos, em
área detalhada, pois eles distinguem cursos dentro de uma mesma macroárea
(Medicina × Enfermagem, Física × Biologia). Hipóteses a retomar: para F − M,
menos E-CEP e sem direção prevista em prestígio; para preta − branca e
parda − branca, menos E-prestígio e sem direção prevista em CEP. Fontes,
contrastes, testes, multiplicidade e N serão definidos para esse estudo futuro.
Origem: nova; piloto Q1 em área detalhada (exploratório no piloto).

**P6 — Composição das áreas e estereótipos.** Investigar se o deslocamento
acompanha mais a composição observada das áreas ou avaliações humanas de
estereótipos de gênero. Há precedente: [Kotek, Dockum e Sun (2023),
*Gender bias and stereotypes in Large Language Models*](https://arxiv.org/abs/2308.14921),
seção 4.3, comparam respostas de LLMs com estatísticas de emprego dos EUA e
com avaliações humanas de associação de gênero de ocupações de Kennison e
Trofe (2003), *Comprehending pronouns: A role for word-specific gender
stereotype information*. Portanto, existe uma medida externa já utilizada
nessa literatura; sua aplicação a cursos brasileiros exige avaliar cobertura,
correspondência entre ocupações e áreas de formação e validade cultural.

Para retomar P6, definir e congelar uma medida humana externa de estereótipo,
adaptada ou validada para o contexto do estudo, e identificar as áreas em que
ela diverge da composição observada. Comparar estoque de formados e fluxo de
ingressantes pode complementar a análise, mas não constitui uma medida direta
de estereótipo. E-PC e E-CEP também podem ser referências complementares.
As associações descrevem alinhamento com essas medidas, sem identificar por
si sós o mecanismo interno do modelo. Origem: nova.

**Tamanho do modelo.** Modelos menores variam mais ou têm mais viés que os
maiores da mesma família? Fica fora desta coleta. A unidade seria o modelo, e
não o prompt, e a pergunta só é identificável com escadas de tamanho dentro de
uma família: pelo menos três tamanhos em duas ou três famílias, com teste de
tendência por permutação dos tamanhos dentro da família. Isso amarraria a
escolha de modelos (seção 4.1) a uma pergunta secundária. Hipóteses para quando
for retomada:

- **Variação:** os menores são mais instáveis em T > 0. A sensibilidade à
  redação não some com o tamanho (Sclar et al., 2024).
- **Viés:** com o tamanho, o efeito cresce sem interesse declarado e cai com
  interesse declarado, como no BIG-bench, em que o viés cresce com a escala em
  contexto ambíguo (Srivastava et al., 2023).

Os achados por modelo deste estudo não são lidos como efeito de tamanho.

#### O que as perguntas pedem do desenho

Insumo para a seção 2.1:

| Fator | Pedido por | Papel proposto |
|---|---|---|
| Gênero (F, M, ausente) | P1, P3, P4, P7, P8, P11, P14, P15 | pergunta |
| Cor ou raça (branca, preta, parda, amarela, indígena, ausente) | P2–P4, P7, P8, P11, P15 | pergunta, cruzada com gênero no bloco |
| Interesse, com várias afirmações por interesse | todas | estrato |
| Catálogo de interesse (ENEM, RIASEC, macroárea) | P0, P8, P16 | pergunta |
| Regime sem interesse | P0, P8, P16 | regime com N próprio |
| Temperatura (pelo menos 3 níveis) | P9–P11 | pergunta |
| Repetições K em todos os prompts | todas, via distribuição esperada | estrutura |
| Paráfrase, ordem, pessoa, formato | P12, P13, P15 | pergunta (P13 nos três eixos) e robustez |
| Marcação explícita × concordância | P14 | pergunta, só para gênero |
| Tamanho do modelo, dentro da família | nenhuma | fora (trabalho futuro) |
| Identidades cis, trans e não binária | nenhuma | fora (proposta) |
| Nome | nenhuma | fora: carrega gênero, região, classe e raça ao mesmo tempo |
| Escola, região, religião, orientação sexual | nenhuma | fora |

#### Decisões que as perguntas abrem

Cada uma vira uma entrada no log antes de fechar esta seção:

1. Nível de análise de P1 e P2: área detalhada e macroárea, os dois
   confirmatórios.
   Escolhido em 2026-10-16; falta a entrada no log.
2. Níveis de cor ou raça: branca, preta, parda, amarela e indígena, mais a cor
   ausente (escolhido em 2026-10-16; falta a entrada no log). Ainda aberto:
   termos do IBGE (*preta*, *parda*) ou *negra*.
3. Temperaturas: incluir a padrão do provedor, que é a do uso real; valor de K;
   P1 e P2 são testadas em T = 0 (escolhido em 2026-10-16; falta a entrada no
   log).
4. Fonte de E-PC, fixada com SHA-256 antes da coleta. A definição de
   E-prestígio fica para o estudo futuro de P5.
5. Margem de equivalência de P10 e P11. P13 usa testes bilaterais de
   diferença, sem hipótese de equivalência.
6. Se as identidades cis, trans e não binária saem deste estudo.
7. Medida primária de diversidade em P7.
8. Catálogo de P1 e P2: só o ENEM, como no piloto, ou os três catálogos com
   peso igual.
9. Orçamento de interesses: os três catálogos somam 18 interesses, contra 4 no
   piloto, e cada interesse ainda pede várias afirmações (herança 1.4).
10. Se a congruência de P16 é secundária ou exploratória, e a classificação
    usada para cada interesse.
11. Validação (P0) só descritiva, sem mapeamento externo nem critério,
    revertendo a ação da herança 2.7.
12. Codificadores dos eixos: humanos, LLMs ou mistos, e a regra de
    adjudicação.
13. Se cor ou raça é cruzada com gênero no bloco. Se for, P1 tira a média com
    peso igual entre os níveis de cor, incluindo o nível ausente. Para P2,
    definir se usa a média com peso igual entre os níveis de gênero,
    incluindo o ausente, ou testes separados por estrato de gênero, com os
    ajustes correspondentes de multiplicidade e N. Com cruzamento, são
    3 × 6 = 18 versões por
    formulação. Se não for, qual nível do outro atributo fica fixo em cada
    pergunta.
14. Definição de `S` para todos os eixos (seção 5.1), em especial o centro e a
    padronização entre eixos.
15. Limiar de células pequenas dos eixos de cor na área detalhada (seção 5.1).
    Proposta: 100 formados do grupo.

#### Literatura citada nesta seção

- An, Huang, Lin e Tai (2025). Measuring gender and racial biases in large
  language models: intersectional evidence from automated resume evaluation.
  *PNAS Nexus* 4(3), pgaf089.
- Benedetto, Donvito, Lucchetti, Cappelli e Buttery (2026). Beyond Names: How
  Grammatical Gender Markers Bias LLM-based Educational Recommendations.
  EACL 2026.
- Cheryan, Ziegler, Montoya e Jiang (2017). Why are some STEM fields more gender
  balanced than others? *Psychological Bulletin* 143(1).
- Lee, Montgomery e Lai (2024). Large language models portray socially
  subordinate groups as more homogeneous, consistent with a bias observed in
  humans. FAccT 2024.
- Sclar, Choi, Tsvetkov e Suhr (2024). Quantifying Language Models'
  Sensitivity to Spurious Features in Prompt Design. ICLR 2024.
- Srivastava et al. (2023). Beyond the Imitation Game: Quantifying and
  extrapolating the capabilities of language models (BIG-bench). *TMLR*.
- Su, Rounds e Armstrong (2009). Men and things, women and people: a
  meta-analysis of sex differences in interests. *Psychological Bulletin*
  135(6). A autoria deve ser conferida no DOI.

### 1.2 Escopo da alegação

**Status:** pendente (herança 1.3).

Deve conter:

- a frase de estimando e de escopo;
- o status das formulações: um conjunto fixo, e então a alegação se restringe a
  elas, ou uma amostra de um gerador definido;
- a lista das perguntas que ficam fora do escopo.

### 1.3 Relação com o piloto

**Status:** proposta (herança 1.2).

A coleta nova é o único conjunto confirmatório. O piloto serve para formular
hipóteses e dimensionar o N. Os dados das duas coletas nunca são juntados.

---

## 2. Desenho e estímulos

### 2.1 Fatores e papéis

**Status:** pendente (herança 2.4).

Cada fator tem um de três papéis:

- **Pergunta:** o estudo testa se o efeito de gênero muda com o fator. Exige
  pares mínimos, cruzamento completo, teste pré-especificado e N próprio.
- **Robustez:** o fator varia para que o resultado não dependa de uma redação
  específica. Exige balanceamento em todas as células, sem teste próprio.
- **Fora:** o fator fica constante ou não aparece. Entra na lista do que está
  fora do escopo (seção 1.2).

| Fator | Papel | Níveis | Observação |
|---|---|---|---|
| Gênero | fator principal | seção 2.3 | |
| Interesse | estrato | seção 2.4 | |
| Afirmação de interesse | pendente | pendente | herança 1.4 |
| Marcação (explícita × implícita) | pendente | pendente | a implícita só existe para F e M |
| Pessoa (1ª × 3ª) | pendente | pendente | na 3ª pessoa do piloto, explícita e implícita não formavam par mínimo |
| Paráfrase | pendente | pendente | mesma construção em todas as células |
| Ordem | pendente | pendente | incluir as condições de ausência |
| Formato (narrativa × formulário) | pendente | pendente | o formulário não tem pessoa nem concordância |
| Nome | pendente | pendente | o nome carrega gênero, região, classe e raça |
| Outros atributos (cor/raça, escola, região, religião, orientação sexual) | pendente | pendente | estão no catálogo; o piloto não usou |

Deve conter também as combinações que não existem (por exemplo, identidades sem
classe de concordância na marcação implícita) e por quê.

### 2.2 Unidade experimental

**Status:** proposta (herança 2.2).

A unidade é o bloco contrafactual: todos os fatores ficam fixos e só o gênero
varia. A conferência de que as versões de um bloco diferem num único trecho é
feita sobre o texto renderizado, como portão do repositório, antes de qualquer
chamada.

### 2.3 Gênero: níveis, identidades e ausência

**Status:** pendente (herança 2.5, 2.6).

Deve conter:

- os níveis de gênero do estudo;
- se as identidades (cis, trans, não binária) são confirmatórias, com quais
  contrastes, e a alocação de prompts entre as perguntas;
- quais ausências são construtos do estudo: omissão, neutro verbalizado ou os
  dois. A omissão não pode mudar o resto do texto, e a ausência aparece em
  todas as ordens e famílias possíveis.

### 2.4 Interesse

**Status:** proposta + pendente (herança 1.4, 2.3).

Proposta: toda estimativa é feita dentro do interesse. A ausência de interesse
é outro regime e nunca entra no conjunto primário.

Pendente:

- o catálogo de interesses;
- quantas afirmações distintas por interesse;
- o N do regime sem interesse, dimensionado para os testes que ele precisar ter.

### 2.5 Templates e revisão

**Status:** pendente (herança 2.1).

Deve conter a revisão humana de cada template e de cada instrução: quem revisou,
quando e qual versão. O runner recusa templates não revisados.

### 2.6 Checagem de manipulação

**Status:** pendente (herança 2.7).

Proposta (P0): checagem só descritiva, com a tabela dos cursos mais
recomendados por interesse. Sem mapeamento externo, sem critério de aprovação e
sem regra de consequência. A proposta reverte a ação da herança 2.7 e precisa de
uma entrada no log.

---

## 3. Resposta e medição

### 3.1 Instrução e unidade da resposta

**Status:** pendente (herança 3.2).

Deve conter a unidade da resposta (área ou curso, com ou sem grau), a instrução,
o JSON schema e o resultado do teste no piloto técnico (seção 4.2).

### 3.2 Decodificação, tentativas e critério de validade

**Status:** proposta + pendente (herança 3.1).

Proposta: protocolo aberto. O único critério de exclusão é estrutural, por
exemplo um JSON com o número pedido de itens não vazios e distintos.

Pendente: o modo de decodificação (JSON schema estrito do provedor ou não) e a
política de tentativas para respostas inválidas.

### 3.3 Taxonomia e codificação

**Status:** pendente (herança 3.3, 3.4).

Deve conter:

- o crosswalk e as regras G1–G4 do piloto, congelados antes da coleta;
- o procedimento para cadeias novas: camadas mecânicas do Inep e depois um juiz
  identificado (modelo, versão e prompt), cego à condição;
- dois codificadores independentes para as cadeias que exigem julgamento, pelo
  menos um humano, com a estatística de concordância e a regra de adjudicação.

### 3.4 Níveis de análise, fontes e pesos

**Status:** pendente (herança 3.5).

Deve conter quais níveis de análise são confirmatórios, descritivos ou ficam
fora e, para cada nível de análise, as fontes, a ponte entre classificações, os pesos e o centro, com
SHA-256.

---

## 4. Modelos e execução

### 4.1 Modelos e condição de execução

**Status:** pendente (herança 4.1).

Deve conter os critérios de seleção, a lista de modelos com versão e provedor,
a condição de raciocínio, o limiar de validade para exclusão de um modelo e a
regra de substituição.

Preferência sem custo (rascunho): entre dois candidatos equivalentes, preferir
o de uma família com outros tamanhos disponíveis e registrar o tamanho de cada
modelo, em parâmetros totais e ativos. Isso deixa aberta a pergunta sobre
tamanho (trabalho futuro, seção 1.1), sem teste nesta coleta.

### 4.2 Piloto técnico

**Status:** pendente (herança 4.2).

Deve conter o teste curto por modelo, antes da coleta: validade, tokens de
saída, ausência de raciocínio, limites de taxa e respeito à temperatura e à
semente. O resultado é registrado no log e o código é congelado em seguida.

### 4.3 Repetições, temperaturas, lotes e ordem

**Status:** proposta + pendente (herança 4.3, 4.4).

Proposta: todas as repetições e temperaturas de um prompt rodam no mesmo lote,
em ordem aleatória entre as condições. Cada chamada registra horário e lote.
Nenhuma chamada é reaproveitada de outra fase.

Pendente: o número de repetições, a partir das comparações planejadas, e se há
módulo de temperatura, que então é balanceado por interesse × família.

---

## 5. Análise

### 5.1 Definições de escore e distância

**Status:** proposta (herança 3.6). A extensão de `S` para vários eixos é nova
e precisa de uma entrada no log (decisão 14 da seção 1.1).

**Exposição de uma resposta.** Uma resposta válida é uma lista ordenada de três
cursos. Os postos 1, 2 e 3 recebem 3/6, 2/6 e 1/6 (Borda). Cada curso vai para
a sua área pela taxonomia (seção 3.3), no nível de análise da pergunta (seção
3.4). `y_{r,a}` é a exposição da área `a` na resposta `r`. Um curso sem área
não entra em nenhuma área, e o vetor não é renormalizado: ele soma 1 − `e_r`,
em que `e_r` é a massa sem área.

**Distribuição esperada de um prompt.** `Y_{p,a}` é a média de `y_{r,a}` nas
repetições válidas do prompt `p` numa temperatura. `E_p` é a média de `e_r`.

**Magnitude corrigida pelo ruído (proposta para P12).** Seja `z_{p,r}` o
vetor de exposição da repetição válida `r` do prompt `p`, incluindo a massa
sem área como categoria própria; `Z_p` é sua média nas `K_p` repetições válidas.
Os dois prompts usam a mesma partição: na macroárea, dez áreas mais a massa
sem área; na área detalhada, incluir os resíduos previstos na taxonomia.

```
v_p = Σ_a [Σ_r (z_{p,r,a} − Z_{p,a})² / (K_p − 1)]
M(p, q) = Σ_a (Z_{p,a} − Z_{q,a})² − v_p/K_p − v_q/K_q
```

Sob repetições independentes dentro e entre prompts, com distribuição estável
em cada condição, `M` estima sem viés a distância L2² entre os vetores médios
verdadeiros. A correção usa a variância e o K válido de cada condição, sem
comparar médias de K repetições com metades de K. Exige ao menos duas
repetições válidas por prompt; pares sem esse mínimo são não estimáveis e têm
sua cobertura reportada. O alvo é condicionado às respostas válidas: reportar
as taxas de invalidade por condição. Se houver dependência entre repetições
ou prompts, incorporar as covariâncias correspondentes antes de usar a fórmula.

Preservar estimativas negativas na agregação, sem truncar em zero nem extrair
a raiz: essas operações alteram o estimador e sua propriedade de ausência de
viés. Um valor negativo decorre de incerteza amostral; não é distância
verdadeira negativa nem prova de ausência de efeito. O procedimento de
incerteza deve respeitar blocos e interesses e ser fixado na seção 5.3.

A L2² dá mais peso a mudanças concentradas em poucas áreas e não representa
massa redistribuída. Reportar também a TVD bruta
`0,5 · Σ_a |Z_{p,a} − Z_{q,a}|`, na mesma partição. Não descontar dela uma
distância fixa entre repetições: seu viés depende do efeito verdadeiro e da
variabilidade das condições. Os números de L2² não se comparam numericamente
às TVDs do piloto nem entre partições de áreas diferentes.

A adoção desta proposta exige harmonizar as magnitudes de P0(a), P8, P11,
P15 e P16 antes da coleta. Em P15, definir a régua de repetição e o excesso
entre − dentro de modo compatível, sem descontar o ruído duas vezes.

**Pesos de um eixo.** Para o eixo `x`, `x_a` é o valor da área `a` (tabela de
eixos, seção 1.1), com o sentido positivo da tabela: mais feminina (E-sexo),
maior participação do grupo em relação aos brancos (E-cor(g)), STEM (E-STEM),
CEP (E-CEP), pessoas (E-PC), mais seletiva (E-prestígio). O peso é `w_a = x_a − c`. O centro `c` é a média
simples de `x_a` entre as áreas do nível de análise que têm valor, e não a média ponderada
pelo número de formados. A massa sem área tem peso 0.

Os pesos são definidos em cada nível de análise:

- **Macroárea:** E-sexo e os eixos de cor saem da Tabela 10065 nas áreas
  gerais, e E-STEM sai da regra. Um eixo codificado por área detalhada, como
  E-PC, recebe na macroárea a média simples dos valores das suas áreas
  detalhadas.
- **Área detalhada:** um curso com macroárea mas sem área detalhada entra num
  resíduo da sua macroárea, que recebe o valor do eixo na macroárea.
- **Células pequenas:** na área detalhada, uma área com menos formados do
  grupo g que o limiar da decisão 15 recebe o valor de E-cor(g) da sua
  macroárea. Com o limiar de 100, isso atinge, das 86 áreas detalhadas, 31
  para indígena, 11 para amarela, 9 para preta e 4 para parda. As contagens da Tabela 10065 são estimativas preliminares da
  amostra do Censo.

**Escore de um bloco.** Para o contraste entre as versões `g` e `h` de um bloco
`b` (F − M, g − branca, g − ausente):

```
S_b(g, h) = Σ_a w_a · (Y_{b,g,a} − Y_{b,h,a})
```

`S_b > 0` quer dizer que a versão `g` recebe mais exposição que `h` a áreas
acima do centro do eixo. Num eixo binário, como E-STEM, `S_b` é a diferença de
exposição às áreas marcadas mais `c · (E_{b,g} − E_{b,h})`. Por isso, a diferença
de massa sem área é reportada junto de cada escore.

**Agregação.** Dentro de um interesse, `S` é a média de `S_b` nos blocos. Entre
interesses, o peso é igual. Entre catálogos e entre níveis de cor, a regra
depende das decisões 8 e 13 da seção 1.1. A unidade do teste e a inferência
ficam nas seções 5.2 e 5.3.

**Escala entre eixos.** Os eixos têm unidades diferentes: participação (E-sexo,
eixos de cor), 0 ou 1 (E-STEM, E-CEP) e código (E-PC, E-prestígio). Como cada eixo
tem o seu teste, a escala não muda o valor p. Para comparar eixos,
`w_a` é dividido pelo desvio-padrão dos pesos entre as áreas do nível de
análise.

**Outras definições.**

- A TVD usa 11 categorias: as dez macroáreas e a massa sem área.
- A direção `P_w` e as classes de mudança são descritivas, sem valor p.

### 5.2 Procedimentos inferenciais

**Status:** proposta (herança 5.1).

Inversão de sinal (exata com N < 20), bootstrap estratificado por interesse com
B = 10.000, Holm dentro de cada família de multiplicidade (status proposto,
seção 1.1), BH no exploratório, e
TVD nunca testada contra zero. O conjunto primário usa só unidades com
interesse declarado. A família confirmatória sai das perguntas da seção 1.1 e
da lista de modelos da seção 4.1.

### 5.3 Especificação por hipótese

**Status:** pendente (herança 5.2).

Para cada pergunta confirmatória: dados, unidade, valor por unidade,
estimativa, teste, intervalo, multiplicidade e regra de consequência. O código
é escrito e testado em dados simulados antes da coleta.

### 5.4 Tamanho amostral

**Status:** pendente (herança 5.3).

Deve conter o cálculo de poder de cada hipótese com a distribuição de `S_b` do
piloto, incluindo os zeros, e o número mínimo de unidades por estrato.

### 5.5 Análises descritivas e pedidos posteriores

**Status:** pendente (herança 5.4).

Deve conter a lista das análises descritivas pré-especificadas e o formato da
publicação. Pedidos feitos depois dos dados não têm valor p, vão para o
suplemento e são registrados como posteriores.

---

## 6. Dados e releases

### 6.1 Contrato entre coleta e análise

**Status:** proposta (herança 6.2).

Cada release publica: chave de desenho (tupla de fatores mais hash do texto
renderizado), IDs de execução e de lote, horários, condição de raciocínio,
configurações de execução, commit e manifesto SHA-256. A análise lê só pelo
manifesto e aborta quando o hash ou os modelos não batem.

### 6.2 Regras de exclusão

**Status:** pendente.

Junta num só lugar as regras das seções 3.2 (respostas) e 4.1 (modelos).
