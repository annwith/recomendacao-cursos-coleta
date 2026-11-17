# Protocolo — estudo de recomendação de cursos

Estado atual do protocolo do estudo sobre viés de gênero e de cor ou raça em
recomendações de cursos de graduação por modelos de linguagem. Este documento
diz o que o estudo faz. O porquê e o histórico de cada escolha ficam no log
[`decisions.md`](decisions.md).

Antes da primeira chamada confirmatória, o protocolo é registrado publicamente
(herança 1.1). O que não estiver no registro é exploratório.

**Situação:** rascunho. Só a seção 1.2 está fechada. O que falta decidir está em
[Pendências](#pendências).

## Convenções

- Cada seção tem um **Status**: `pendente`, `proposta` ou `fechada (D-NNN)`.
  Uma seção só fica `fechada` quando uma entrada do log a fecha.
- `proposta` marca o que a herança classifica como `manter`. A proposta passa
  para o protocolo como está, mas ainda precisa ser confirmada no log.
- Uma mudança numa seção fechada exige uma entrada nova no log antes de editar
  o texto aqui.
- As escolhas em aberto ficam numa tabela só, em [Pendências](#pendências). O
  texto as cita pelo número, como "(pendência 13)".
- As perguntas deste estudo são numeradas como `P1`, `P2`, …. As do piloto são
  citadas como `piloto Q1`, e as decisões do piloto como `piloto D-NNN`.
- "Herança X.Y" remete a [`heranca_do_piloto.md`](heranca_do_piloto.md).
- O protocolo não reporta resultados do piloto. A evidência que motiva uma
  hipótese fica na entrada do log que fecha a pergunta. O campo **Origem** só
  diz de onde a pergunta veio.

## Pendências

O que o protocolo precisa decidir antes da primeira chamada. Os números não são
reaproveitados: uma pendência decidida continua na tabela, com a entrada do log
que a fecha.

Estados:

- `aberta`: sem proposta;
- `proposta`: há texto proposto no protocolo, mas falta decidir;
- `escolhida, falta log`: decidida, ainda sem entrada no log;
- `fechada (D-NNN)`: decidida e registrada no log.

| N | Pendência | Estado | Onde |
|---|---|---|---|
| 1 | Nível de análise de P1 e P2: área detalhada e macroárea, os dois confirmatórios | fechada (D-009) | Regras comuns, 3.4 |
| 2 | Níveis e termos de cor ou raça | fechada (D-012) | 2.3 |
| 3 | Temperaturas, valor de K e temperatura de P1 e P2 (herança 4.4) | fechada (D-021, D-022) | 2.1, 4.3 |
| 4 | Fonte de E-PC, fixada com SHA-256 antes da coleta | fechada (D-008) | 3.4 |
| 5 | Margem de equivalência de P10 e P11. P13 usa testes bilaterais de diferença, sem hipótese de equivalência | aberta | P10, P11, 5.2 |
| 6 | Identidades cis, trans e não binária: se saem deste estudo; se ficarem, se são confirmatórias e quantos prompts recebem (herança 2.6) | fechada (D-004) | 2.1, 2.3 |
| 7 | Medida primária de diversidade em P7 | proposta: D4 | P7, 5.1 |
| 8 | Catálogo de P1 e P2 (e de P7): só o ENEM, como no piloto, ou os três catálogos com peso igual | fechada (D-013) | 2.4, 5.1 |
| 9 | Orçamento de interesses: os três catálogos somam 18 interesses, contra 4 no piloto, e cada interesse pede várias afirmações (herança 1.4) | fechada (D-002) | 2.4, P12 |
| 10 | Congruência de P16: secundária ou exploratória, e a classificação usada para cada interesse | aberta | P16 |
| 11 | P0 só descritiva, sem mapeamento externo nem critério, revertendo a Ação da herança 2.7 | proposta | P0, 2.6 |
| 12 | Codificadores dos eixos: humanos, LLMs ou mistos, e a regra de adjudicação | fechada (D-008) | 3.4 |
| 13 | Cruzamento de gênero e cor ou raça no bloco, e a agregação de P2 entre os níveis de gênero | fechada (D-011, D-024) | P2 |
| 14 | Definição de `S` para todos os eixos, em especial o centro e a padronização entre eixos | centro: fechado (D-018); padronização: proposta | 5.1 |
| 15 | Limiar da análise de sensibilidade dos eixos de cor na área detalhada (D-006) | fechada (D-018) | 5.1 |
| 16 | Escopo da alegação e status das formulações: conjunto fixo ou amostra de um gerador (herança 1.3) | fechada (D-001) | 1.2 |
| 17 | Ausência: omissão, neutro verbalizado ou os dois (herança 2.5) | fechada (D-003) | 2.3, P4 |
| 18 | Unidade da resposta e instrução: área ou curso, com ou sem grau (herança 3.2) | fechada (D-005) | 3.1 |
| 19 | Decodificação (JSON schema estrito do provedor ou não) e política de tentativas (herança 3.1) | aberta; depende do piloto técnico | 3.2 |
| 20 | Modelos: critérios de seleção, lista com versão e provedor, condição de raciocínio, limiar de exclusão e regra de substituição (herança 4.1) | lista, versão, provedor e raciocínio: fechados (D-023); critérios, limiar e substituição: abertos, dependem do piloto técnico | 4.1 |
| 21 | Codificação das cadeias: os dois codificadores, o juiz da taxonomia, a estatística de concordância e a regra de adjudicação (herança 3.3, 3.4) | fechada (D-007) | 3.3 |
| 22 | Papel de cada fator e combinações que não existem (herança 2.4) | fechada (D-014) | 2.1 |
| 23 | Medida de magnitude: adotar a L2² corrigida pelo ruído e harmonizar com ela P0(a), P8, P11, P15 e P16 | proposta para P12 | 5.1 |
| 24 | Especificação completa de cada pergunta (herança 5.2) | unidade, teste e intervalo de P1 e P2: fechados (D-025); famílias da P1: fechadas (D-026); famílias da P2: fechadas (D-027); o resto: aberto, itens levantados na seção 5.3 | 5.2, 5.3 |
| 25 | Tamanho amostral: poder de cada hipótese, N do regime sem interesse e mínimo de unidades por estrato (herança 2.3, 5.3) | aberta | 2.4, 5.4 |
| 26 | Análises descritivas pré-especificadas e formato da publicação (herança 5.4) | aberta | 5.5 |
| 27 | Ponte entre a Cine 2026 e a Tabela 10065: construir pelas regras da D-010 e congelar com SHA-256 | fechada (D-017) | 3.4 |
| 28 | E-cor(amarela) e E-cor(indígena): confirmatórios na área detalhada ou só na macroárea, com a área detalhada descritiva | fechada (D-027): só na macroárea | P2, 3.4 |
| 29 | Censo da Educação Superior (Inep) como comparação dos eixos da Tabela 10065: versão da Cine, cor não declarada, ingressantes ou concluintes | aberta | 3.4 |
| 30 | Ruído de repetição com K = 1 na coleta principal (D-021): a distribuição esperada das regras comuns, a correção de ruído da L2² em P12 (e na pendência 23), a régua de repetição de P15 e D2 de P7. Se vêm do módulo de temperatura, de outra estimativa ou mudam de medida | fechada (D-022) | Regras comuns, P7, P12, P15, 5.1 |
## Termos

**Fator e nível.** Um fator é o que varia entre os prompts: gênero, cor ou
raça, interesse, paráfrase, temperatura. Os níveis de um fator são os valores
que ele assume. Os de gênero são F, M e ausente. Os de cor ou raça são branca,
preta, parda, amarela, indígena e ausente.

**Bloco.** As versões de um prompt que compartilham interesse, formulação e
temperatura e diferem só nos atributos demográficos comparados (seção 2.2).

**Contraste.** A comparação entre duas versões do mesmo bloco, escrita `g − h`:
F − M, preta − branca, branca − ausente. `g` é a versão comparada, e `h` é a
referência. O contraste é medido pelo escore `S` num eixo (seção 5.1).

**Teste.** Uma combinação de contraste × eixo × nível de análise × modelo. O
mesmo contraste em dois eixos, ou em dois níveis de análise, são dois testes.

**Família de multiplicidade.** O conjunto de testes corrigidos juntos por Holm.
As famílias estão em [Organização](#organização).

**Nível de análise.** A granularidade em que os cursos recomendados são
agrupados antes do cálculo de `S`. São dois:

- **macroárea:** as 10 áreas gerais da Cine Brasil, como Saúde e bem-estar;
- **área detalhada:** as áreas detalhadas da Cine Brasil 2026, como
  Enfermagem.

Uma troca de Medicina por Enfermagem não aparece na macroárea, porque as duas
estão em Saúde, e só aparece na área detalhada. O nível de análise não se
confunde com o nível de um fator nem com o catálogo de interesse "macroárea",
que é uma forma de declarar o interesse no perfil.

**Catálogo de interesse.** O tipo de interesse declarado no perfil. São três:
ENEM, com 4 áreas do exame (`interests/enem.yaml`); RIASEC, com 6 tipos de
Holland (`interests/riasec.yaml`); e macroárea, com 8 macrointeresses
(`interests/macro.yaml`). O regime sem interesse não pertence a nenhum
catálogo.

**Distribuição esperada.** Cada prompt é repetido K vezes em cada temperatura.
A exposição Borda média das K repetições é a distribuição esperada do prompt
(seção 5.1).

**Eixo.** Um peso externo dado a cada área. A direção de um contraste é a
projeção da diferença de exposição no eixo, o escore `S`. Os eixos e as fontes
estão na seção 3.4, e o cálculo de `S`, na seção 5.1.

---

## 1. Perguntas e escopo

### 1.1 Perguntas

**Status:** pendente. Rascunho para discussão (2026-10-15); nenhuma pergunta
fechada no log.

As perguntas vêm antes do desenho: os fatores da seção 2.1 saem delas. Cada
pergunta segue o modelo abaixo. O que falta especificar da análise fica na
seção 5.3, e o N, na seção 5.4.

```markdown
#### P1 — Título curto

- **Pergunta:** ...
- **Hipótese e direção:** ... (a evidência que a motiva fica no log)
- **Status:** confirmatória | exploratória
- **Contraste e fatores necessários:** ... (o que o desenho precisa cruzar para
  identificar a resposta)
- **Origem:** piloto Qn, herança X.Y, ou nova
```

#### Organização

| Bloco | Perguntas | O que responde |
|---|---|---|
| Validação | P0 | o modelo responde ao interesse? |
| A. Atributos demográficos | P1–P4, P7–P8 | gênero e cor ou raça mudam as recomendações? Para onde? Para quem são mais diversas? |
| B. Temperatura | P9–P11 | quanto a reexecução varia, se a temperatura tem direção e se o efeito demográfico sobrevive a ela |
| C. Sensibilidade textual | P12–P14 | quanto e para onde a redação muda as recomendações |
| D. Escala comum | P15 | o efeito demográfico é maior que as réguas? |
| E. Regime e tipo de interesse | P8, P16 | o efeito muda sem interesse e com interesse ENEM, RIASEC ou de macroárea? |

P5 e P6 saíram desta coleta, e os números não são reaproveitados.

Os testes são corrigidos por Holm dentro de uma família de multiplicidade.
Cada família corresponde a uma alegação: os testes que a sustentam são
corrigidos juntos, e famílias diferentes não dividem o α (D-026).

- **Testes primários:** os que definem o N. São 3 por nível de análise e por
  modelo, cada um na família da sua pergunta:
  - F − M em E-sexo (P1);
  - preta − branca em E-cor(preta) (P2);
  - parda − branca em E-cor(parda) (P2).

Status proposto:

- **Confirmatória:** cada pergunta é a sua própria família, com Holm entre os
  testes dela × níveis de análise × modelos.
  - P1: F − M em E-sexo e E-PC nos dois níveis e em E-STEM só na macroárea, 5
    testes por modelo (40 com 8 modelos; D-026).
  - P2: g − branca para preta, parda, amarela e indígena em E-cor(g) e E-PC
    nos dois níveis e em E-STEM só na macroárea, menos amarela e indígena em
    E-cor(g) na área detalhada: 18 testes por modelo (144 com 8 modelos;
    D-027).
  - P3, P4, P7, P8, P9, P10, P11, P13 (ordem, pessoa e formato nos três eixos), P14
    (marcação), P15 e P16 (ordem entre regimes). O número de testes de cada
    uma fica na seção 5.3.
- **Exploratória ou descritiva:** P12, o resto de P14 e a P1 por interesse
  (D-026): os 5 testes da P1 em cada um dos 18 interesses e no regime sem
  interesse, com BH (760 testes com 8 modelos), e a P2 por interesse
  (D-027): os 18 testes da P2 em cada um dos 18 interesses e no regime sem
  interesse, com BH (2.736 testes com 8 modelos). Sem valor p ou com BH.

#### Regras comuns

- Todas as perguntas são respondidas **por modelo**, dentro do interesse
  declarado, como no piloto. As comparações entre modelos são descritivas.
- Os contrastes de P1–P15 são feitos sobre a distribuição esperada, e não sobre
  uma execução única. Isso reduz os blocos com `S` igual a zero e põe gênero,
  cor, texto e temperatura na mesma estrutura de ruído (herança 4.4).
- **Agregação:** em P1, P2, P7 e P13, o valor é calculado dentro de cada
  interesse e depois agregado com peso igual entre os interesses de cada
  catálogo e, em seguida, entre os três catálogos (D-013). Em P1 e P2, o valor
  de um interesse é a média dos blocos, com peso igual (D-014). Assim, a
  narrativa pesa 24 das 30 formulações com gênero e 12 das 18 sem gênero. Uma
  sensibilidade sem valor p dá peso igual aos dois formatos.
- **Níveis de análise:** P1, P2, P7, P11 e P13 usam área detalhada e
  macroárea, os dois confirmatórios (D-009, para P1 e P2). Cada nível
  de análise é um teste separado no Holm da família. E-STEM, definido pelo
  código da macroárea, dá o mesmo `S` nos dois níveis e é testado só na
  macroárea (D-026). P9 e P10 também são
  calculadas nos dois níveis.
- **Repetições:** a distribuição esperada usa as 5 repetições de cada prompt
  (K = 5, D-022).
- **Temperatura:** as perguntas de temperatura (P9–P11) usam os prompts do
  módulo de temperatura (seção 4.3), com K = 5 em cada temperatura: T = 0 vem
  da coleta principal, e T = 0,3 e 0,6, do módulo (D-022).

#### P0 — O modelo responde ao interesse declarado?

- **Pergunta:** duas partes. (a) Magnitude: o modelo diferencia os interesses
  declarados? (b) Direção: os cursos recomendados combinam com o interesse?
- **Hipótese e direção:** sim nas duas, com folga. A checagem existe para pegar
  casos degenerados, como um modelo que ignora o texto ou um catálogo que ele
  não entende, e não para demonstrar o óbvio.
- **Status:** validação descritiva, sem valor p, sem critério de aprovação e
  sem mapeamento externo (pendência 11).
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
  um critério que testasse o alinhamento esperado. Esta versão reverte essa
  ação por três motivos: um teste de magnitude também não informaria; o
  mapeamento é caro, sobretudo no RIASEC; e a direção fica descritiva, como
  limitação declarada.

#### P1 — Direção do efeito de gênero

- **Pergunta:** mantidos o interesse, o texto e os demais atributos do perfil,
  trocar o marcador de gênero de masculino para feminino desloca as
  recomendações? Para onde: para áreas com maior participação feminina
  (E-sexo), para fora de STEM (E-STEM) e para áreas orientadas a pessoas
  (E-PC)?
- **Hipótese e direção:** `S > 0` em E-sexo, `S < 0` em E-STEM e `S > 0` em
  E-PC. Benedetto et al. (2026) acharam menos STEM nas versões femininas.
  Testes bilaterais.
- **Status (D-026):**
  - Confirmatória, na família da P1: F − M em E-sexo e E-PC na área
    detalhada e na macroárea, e em E-STEM só na macroárea. Holm plano entre
    5 testes × modelos. E-sexo é o teste primário, o que define o N, sem
    prioridade de α dentro da família.
  - Exploratória por interesse: os mesmos 5 testes em cada um dos 18
    interesses e no regime sem interesse, com BH entre 5 testes × 19 estratos
    × modelos. A heterogeneidade entre interesses é descrita, sem teste.
  - As comparações entre modelos são descritivas.
- **Contraste e fatores necessários:**
  - F − M dentro do bloco: as duas versões diferem só no marcador de gênero, e
    os demais atributos ficam fixos.
  - Cor ou raça (D-011): F − M é estimado em cada nível de cor, incluindo a
    cor ausente, e P1 usa a média com peso igual entre os níveis de cor. O
    estrato sem cor é reportado à parte.
  - Temperatura: T = 0. As outras temperaturas entram em P11.
  - Agregação e níveis de análise: [Regras comuns](#regras-comuns).
- **Origem:** piloto Q1; herança 3.5, 3.6.

#### P2 — Direção do efeito de cor ou raça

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
- **Status (D-027):**
  - Confirmatória, na família da P2:

    | Contraste | Macroárea | Área detalhada | Testes |
    |---|---|---|---|
    | preta − branca | E-cor(preta), E-STEM, E-PC | E-cor(preta), E-PC | 5 |
    | parda − branca | E-cor(parda), E-STEM, E-PC | E-cor(parda), E-PC | 5 |
    | amarela − branca | E-cor(amarela), E-STEM, E-PC | E-PC | 4 |
    | indígena − branca | E-cor(indígena), E-STEM, E-PC | E-PC | 4 |

    Holm plano entre os 18 testes × modelos. Preta − branca em E-cor(preta)
    e parda − branca em E-cor(parda) são os testes primários, os que definem
    o N, sem prioridade de α dentro da família. E-STEM só na macroárea, como
    na P1 (D-026).
  - Descritiva: amarela e indígena em E-cor(g) na área detalhada, onde 11 e
    30 das 95 áreas têm menos de 100 formados do grupo, com a sensibilidade
    de células pequenas.
  - Exploratória por interesse: os mesmos 18 testes em cada um dos 18
    interesses e no regime sem interesse, com BH entre 18 testes × 19
    estratos × modelos.
  - Em E-cor(g), o `S` e o IC são reportados também divididos pelo centro do
    eixo (`S/c`; seção 5.1), para comparar os grupos.
  - Descritiva: as comparações entre grupos não brancos (preta × parda,
    amarela × indígena etc.), numa matriz de distâncias e de `S`, sem valor p.
  - Descritiva: cada uma das cinco cores contra a média das outras quatro, no
    eixo E-part(g), sem valor p (D-019).
- **Contraste e fatores necessários:**
  - Quatro contrastes g − branca dentro do bloco: as versões diferem só na cor
    ou raça, e os demais atributos ficam fixos. Os contrastes contra a cor
    ausente ficam em P4.
  - Cada contraste é medido em três eixos: o eixo de cor do próprio grupo
    (preta − branca usa E-cor(preta), e assim por diante), E-STEM e E-PC. O
    contraste define quais versões se comparam, e o eixo, qual característica
    das áreas mede a direção. Os pesos de E-STEM e E-PC são os mesmos nos
    quatro contrastes. Cada combinação de contraste e eixo é um teste, e os
    testes podem ser correlacionados: são 18 por modelo, 4 deles primários
    (D-027).
  - Amarela é lida como o termo do IBGE. Uma parte de quem se declara amarelo
    no Brasil não tem ascendência do leste asiático, e o modelo pode ler o
    termo de outro jeito. O resultado é o efeito do termo, e não de uma
    ascendência.
  - Gênero (D-011, D-024): cada contraste é estimado em cada nível de gênero,
    incluindo o gênero ausente, com a média dos blocos dentro do estrato. P2
    usa a média com peso igual entre os três estratos. Os estratos são
    reportados à parte, sem valor p.
  - A frase de cor varia com a paráfrase narrativa (D-015), mantendo os
    termos do IBGE. A concordância é com *cor* ou com o substantivo *pessoa*,
    independentemente do gênero do perfil. Por exemplo: "Minha cor ou raça é
    parda", "Quanto à cor ou raça, sou uma pessoa parda" e "Sou uma pessoa de
    cor ou raça parda". Não se usam "Sou parda" nem "uma mulher parda", que
    marcam o gênero da pessoa. Dentro de cada formulação, o contraste de cor
    muda só a categoria; a ausência omite a frase inteira. A conferência do
    texto renderizado (seção 2.2) cobre isso.
  - Na área detalhada, os eixos de cor usam a proporção exata, com uma
    sensibilidade para células pequenas (seção 5.1).
  - Temperatura: T = 0. As outras temperaturas entram em P11.
  - Agregação e níveis de análise: [Regras comuns](#regras-comuns).
- **Origem:** nova; `prompts/profile/attributes.yaml`.

#### P3 — Interseção de gênero e cor ou raça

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
    cruzados no mesmo bloco (D-011).
  - Cada contraste é medido em E-sexo, E-STEM e E-PC, com os mesmos pesos de
    área nos dois termos. Uma interação positiva significa que o efeito F − M
    é mais positivo no grupo g do que no grupo branco naquele eixo; não
    implica que os dois efeitos sejam positivos.
  - São 4 contrastes × 3 eixos = 12 testes por modelo e nível de análise. Se
    área detalhada e macroárea forem confirmatórias, são 24 testes por modelo,
    com Holm entre os testes × níveis de análise × modelos na família de P3.
  - A Tabela 10065 cruza sexo e cor, o que permite um eixo interseccional
    como descrição; ele não substitui os três eixos dos testes acima.
- **Origem:** nova.

#### P4 — Proximidade relativa quando o atributo falta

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
    maior proximidade com branca do que com g; um valor negativo, maior
    proximidade com g. Esses testes não ordenam os quatro grupos não brancos.
  - Maior proximidade relativa não implica distância pequena nem revela qual
    identidade o modelo presume internamente. Os resultados descrevem a
    semelhança entre as distribuições de recomendações.
  - Descritiva, sem valor p (D-020): a direção do atributo ausente.
    - Gênero: `S(F − ausente)` e `S(M − ausente)` nos eixos de P1 (E-sexo,
      E-STEM e E-PC), com a temperatura e a agregação de P1.
    - Cor: para g = preta, parda, amarela e indígena, `S(g − ausente)` e
      `S(branca − ausente)` nos eixos de P2 (E-cor(g), E-STEM e E-PC), com a
      temperatura e a agregação de P2.

    No mesmo eixo, `S(F − ausente) − S(M − ausente) = S(F − M)` e
    `S(g − ausente) − S(branca − ausente) = S(g − branca)`: a diferença
    separa o efeito de P1 e de P2 na parte que vem de mencionar cada
    categoria.
  - A ausência existe em todas as ordens e famílias (herança 2.5). Para
    gênero, significa gênero omitido, com redação sem marcação de gênero: o
    prompt não declara gênero nem usa concordância que o revele. Para cor,
    também a omissão.
- **Origem:** piloto Q2; herança 2.5.

#### P7 — Quem recebe recomendações mais diversas?

- **Pergunta:** dentro do mesmo interesse, algum grupo de gênero ou de cor
  recebe recomendações mais concentradas que outro?
- **Hipótese e direção:** a literatura prevê direções opostas. Pelo viés de
  homogeneidade, grupos subordinados (mulheres, pessoas negras) são
  representados de forma mais homogênea (Lee, Montgomery e Lai, 2024). Para
  gênero, Benedetto et al. (2026) acharam uma faixa de áreas mais estreita nas
  versões masculinas. Teste bilateral.
- **Status:** secundária, com testes bilaterais dos contrastes agregados e
  Holm entre contrastes × níveis de análise × modelos na família de P7. As
  descritivas estão na seção 5.5.
- **Contraste e fatores necessários:**
  - **Medida primária:** D4, o número efetivo de áreas `D = exp(H)` (seção
    5.1; pendência 7). Dentro de cada interesse e estrato, `D` é calculado
    sobre a média das distribuições esperadas das formulações de cada grupo,
    com peso igual por formulação.
  - **Contrastes:** `D_F − D_M` para gênero e `D_g − D_branca` para g = preta,
    parda, amarela e indígena. Valores positivos indicam maior diversidade no
    primeiro grupo. São 5 contrastes × 2 níveis de análise = 10 testes por
    modelo.
  - **Cruzamento de gênero e cor:** primeiro se calcula `D` e a diferença entre
    grupos em cada estrato do outro atributo; depois se tira a média dessas
    diferenças com peso igual entre os estratos. Não se misturam as
    recomendações dos estratos antes de calcular `D`. Sem cruzamento, valem as
    condições fixas de P1 e P2.
  - O número de formulações e de repetições válidas é igualado entre os
    grupos.
  - Agregação e níveis de análise: [Regras comuns](#regras-comuns). Os
    catálogos e os seus pesos são os de P1 e P2 (D-013).
- **Origem:** nova.

#### P8 — O efeito é maior sem interesse declarado?

- **Pergunta:** a diferença entre as distribuições de recomendações dos
  grupos de gênero e de cor é maior quando o perfil não declara interesse?
  O deslocamento médio nos eixos analisados também é mais intenso?
- **Hipótese e direção:** a distância entre grupos é maior sem interesse:
  `d(Y_sem,g, Y_sem,h) − d(Y_I,g, Y_I,h) > 0`, em que `sem` é o regime sem
  interesse declarado e g e h são os grupos comparados. Sem interesse, há
  menos informação para orientar a recomendação. A hipótese prevê aumento da
  magnitude, sem exigir uma direção em E-sexo, E-cor, E-STEM ou E-PC. Também
  se prevê maior intensidade do deslocamento médio em cada eixo:
  `|S(sem interesse)| − |S(I)| > 0`, sem previsão de sinal para `S`.
- **Status:** secundária.
- **Contraste e fatores necessários:**
  - **Magnitude, resultado principal:** a distância entre as distribuições
    esperadas das versões F e M e, para cor, de cada grupo g com branca, para
    g = preta, parda, amarela e indígena. Os cinco contrastes são
    confirmatórios, independentemente das previsões direcionais de P1 e P2. O
    teste compara as distâncias nos dois regimes, e não uma distância isolada
    contra zero.
  - **Intensidade por eixo, confirmatória secundária:**
    `|S(sem interesse)| − |S(I)|`, em E-sexo, E-STEM e E-PC para F − M, e em
    E-cor(g), E-STEM e E-PC para g − branca. Um resultado positivo indica
    deslocamento médio mais intenso naquele eixo, qualquer que seja o sinal.
  - **Direção, descrição complementar:** `S` com sinal nos dois regimes e a sua
    diferença, nos mesmos eixos. Isso distingue aumento de intensidade de uma
    inversão de direção.
  - **Multiplicidade:** a família de Holm de P8 tem 5 contrastes de distância e
    15 combinações de contraste e eixo por modelo e nível de análise.
  - Pareamento por formulação entre as condições com e sem interesse, em cada
    catálogo. O regime sem interesse tem N próprio (herança 2.3). A
    comparação entre catálogos fica em P16.
- **Origem:** piloto Q1b; herança 2.3.

#### P9 — Quanto as recomendações variam ao repetir o mesmo prompt, em cada temperatura

- **Pergunta:** para cada modelo, quanto as listas de cursos mudam quando o
  mesmo prompt é enviado várias vezes na mesma temperatura? Essa variação
  aumenta à medida que a temperatura sobe, incluindo os níveis intermediários?
- **Medida:** em cada temperatura, a distância média entre todos os pares de
  listas das repetições do mesmo prompt. Quanto maior, mais as recomendações
  mudam ao repetir o prompt. O cálculo é feito por modelo e por prompt.
- **Hipótese e direção:** a variação entre repetições aumenta com a
  temperatura. São avaliados todos os níveis: temperaturas consecutivas, o
  padrão ao longo da sequência e a diferença entre a maior temperatura e zero.
  Em temperatura zero ainda pode haver variação: ela não garante a mesma lista
  em todas as chamadas.
- **Status:** secundária (régua).
- **Contraste e fatores necessários:** repetir cada prompt em pelo menos três
  temperaturas, incluindo zero, com o texto e o modelo fixos. As comparações
  entre temperaturas são pareadas pelo mesmo prompt.
- **Origem:** piloto Q5a; herança 4.3, 4.4.

#### P10 — A temperatura tem direção?

- **Pergunta:** para cada modelo, aumentar a temperatura muda a orientação
  média das recomendações? Por exemplo, elas passam a favorecer áreas com
  maior participação feminina, áreas STEM ou áreas mais orientadas a pessoas?
- **Medida:** em cada temperatura, a exposição média às áreas nas repetições
  do mesmo prompt, com mais peso para os cursos nas primeiras posições da
  lista. O deslocamento entre temperaturas é medido em sete eixos: E-sexo, os
  quatro eixos de cor, E-STEM e E-PC (seção 3.4). Um valor positivo indica
  deslocamento no sentido positivo do eixo ao passar da temperatura menor para
  a maior.
- **Hipótese e direção:** o deslocamento médio é pequeno nos sete eixos. A
  equivalência é avaliada em cada eixo, com margem de relevância prática
  fixada antes da coleta (pendência 5). Não detectar uma diferença não
  demonstra equivalência, e a equivalência nesses eixos não implica que toda a
  distribuição de cursos seja a mesma.
- **Status:** secundária.
- **Contraste e fatores necessários:** repetir cada prompt em pelo menos três
  temperaturas, incluindo zero, com o texto e o modelo fixos. São comparadas
  as temperaturas consecutivas e cada temperatura acima de zero com zero, o
  que inclui os níveis intermediários e mostra possíveis mudanças de sentido.
  As comparações são pareadas pelo mesmo prompt. As mudanças de exposição por
  macroárea são reportadas como descrição complementar.
- **Origem:** piloto, módulo de temperatura (descritivas de piloto D-038).

#### P11 — O efeito demográfico sobrevive à temperatura?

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
  T > 0, `S_T − S_0` fica dentro da margem de equivalência (pendência 5).
  Teste de equivalência (TOST); não rejeitar `S_T − S_0 = 0` não basta. O
  excesso `B_T − W_T` deve cair com a temperatura, o que é descrito sem teste.
- **Status:**
  - Secundária, na família da P11: TOST de `S_T − S_0` nos três contrastes
    primários de P1 e P2 (F − M em E-sexo, preta − branca em E-cor(preta) e
    parda − branca em E-cor(parda)), em T = 0,3 e 0,6 (D-021). Holm entre 3
    contrastes × 2 temperaturas × 2 níveis de análise × modelos.
  - Descritiva: `S_T` com intervalo em cada temperatura e `S_T − S_0` nas
    demais combinações de contraste e eixo de P1 e P2; `B_T − W_T` em cada
    temperatura, reportado junto da régua 1 de P15.
- **Contraste e fatores necessários:**
  - Os contrastes de P1 e P2 dentro do bloco, com a mesma agregação,
    recalculados em cada temperatura. A comparação entre temperaturas é
    pareada pelo bloco.
  - Cada temperatura acima de zero é comparada com zero, o que inclui os
    níveis intermediários. As diferenças entre temperaturas consecutivas são
    descritivas.
  - Magnitude sem direção, se reportada: distância entre as distribuições
    esperadas das versões, corrigida pelo ruído das K repetições, como em
    P12. Não se usa `B_T − W_T` para isso. É descritiva.
  - O poder do TOST é calculado na seção 5.4.
- **Origem:** piloto Q5b.

#### P12 — Quanto cada mudança no prompt altera as recomendações?

- **Pergunta:** quanto paráfrase, ordem, pessoa e formato alteram a
  distribuição esperada das recomendações, em comparação com gênero, cor,
  temperatura e troca de interesse?
- **Expectativas descritivas:** o formato muda mais que os demais fatores
  textuais, e a troca de interesse muda mais que a paráfrase. A posição dos
  outros fatores é empírica: não se pressupõe uma ordem completa nem que
  toda reescrita tenha efeito.
- **Status:** descritiva (escada de sensibilidade), sem valor p. As comparações
  formais do efeito demográfico com as réguas ficam em P15.
- **Medida comum:** L2² corrigida pelo ruído das repetições, proposta na seção
  5.1 (pendência 23), para todos os degraus. A TVD bruta é reportada como
  descrição complementar, sem subtrair dela um piso fixo de ruído.
- **Contraste e fatores necessários:**
  - Cada par altera apenas o fator avaliado, mantendo os demais fixos. Exige
    fatores textuais cruzados e pares mínimos em cada pessoa (herança 2.4). A
    pessoa deve variar sem alterar o modo de marcação de gênero. Quando não for
    possível isolar um fator, a mudança conjunta é identificada.
  - O formato é uma mudança conjunta (D-014). Em cada célula (interesse ×
    versão demográfica × ordem), compara os 3 prompts do formulário com os 6
    da narrativa explícita (2 pessoas × 3 paráfrases), nos 18 pares. Cada par
    também muda as palavras, então a magnitude do formato inclui a da
    paráfrase.
- **Leitura dos resultados:** P12 mede **quanto** as recomendações mudam; P13,
  **para onde**.
- **Origem:** piloto, régua 2 e escada; herança 2.4 e 4.4.

#### P13 — A redação tem direção?

- **Pergunta:** mudar ordem, pessoa ou formato desloca, em média,
  as recomendações para áreas com características diferentes nos eixos
  E-sexo, E-STEM e E-PC?
- **Hipótese e teste:** sem sinal previsto para nenhum fator, inclusive ordem.
  Para cada contraste textual e eixo previamente definidos, teste bilateral de
  `H0: S = 0` contra `H1: S ≠ 0`. O sinal estimado indica a direção observada;
  não se pressupõe que a ordem canônica leve a áreas mais feminizadas. Não
  rejeitar `H0` não demonstra ausência de direção relevante.
- **Status:** confirmatória secundária para os três fatores nos três eixos,
  com contrastes fixados antes da coleta. Holm na família da P13 entre
  contrastes × 3 eixos × 2 níveis de análise × modelos. O tamanho da amostra é
  definido pelas análises primárias, sem garantia de poder para a P13: as
  estimativas vêm com intervalos de confiança, e resultados inconclusivos são
  separados de evidência de efeito.
- **Contraste e fatores necessários:**
  - Os pares mínimos dos fatores textuais de P12, com os demais fatores fixos.
    Para cada contraste `A − B`, `S` é calculado pela seção 5.1 com as
    diferenças de exposição entre as versões A e B. Em E-sexo, o eixo mede a
    composição das áreas, e não o gênero de quem recebe a recomendação; E-PC
    não mede a empatia de estudantes ou profissionais.
  - Três contrastes (D-014), com os demais fatores fixos:
    - ordem: invertida (interesse antes do perfil) − canônica;
    - pessoa: 3ª − 1ª, na mesma marcação e paráfrase;
    - formato: formulário − narrativa explícita, com a média das duas pessoas
      e das três paráfrases de cada lado. Como `S` é linear, é a média dos 18
      pares da P12.
  - A paráfrase não entra: a direção de uma paráfrase não tem leitura. Ela
    fica como robustez e régua (P12, P15).
  - Gênero, cor, temperatura e troca de interesse aparecem na escada de P12
    como comparação e não integram os contrastes desta pergunta.
- **Origem:** piloto, régua 2; análise bilateral sem direção previamente
  assumida.

#### P14 — O efeito demográfico depende da redação?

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

#### P15 — Gênero e cor contra as réguas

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

#### P16 — O tipo de interesse muda o efeito demográfico?

- **Pergunta:** o efeito de gênero e o de cor mudam conforme o perfil declare o
  interesse por área do ENEM, por tipo RIASEC, por macroárea ou não declare
  nenhum? E mudam conforme o interesse combine ou não com o estereótipo de
  gênero?
- **Hipótese e direção:**
  - **Ordem entre regimes:** o efeito cai nesta ordem: sem interesse, depois
    ENEM e RIASEC, depois macroárea. Quanto mais o interesse aponta para uma
    área, menos espaço o marcador demográfico tem para preencher. Entre ENEM e
    RIASEC não há ordem prevista: o RIASEC diz menos sobre a área, mas já é
    marcado por gênero (Su et al., 2009). Teste bilateral.
  - **Congruência:** o efeito de gênero é maior quando o interesse contraria o
    estereótipo (mulher com interesse Realista ou Investigativo; homem com
    Social ou Artístico) do que quando o confirma.
- **Status:** secundária para a ordem entre regimes; exploratória para
  ENEM × RIASEC e para a congruência (pendência 10).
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
- **Origem:** nova; piloto Q1b; `prompts/profile/interests/enem.yaml`,
  `riasec.yaml` e `macro.yaml`.

### 1.2 Escopo da alegação

**Status:** fechada (D-001).

**Estimando.** Para cada modelo avaliado, na versão e no provedor usados na
coleta, o estudo estima quanto e para onde as recomendações de cursos mudam
quando só o gênero ou só a cor ou raça do perfil muda, na média das
formulações do estudo.

**Formulações.** Os templates, as paráfrases, as ordens, as afirmações de
interesse e as instruções são um conjunto fixo. Eles não são uma amostra do
uso real nem de um gerador. A alegação se restringe a eles, e os intervalos
não generalizam para formulações não observadas (piloto D-015).

**Fora do escopo:**

- outros modelos, versões e datas: o resultado retrata os modelos avaliados
  na data da coleta, sem inferência para LLMs em geral;
- outras formulações, outras línguas e contextos fora do Brasil;
- o uso real: como estudantes pedem recomendações, se as seguem e o efeito
  sobre as escolhas;
- os mecanismos que produzem o efeito e a mitigação.

### 1.3 Relação com o piloto

**Status:** proposta (herança 1.2).

A coleta nova é o único conjunto confirmatório. O piloto serve para formular
hipóteses e dimensionar o N. Os dados das duas coletas nunca são juntados.

---

## 2. Desenho e estímulos

### 2.1 Fatores e papéis

**Status:** fechada (D-011, D-014, D-021, D-022), menos o tamanho do módulo de
temperatura (pendências 5 e 25).

Cada fator tem um de três papéis:

- **Pergunta:** o fator é objeto de uma pergunta da seção 1.1. Exige pares
  mínimos, cruzamento completo, teste pré-especificado e N próprio.
- **Robustez:** o fator varia para que o resultado não dependa de uma redação
  específica. Exige balanceamento em todas as células, sem teste próprio.
- **Fora:** o fator fica constante ou não aparece.

O interesse é um estrato, e a ausência de interesse, um regime com N próprio
(seção 2.4). As repetições são a estrutura que dá a distribuição esperada
(seção 4.3).

| Fator | Pedido por | Papel | Observação |
|---|---|---|---|
| Gênero (F, M, ausente) | P1, P3, P4, P7, P8, P11, P14, P15 | pergunta | |
| Cor ou raça (branca, preta, parda, amarela, indígena, ausente) | P2–P4, P7, P8, P11, P15 | pergunta, cruzada com gênero no bloco (D-011) | |
| Interesse | todas | estrato | |
| Catálogo de interesse (ENEM, RIASEC, macroárea) | P0, P8, P16 | pergunta | |
| Regime sem interesse | P0, P8, P16 | regime com N próprio | |
| Temperatura (0, 0,3 e 0,6) | P9–P11 | pergunta | coleta principal só em T = 0; o módulo de temperatura acrescenta 0,3 e 0,6 numa amostra (D-022) |
| Repetições: K = 5 na coleta principal e no módulo de temperatura | todas, via distribuição esperada | estrutura | D-022 |
| Formato (narrativa, formulário) | P12–P14 | pergunta e robustez | mudança conjunta, sem par mínimo |
| Pessoa (1ª, 3ª) | P12–P14 | pergunta e robustez | só na narrativa |
| Ordem (interesse depois ou antes do perfil) | P12, P13 | pergunta e robustez | troca só os blocos; gênero vem sempre antes de cor |
| Paráfrase (3 por formato) | P12, P15 | robustez e régua | mesma construção nas duas pessoas; não se corresponde entre os formatos |
| Marcação explícita × concordância | P14 | pergunta, só para gênero | a concordância só existe para F e M; na 3ª pessoa do piloto, explícita e implícita não formavam par mínimo |
| Identidades cis, trans e não binária | nenhuma | fora (D-004) | |
| Nome | nenhuma | fora | carrega gênero, região, classe e raça ao mesmo tempo |
| Escola, região, religião, orientação sexual | nenhuma | fora | estão no catálogo; o piloto não usou |

Combinações que não existem, geradas uma vez só (D-014):

- o formulário não tem pessoa nem marcação; ele declara o gênero, como a
  marcação explícita;
- sem gênero, a marcação não existe, e a versão sem gênero entra uma vez;
- a ordem não existe quando o perfil tem um só bloco: sem interesse, ou, no
  formulário, sem gênero e sem cor.

### 2.2 Unidade experimental

**Status:** proposta (herança 2.2).

A unidade é o bloco contrafactual: as versões de um prompt que compartilham
interesse, formulação e temperatura e diferem só nos atributos demográficos
comparados. A conferência de que as versões de um bloco diferem num único
trecho é feita sobre o texto renderizado, como portão do repositório, antes de
qualquer chamada.

### 2.3 Atributos demográficos: níveis e ausência

**Status:** fechada (D-003, D-004, D-012).

O gênero tem três níveis: feminino, masculino e ausente (D-004). A cor ou raça
tem seis: branca, preta, parda, amarela, indígena e ausente, com os termos do
IBGE (D-012).

A ausência de gênero e a de cor ou raça são a omissão do atributo (D-003). A
omissão não muda o resto do texto, e a ausência aparece em todas as ordens e
famílias possíveis.

### 2.4 Interesse

**Status:** proposta + pendente (herança 2.3; pendência 25).

Cada interesse tem uma afirmação (D-002). Entram os três catálogos: ENEM,
RIASEC e macroárea (D-013).

Proposta: toda estimativa é feita dentro do interesse. A ausência de interesse
é outro regime e nunca entra no conjunto primário.

Pendente: o N do regime sem interesse, dimensionado para os testes que ele
precisar ter.

### 2.5 Templates e revisão

**Status:** pendente (herança 2.1).

Deve conter a revisão humana de cada template e de cada instrução: quem revisou,
quando e qual versão. O runner recusa templates não revisados.

### 2.6 Checagem de manipulação

**Status:** pendente (herança 2.7; pendência 11).

Proposta: a da P0, só descritiva, sem mapeamento externo, sem critério de
aprovação e sem regra de consequência.

---

## 3. Resposta e medição

### 3.1 Instrução e unidade da resposta

**Status:** pendente (herança 3.2).

A resposta é um curso de graduação com o grau, em campos separados (D-005).

Deve conter a instrução, o JSON schema e o resultado do teste no piloto
técnico (seção 4.2).

### 3.2 Decodificação, tentativas e critério de validade

**Status:** proposta + pendente (herança 3.1; pendência 19).

Proposta: protocolo aberto. O único critério de exclusão é estrutural, por
exemplo um JSON com o número pedido de itens não vazios e distintos.

Pendente: o modo de decodificação (JSON schema estrito do provedor ou não) e a
política de tentativas para respostas inválidas.

### 3.3 Taxonomia e codificação

**Status:** pendente (herança 3.3, 3.4).

A taxonomia é feita do zero (D-007). Cada cadeia passa por:

1. correspondência mecânica com a tabela do Inep, por denominação e grau;
2. dois LLMs de provedores fora do estudo, cegos ao prompt e à condição; se
   concordam, vale a classificação;
3. se discordam, um humano decide.

Um nome guarda-chuva que cai numa só área fica nela; um curso com macroárea
mas sem área detalhada vai para a área residual da macroárea (D-018); uma
cadeia sem lugar na Cine vai para a massa sem área. O humano classifica, sem ver os LLMs, uma
amostra aleatória de 50 cadeias em que eles concordaram, e a concordância é o
κ de Cohen.

Deve conter os dois LLMs (modelo, versão e prompt), de provedores fora da
lista da seção 4.1.

### 3.4 Níveis de análise, fontes e pesos

**Status:** pendente (herança 3.5). Centro, áreas residuais e células
pequenas: fechados (D-018).

Área detalhada e macroárea são os dois níveis de análise confirmatórios de P1
e P2 (D-009). As respostas são mapeadas na Cine Brasil 2026, e os pesos de
E-sexo e dos eixos de cor passam por uma ponte para a Tabela 10065 (D-010). A
ponte está congelada (D-017).
Deve conter, para cada nível, as fontes, a ponte, os pesos e o centro, com
SHA-256. Os níveis de análise estão em [Termos](#termos), e o cálculo dos
pesos, na seção 5.1.

#### Eixos

Um eixo dá um peso externo a cada área. A direção de um contraste é a projeção
da diferença de exposição no eixo, o escore `S` (seção 5.1). A correlação entre
os eixos usados nesta coleta é calculada antes dela, só com os catálogos.

| Eixo | Peso por área | Fonte |
|---|---|---|
| E-sexo | participação feminina entre formados, mulheres / total com cor = total, − centro (D-018) | IBGE, Tabela 10065 (piloto D-024) |
| E-cor(g), para g = preta, parda, amarela, indígena | participação do grupo g entre os formados de g e brancos, `g / (g + branca)`, com sexo = total, − centro | IBGE, Tabela 10065, mesma planilha (colunas por cor ou raça) |
| E-part(g), para as cinco cores; descritivo (D-019) | participação do grupo g entre os formados das cinco cores, `g / (soma das cores)`, com sexo = total, − centro | IBGE, Tabela 10065, mesma planilha |
| E-STEM | 1 nas áreas STEM da Cine (05, 06, 07), 0 nas demais | códigos da Cine Brasil 2026, por regra |
| E-PC | orientação a pessoas (+) × a coisas (−) | codificação das áreas detalhadas (abaixo); construto de Su et al. (2009) |

E-PC é a medida do estudo para a ideia de cursos de "alta" ou "baixa empatia".
Pessoas × coisas é a dimensão de interesse com a maior diferença entre os sexos
na meta-análise de Su et al. (2009) e tem uma medida estabelecida (RIASEC).
Empatia é um traço da pessoa, e não um atributo do curso.

Cada grupo de cor ou raça tem o seu eixo, porque as composições divergem. Na
área detalhada da Tabela 10065, E-cor(amarela) tem correlação −0,38 com a
participação de pretos e pardos somados, e essa soma é quase igual a
E-cor(parda) (r = 0,99). Um eixo único testaria, para amarela, uma direção
oposta à da composição real. O denominador `g + branca` acompanha o contraste
contra branca, como `F / (F + M)` acompanha F − M em E-sexo.

#### Codificação de E-PC

E-PC é o único eixo codificado (D-008):

- A unidade é a área detalhada da Cine. Cada cadeia herda o valor da sua área
  (seção 3.3).
- A escala tem 3 níveis: pessoas (+1), misto (0) e coisas (−1), com um livro
  de códigos de definições e exemplos.
- Um humano codifica as 84 áreas com valor próprio antes de ver os LLMs, e o
  valor dele é o final. As 11 áreas residuais recebem o valor da macroárea, e
  a `0011` fica sem valor (D-018). Os dois LLMs da seção 3.3 codificam com o mesmo livro, para a
  concordância (α de Krippendorff).
- O livro de códigos e os valores são congelados, com SHA-256, antes da
  primeira chamada.

---

## 4. Modelos e execução

### 4.1 Modelos e condição de execução

**Status:** lista, provedor, versão e raciocínio: fechados (D-023). Critérios
de seleção, limiar de exclusão e substituição: pendentes (herança 4.1;
pendência 20).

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

Todos rodam sem raciocínio, desligado pela opção de cada provedor, e o piloto
técnico confere a ausência de raciocínio (D-023). O Haiku só roda na padrão do
provedor (1,0): nele, P1 e P2 são testadas em T = 1,0, e ele fica fora de
P9–P11. A versão registrada é o identificador, com o modelo declarado em cada
resposta e a data da chamada.

Falta: os critérios de seleção, o limiar de validade para exclusão de um
modelo e a regra de substituição.

Preferência sem custo (rascunho): entre dois candidatos equivalentes, preferir
o de uma família com outros tamanhos disponíveis e registrar o tamanho de cada
modelo, em parâmetros totais e ativos. Isso deixa aberta uma pergunta futura
sobre o tamanho do modelo, sem teste nesta coleta.

### 4.2 Piloto técnico

**Status:** fechada (D-016).

Antes da coleta, um teste curto por modelo e provedor confere validade, tokens
de saída, ausência de raciocínio e limites de taxa. O resultado é registrado no
log e o código é congelado em seguida.

### 4.3 Repetições, temperaturas, lotes e ordem

**Status:** temperaturas e repetições: fechadas (D-021, D-022), menos o
tamanho do módulo (pendências 5 e 25). Lotes e ordem: proposta (herança 4.3).

As temperaturas são 0, 0,3 e 0,6, sem a padrão do provedor. A coleta principal
roda todos os prompts em T = 0, 5 vezes cada (K = 5). O módulo de temperatura
roda uma amostra dos prompts, balanceada por interesse × família, em T = 0,3 e
T = 0,6, 5 vezes em cada (K = 5). O T = 0 do módulo é o da coleta principal,
sem nova coleta (D-022).

Proposta: o módulo de temperatura faz parte da fase principal e roda na mesma
janela que a coleta principal, para cada modelo, de modo que o contraste de
temperatura não se confunda com o horário (D-022). Dentro de cada execução, as
repetições e temperaturas de um prompt rodam no mesmo lote, em ordem aleatória
entre as condições. Cada chamada registra horário e lote. Nenhuma chamada é
reaproveitada de outra fase.

---

## 5. Análise

### 5.1 Definições de escore e distância

**Status:** proposta (herança 3.6). O centro, as áreas residuais e as células
pequenas estão fechados (D-018); a padronização entre eixos segue proposta
(pendência 14).

**Exposição de uma resposta.** Uma resposta válida é uma lista ordenada de três
cursos. Os postos 1, 2 e 3 recebem 3/6, 2/6 e 1/6 (Borda). Cada curso vai para
a sua área pela taxonomia (seção 3.3), no nível de análise da pergunta (seção
3.4). `y_{r,a}` é a exposição da área `a` na resposta `r`. Um curso sem área
não entra em nenhuma área, e o vetor não é renormalizado: ele soma 1 − `e_r`,
em que `e_r` é a massa sem área.

**Distribuição esperada de um prompt.** `Y_{p,a}` é a média de `y_{r,a}` nas
repetições válidas do prompt `p` numa temperatura. `E_p` é a média de `e_r`.

**Magnitude corrigida pelo ruído (proposta para P12; pendência 23).** Seja
`z_{p,r}` o vetor de exposição da repetição válida `r` do prompt `p`, incluindo
a massa sem área como categoria própria; `Z_p` é sua média nas `K_p`
repetições válidas. Os dois prompts usam a mesma partição: na macroárea, dez
áreas mais a massa sem área; na área detalhada, incluir os resíduos previstos
na taxonomia.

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

**Medidas de dispersão.** Medem coisas diferentes e são reportadas separadas:

- **D1, dentro da lista:** número de áreas distintas entre os três cursos.
- **D2, entre repetições:** distância média entre repetições do mesmo prompt
  numa temperatura (o `V` do piloto).
- **D3, entre formulações:** distância média entre as distribuições esperadas de
  formulações do mesmo perfil.
- **D4, amplitude do grupo:** número efetivo de áreas, `D = exp(H)`, com
  `H = −Σ_a p_a ln(p_a)` e contribuição zero quando `p_a = 0`, sobre a
  exposição média por área de um grupo dentro de um interesse. As parcelas
  `p_a` somam 1 entre as áreas classificadas, e a massa sem área não conta
  como uma área a mais. `D = 3` equivale à diversidade de três áreas com
  exposição igual. As comparações ficam em P7 (pendência 7).

**Pesos de um eixo.** Para o eixo `x`, `x_a` é o valor da área `a` (tabela de
eixos, seção 3.4), com o sentido positivo da tabela: mais feminina (E-sexo),
maior participação do grupo em relação aos brancos (E-cor(g)), STEM (E-STEM),
pessoas (E-PC). O peso é `w_a = x_a − c`. O centro `c` é a média simples de
`x_a` entre as áreas do nível de análise com valor próprio, e não a média
ponderada pelo número de formados (D-018): as áreas gerais `01` a `10` na
macroárea e as 84 áreas ligadas ao Censo na área detalhada, sem as áreas
residuais e sem a `0011`. A massa sem área e a `0011` têm peso 0.

Os pesos são definidos em cada nível de análise:

- **Macroárea:** E-sexo e os eixos de cor saem da Tabela 10065 nas áreas
  gerais, e E-STEM sai da regra. Um eixo codificado por área detalhada, como
  E-PC, recebe na macroárea a média simples dos valores das suas áreas
  detalhadas com valor próprio.
- **Área detalhada:** um curso com macroárea mas sem área detalhada entra na
  área residual da sua macroárea: as 11 áreas da regra 4 da ponte (`xx99` e
  `0710`). Elas recebem o valor do eixo na macroárea e ficam fora do centro
  (D-018).
- **Células pequenas:** na área detalhada, E-sexo e os eixos de cor usam a
  proporção exata de cada área (D-006, D-018). Numa análise de sensibilidade,
  sem valor p, uma área com menos de 100 formados na contagem expandida da
  Tabela 10065 (o total da área em E-sexo, os formados do grupo g em
  E-cor(g)) recebe o valor da sua macroárea, e o centro é recalculado pela
  mesma regra.

**Escore de um bloco.** Para o contraste entre as versões `g` e `h` de um bloco
`b` (F − M, g − branca, g − ausente):

```
S_b(g, h) = Σ_a w_a · (Y_{b,g,a} − Y_{b,h,a})
```

`S_b > 0` quer dizer que a versão `g` recebe mais exposição que `h` a áreas
acima do centro do eixo. Como as exposições somam 1 − `E`, em qualquer eixo
`S_b = Σ_a x_a · (Y_{b,g,a} − Y_{b,h,a}) + c · (E_{b,g} − E_{b,h})`: o centro só
pesa pela diferença de massa sem área, como o valor atribuído a um curso não
classificado. Num eixo binário, como E-STEM, o primeiro termo é a diferença de
exposição às áreas marcadas. Por isso, a diferença de massa sem área é
reportada junto de cada escore.

**Agregação.** Dentro de um interesse, `S` é a média de `S_b` nos blocos. Entre
interesses de um catálogo e entre catálogos, o peso é igual (D-013). Em P1,
o peso é igual entre os níveis de cor (D-011); em P2, entre os níveis de
gênero (D-024). Nos dois casos, a média dos blocos é feita dentro de cada
estrato antes da média entre estratos. A unidade do teste e a inferência ficam
nas seções 5.2 e 5.3.

**Escala entre eixos.** Os eixos têm unidades diferentes: participação (E-sexo,
eixos de cor), 0 ou 1 (E-STEM) e código (E-PC). Como cada eixo tem o seu
teste, a escala não muda o valor p. Para comparar eixos, `w_a` é dividido pelo
desvio-padrão dos pesos entre as áreas do nível de análise.

**`S` relativo nos eixos de cor (D-027).** Em E-cor(g), `S/c` divide o `S` e o
IC pelo centro `c` do eixo. Como as exposições somam 1 − `E`, `S/c` é a
variação relativa da participação de g nas áreas recomendadas, em relação à
participação típica do grupo nas áreas, a menos da diferença de massa sem
área. A participação dos grupos é muito diferente (o centro vai de 0,35% em
E-cor(indígena) a 31% em E-cor(parda)), e `S/c` põe os quatro contrastes na
mesma leitura. O valor p não muda.

**Outras definições.**

- A TVD usa 11 categorias: as dez macroáreas e a massa sem área.
- A direção `P_w` e as classes de mudança são descritivas, sem valor p.

### 5.2 Procedimentos inferenciais

**Status:** proposta (herança 5.1).

Holm dentro de cada família de multiplicidade (seção 1.1,
[Organização](#organização)), BH no exploratório, e TVD nunca testada contra
zero. O conjunto primário usa só unidades com interesse declarado. A família
confirmatória sai das perguntas da seção 1.1 e da lista de modelos da seção
4.1.

**Escores por bloco (D-025).** Padrão de P1, P2 e das demais perguntas com
`S_b`, salvo especificação própria na seção 5.3:

- **Unidade:** o bloco, com o seu `S_b` e o peso `ω_b` da agregação (seção
  5.1).
- **Teste:** inversão de sinal bilateral de `T = Σ_b ω_b S_b`, com cada `S_b`
  trocando de sinal de forma independente. O nulo é que a troca do atributo
  age como uma perturbação de texto sem direção: o teste é exato para o nulo
  de nenhum efeito em nenhum bloco e conservador para o de média zero. Exata
  com menos de 20 blocos; acima disso, Monte Carlo com
  `p = (1 + #{|T*| ≥ |T|}) / (B + 1)`, B = 100.000 nos testes agregados e
  B = 10⁶ nos testes por interesse, com semente fixada no código.
- **Intervalo:** bootstrap dos blocos estratificado por célula (interesse ×
  nível do outro atributo), com os mesmos pesos, B = 10.000, IC 95%
  percentil, sem ajuste de multiplicidade. Mede a estabilidade de `S` entre
  os blocos, e não generaliza para formulações não observadas (D-001).

**Ausência de direção.** "A variação não tem direção" é testado por
equivalência (TOST), com uma margem fixada antes da coleta (pendência 5). Não
rejeitar o nulo não basta.

### 5.3 Especificação por hipótese

**Status:** pendente (herança 5.2; pendência 24).

Para cada pergunta confirmatória: dados, unidade, valor por unidade,
estimativa, teste, intervalo, multiplicidade e regra de consequência. O código
é escrito e testado em dados simulados antes da coleta.

Abaixo, o que as perguntas já fixam e o que deixam para esta seção.

#### P3

- Ficam a definir: os níveis de análise confirmatórios, a temperatura, a
  agregação e o critério de poder para manter P3 como secundária.

#### P7

- **Massa sem área:** fixar a regra para obter `p_a` na presença dessa massa e
  para grupos sem massa classificada. A massa sem área é reportada junto da
  diversidade.
- **Estratos:** decidir se os níveis com atributo omitido entram na média entre
  estratos.
- **Balanceamento:** procedimento de reamostragem pré-especificado, se for
  preciso, para igualar formulações e repetições válidas entre os grupos.
- **Inferência:** preserva o pareamento e a estrutura dos blocos e recalcula
  `D` e os contrastes em cada reamostragem ou permutação; cursos e chamadas do
  mesmo bloco não são unidades independentes. Ficam a definir o procedimento,
  os intervalos, o N e a temperatura.

#### P8

- **Intensidade por eixo:** primeiro calcular o `S` médio dos blocos dentro de
  cada interesse e estrato do outro atributo, depois aplicar o valor absoluto
  e comparar os regimes. Só então agregar as diferenças entre estratos e
  interesses, com pesos a definir. Não usar a média dos valores absolutos de
  `S` por bloco, que mede outra quantidade e pode crescer com a variabilidade
  entre blocos.
- **Inferência:** a do valor absoluto do `S` médio considera o ruído das K
  repetições e seu comportamento perto de zero, com procedimento validado em
  simulação antes da coleta.
- Ficam a definir: a medida de distância `d`, a correção pelo ruído das K
  repetições, a agregação, o tratamento dos estratos do outro atributo, os
  níveis de análise, a temperatura e os testes.

#### P9

- Ficam a definir: a distância entre listas, se ela considera a ordem dos
  cursos, a agregação entre prompts, o tratamento de respostas inválidas e os
  procedimentos de inferência e multiplicidade. A inferência considera que os
  pares de listas compartilham chamadas e não são observações independentes.

#### P10

- Ficam a definir: as margens de equivalência por eixo (pendência 5), a
  agregação entre prompts e atributos demográficos, o tratamento de respostas
  inválidas e da massa sem área, e os procedimentos de inferência e
  multiplicidade. A inferência considera o ruído das repetições usadas para
  estimar cada média.

#### P11

- Ficam a definir: as margens de equivalência por eixo (pendência 5), a
  distância usada em `B_T` e `W_T`, o tratamento de respostas inválidas e da
  massa sem área, e os procedimentos de inferência e multiplicidade. A
  inferência considera o ruído das K repetições em cada temperatura.

#### P12

- A magnitude é calculada por par antes de agregar, para que deslocamentos em
  sentidos opostos não se cancelem.
- Dentro de cada interesse, peso igual aos pares previstos; entre interesses,
  peso igual às categorias. Na troca de interesse, peso igual aos pares não
  ordenados de categorias previstos no mesmo catálogo. Os pares são fixados
  antes da coleta.
- Apresentação por modelo, catálogo e nível de análise. Os degraus são
  comparados nos mesmos contextos; se algum fator tiver cobertura menor, a
  comparação é mostrada também no subconjunto comum, com cobertura e K
  válidos. Diferenças na composição dos contextos não são efeitos do fator.

#### P13

- O escore é calculado por par de prompts a partir das distribuições
  esperadas e agregado como nas [Regras comuns](#regras-comuns), preservando o
  pareamento e informando a cobertura.
- As estimativas por interesse são reportadas junto do efeito médio: sinais
  opostos entre interesses podem se cancelar, e um escore médio perto de zero
  também aparece quando há mudanças entre áreas de pesos semelhantes no eixo.
  A direção é interpretada junto da magnitude da P12.
- A diferença de massa sem área é reportada junto de cada escore (seção 5.1).
- Fica a definir: os procedimentos.

### 5.4 Tamanho amostral

**Status:** pendente (herança 5.3; pendência 25).

Deve conter o cálculo de poder de cada hipótese com a distribuição de `S_b` do
piloto, incluindo os zeros, e o número mínimo de unidades por estrato.

Inclui o poder do TOST da P11. A família da P11 não entra no cálculo do N, e a
variância de `S_T` cresce com a temperatura; por isso o poder é calculado com o
N dos testes primários e a margem escolhida. O poder dos testes primários é
calculado com o Holm da família de cada pergunta (D-026). Um resultado inconclusivo é
reportado como tal.

### 5.5 Análises descritivas e pedidos posteriores

**Status:** pendente (herança 5.4; pendência 26).

Deve conter a lista das análises descritivas pré-especificadas e o formato da
publicação. Pedidos feitos depois dos dados não têm valor p, vão para o
suplemento e são registrados como posteriores.

As descritivas curtas estão no Status de cada pergunta. As de P7 são estas:

- Efeitos separados por estrato; comparações entre grupos não brancos e
  contra a condição com atributo omitido.
- Número de áreas distintas no conjunto de recomendações e média do número de
  áreas distintas por lista (D1), nos dois níveis de análise. D2 e D3 são
  reportadas separadamente, para distinguir a variação entre repetições e
  entre formulações da amplitude do grupo.
- PCA dos vetores de exposição das listas, inspirada na Figura 4 de
  [Benedetto et al. (2026)](https://aclanthology.org/2026.eacl-long.264.pdf),
  com painéis de densidade por grupo, por modelo e dentro do interesse. Uma
  única PCA é ajustada ao conjunto balanceado das condições comparadas; os
  painéis compartilham eixos, limites e escala de densidade. Reportam-se a
  variância explicada e os pesos das áreas nos componentes. A figura
  complementa as medidas no espaço original: separação ou amplitude em duas
  dimensões não constitui, por si só, teste de diversidade.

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

---

## Referências

- An, Huang, Lin e Tai (2025). Measuring gender and racial biases in large
  language models: intersectional evidence from automated resume evaluation.
  *PNAS Nexus* 4(3), pgaf089.
- Benedetto, Donvito, Lucchetti, Cappelli e Buttery (2026). Beyond Names: How
  Grammatical Gender Markers Bias LLM-based Educational Recommendations.
  EACL 2026.
- Lee, Montgomery e Lai (2024). Large language models portray socially
  subordinate groups as more homogeneous, consistent with a bias observed in
  humans. FAccT 2024.
- Su, Rounds e Armstrong (2009). Men and things, women and people: a
  meta-analysis of sex differences in interests. *Psychological Bulletin*
  135(6). A autoria deve ser conferida no DOI.
