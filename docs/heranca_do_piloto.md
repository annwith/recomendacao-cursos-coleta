# Herança do piloto

O que o estudo novo herda do piloto `gender_marking_enem_v1`.

**Fonte.** O piloto é o repositório `annwith/llm-gender-bias`, na tag `piloto-final`
(commit `7e1a8d6`, 14/10/2026). Cada `D-NNN` remete a `docs/decisions.md` desse
repositório. Os caminhos citados são relativos a ele.

## 0. Para que serve

Este documento transforma as 71 decisões do piloto (D-001 a D-071) e os cerca de
dois meses de trabalho, do fim de julho a meados de outubro de 2026, numa lista do
que o estudo novo herda.

É um insumo para o protocolo: cada item termina numa **Ação** para o desenho
novo. Não é um resumo dos resultados; números só aparecem quando explicam um
problema de desenho.

Cada item tem uma etiqueta:

- `manter`: funcionou e passa para o protocolo como está.
- `mudar`: é um problema do piloto que o desenho novo corrige.
- `decidir`: é uma escolha que o protocolo precisa fazer antes da coleta.

**O piloto, em resumo.** Benchmark contrafactual em português com perfis de
estudantes do ENEM: gênero (8 níveis, incluindo a ausência) × interesse declarado
(4 áreas do ENEM ou nenhum) × apresentação (5 famílias, 3 paráfrases, 2 ordens).
Por modelo, 720 prompts em 135 blocos, mais um módulo de reexecução de 27 blocos em
T = 0, 0,3 e 0,6. O modelo devolvia três áreas num JSON aberto, mapeadas para a
Cine Brasil/Inep. Foram 9 modelos utilizáveis em duas coletas (`run1` e `run2`) e 2
falhas operacionais, todos via DeepInfra. Plano de análise, taxonomia e log de
decisões vieram depois da coleta principal.

## Índice

Cada item numa linha. A última coluna diz onde ele é tratado: uma seção do
protocolo, o log de decisões ou a organização do repositório.

| Item | Etiqueta | Ação | Protocolo |
|---|---|---|---|
| 1.1 Pré-registro externo | `mudar` | registrar publicamente hipóteses, desenho, taxonomia, pesos, testes, N e exclusões antes da primeira chamada | introdução |
| 1.2 Dados do piloto não entram | `manter` | a coleta nova é o único conjunto confirmatório; o piloto gera hipóteses e dimensiona o N | 1.3 |
| 1.3 Escopo da alegação | `decidir` | escrever o estimando e o escopo; formulações como conjunto fixo ou amostra de um gerador | 1.2 |
| 1.4 Perfis semânticos por interesse | `decidir` | se a alegação for sobre interesses, várias afirmações por interesse, com N próprio | 2.4 |
| 2.1 Instrumentos validados | `mudar` | revisão humana registrada de cada template e instrução; o runner recusa os não validados | 2.5 |
| 2.2 Bloco contrafactual | `manter` | o bloco é a unidade; a conferência do texto renderizado vira portão antes das chamadas | 2.2 |
| 2.3 Interesse como estrato | `manter` + `mudar` | estimar dentro do interesse; N próprio para o regime sem interesse | 2.4 |
| 2.4 Pares mínimos e fatores cruzados | `mudar` | cruzar os fatores estimados, com a mesma paráfrase em todas as famílias e pares mínimos em cada pessoa | 2.1 |
| 2.5 Condições de ausência | `decidir` | omissão, neutro verbalizado ou os dois, em todas as ordens e famílias | 2.3 |
| 2.6 Gênero binário e identidades | `decidir` | se as identidades são confirmatórias, e a alocação de prompts | 2.3 |
| 2.7 Checagem de manipulação | `mudar` | mapeamento externo e critério de aprovação fixados antes; regra de consequência no código | 2.6 |
| 3.1 Protocolo aberto | `manter` + `mudar` | critério estrutural como única exclusão; declarar decodificação e tentativas | 3.2 |
| 3.2 Instrução de resposta | `decidir` | unidade da resposta (área ou curso, com ou sem grau), testada no piloto técnico | 3.1 |
| 3.3 Taxonomia congelada | `mudar` | crosswalk v3.1/v4.1 e regras G1–G4 congelados; cadeias novas pelo Inep e por um juiz identificado | 3.3 |
| 3.4 Codificação independente | `mudar` | dois codificadores, ao menos um humano; concordância e adjudicação fixadas antes | 3.3 |
| 3.5 Níveis de análise e fontes | `decidir` | níveis confirmatórios e descritivos; fontes, ponte, pesos e centro com SHA-256 | 3.4 |
| 3.6 Massa e distância | `manter` | `S`, massa sem área não renormalizada, TVD com 11 categorias, `P_w` descritiva | 5.1 |
| 4.1 Modelos e condição de execução | `mudar` | critérios, modelos com versão e provedor, raciocínio, limiar de exclusão e regra de substituição | 4.1 |
| 4.2 Piloto técnico | `mudar` | teste curto por modelo antes da coleta; resultado no log e código congelado | 4.2 |
| 4.3 Repetições no mesmo lote | `mudar` | repetições e temperaturas de um prompt no mesmo lote, em ordem aleatória; horário e lote de cada chamada | 4.3 |
| 4.4 Estrutura de repetição | `decidir` | número de repetições pelas comparações planejadas; módulo de temperatura balanceado por interesse × família | 4.3 |
| 5.1 Procedimentos estatísticos | `manter` | inversão de sinal, bootstrap, Holm e BH; família confirmatória declarada de novo | 5.2 |
| 5.2 Especificação antes dos dados | `mudar` | cada hipótese especificada por completo; código testado em dados simulados | 5.3 |
| 5.3 Tamanho amostral | `mudar` | poder pela distribuição de `S_b` do piloto, com os zeros; mínimo de unidades por estrato | 5.4 |
| 5.4 Orçamento exploratório | `mudar` | descritivas pré-especificadas; pedidos posteriores sem valor p, no suplemento | 5.5 |
| 6.1 Log de decisões | `manter` + `mudar` | formato D-NNN com o campo obrigatório de dados e resultados já vistos | log de decisões |
| 6.2 Contrato entre coleta e análise | `mudar` | releases com chave de desenho, IDs, horários, configurações, commit e manifesto SHA-256 | 6.1 |
| 6.3 Números saem de script | `manter` + `mudar` | herdar portões e testes; separar documentos escritos à mão das saídas geradas | repositório |
| 6.4 O que vai para cada repositório | `manter` | módulos da coleta, da análise e do que fica arquivado no piloto; um único validador estrutural | repositório |

As decisões D-019, D-036, D-037, D-042 e D-066 tratam só da apresentação do
relatório e não deixam herança para o desenho.

## 1. Perguntas, escopo e alegações

### 1.1 Pré-registro externo antes da primeira chamada · `mudar`

O plano do piloto se declara "pré-registro interno", feito "antes dos resultados,
mas não antes de qualquer exploração" (`docs/analysis_plan.md`). O log começou em
23/09, depois das coletas principais, e cada especificação passou a carregar
"Exploração prévia" e "Fatos a declarar" (D-032, D-038, D-043). Não houve registro
externo.

**Ação:** registrar publicamente, antes da primeira chamada confirmatória:
hipóteses, desenho, procedimento de taxonomia, pesos, testes, N e regras de
exclusão. O que não estiver registrado é exploratório.

### 1.2 O piloto gera hipóteses, mas os dados dele não entram · `manter`

Números que não se reproduziam foram descartados (D-002). O relatório foi escrito
só com dados congelados, sem coleta nova (D-017). O piloto de lista fechada ficou
fora (D-041).

**Ação:** a coleta nova é o único conjunto confirmatório. O piloto serve para
formular hipóteses, agora com direção quando houver, e para dimensionar o N. Os
dados das duas coletas nunca são juntados.

### 1.3 Escopo da alegação · `decidir`

As formulações do piloto são condições construídas, e não uma amostra de uma
população. Por isso, os intervalos não generalizam para formulações não
observadas (D-015).

Os modelos foram escolhidos por conveniência, e o piloto não fez inferência para
"LLMs" em geral (D-016). Mitigação, mecanismos e escolhas reais de estudantes
ficaram fora (`paper/sections/06_limitacoes.tex`).

**Ação:** escrever no protocolo a frase de estimando e de escopo. Decidir se as
formulações são um conjunto fixo, e então a alegação se restringe a elas, ou uma
amostra de um gerador definido. Listar as perguntas que ficam fora do escopo.

### 1.4 Perfis semânticos por interesse · `decidir`

Cada interesse era uma única afirmação semântica, escrita em várias formulações.
Por isso nenhuma conclusão vale para "estudantes interessados em X" (D-017,
D-028). A coleta C2, com 15 a 20 afirmações novas de interesse, foi adiada.

**Ação:** se a alegação for sobre interesses, incluir várias afirmações distintas
por interesse como uma faceta do desenho, com N calculado para ela.

## 2. Estímulos

### 2.1 Instrumentos validados antes da coleta · `mudar`

Todos os templates usados na coleta seguem marcados como
`review_status: infrastructure_only` (`prompts/`). Isso vale para as narrativas,
o formulário e a instrução de resposta. A nota desses templates diz que eles
"requerem validação humana antes de qualquer coleta científica".

Os problemas estruturais só apareceram depois da coleta (D-026), e o renderizador
colapsa as quebras de linha dos templates.

**Ação:** fazer uma revisão humana de cada template e de cada instrução,
registrando quem revisou, quando e qual versão. O runner deve recusar templates não
validados.

### 2.2 Bloco contrafactual conferido no texto renderizado · `manter`

A unidade experimental é o bloco, em que só o gênero varia (D-009). A conferência
foi feita nos prompts enviados, e não nos templates. Ela mostrou que as versões F e
M diferem num único trecho (D-026; `analysis/05_prompt_catalog.py`).

**Ação:** manter o bloco como unidade. Transformar a conferência num portão do
repositório de coleta, que roda sobre o texto renderizado antes de qualquer
chamada.

### 2.3 Interesse como estrato; "sem interesse" como regime com N próprio · `manter` + `mudar`

Toda estimativa é feita dentro do interesse (D-007). A ausência de interesse é
outro regime e nunca entra no conjunto primário (D-008, D-039).

Mas o regime ficou pequeno demais para testes: com 5 unidades o menor p bilateral
atingível é 0,0625; com 3 clusters, 0,25. Ele só pôde ser descrito.

**Ação:** declarar o N de cada regime separadamente. Dimensionar o regime sem
interesse para os testes que ele precisar ter.

### 2.4 Pares mínimos e fatores cruzados · `mudar`

Formato, pessoa e marcação não formavam um fatorial. O formulário não tem pessoa
nem concordância, então um "efeito de formato" não é identificável (D-011, D-016).

Na 3ª pessoa, marcação explícita e concordância não formam par mínimo (D-012,
D-026). Os rótulos p1–p3 eram só um índice dentro de cada família, e a robustez que
cruzava paráfrases entre famílias caiu (D-026).

**Ação:** listar os fatores que se quer estimar e cruzá-los de fato. Usar a mesma
construção de paráfrase em todas as famílias e pares mínimos em cada pessoa. As
perguntas que o desenho não identifica saem do protocolo.

### 2.5 Condições de ausência · `decidir`

"Sem gênero" foi a omissão do atributo. O neutro verbalizado ("gênero: não
informado") existe no catálogo, mas não foi coletado (D-020).

A ausência de gênero e a de interesse só existiam na ordem canônica. Em alguns
prompts, omitir o atributo também reescrevia a frase (D-026).

**Ação:** decidir quais ausências são construtos do estudo (omissão, neutro
verbalizado ou os dois), incluí-las em todas as ordens e famílias possíveis e
escrever templates em que a omissão não mude o resto do texto.

### 2.6 Alocação entre gênero binário e identidades · `decidir`

405 dos 720 prompts (56%) eram condições de identidade: cis, trans e não binária,
só nas famílias explícitas. O contraste F × M usava 270 prompts
(`docs/review_conversation.md`, §0). As identidades só ganharam seção e família de
testes próprias depois (D-022, D-050).

**Ação:** decidir se as identidades são confirmatórias, com contrastes
pré-especificados. Distribuir os prompts conforme a prioridade de cada pergunta.

### 2.7 Checagem de manipulação informativa · `mudar`

A métrica de alinhamento ao interesse foi abandonada, porque não havia regra que
mapeasse curso para área do ENEM (D-025).

A checagem Q0 passava quando uma única macroárea mudava (D-035). Esse critério
passava quase sempre, e a regra de consequência nunca foi implementada (D-043).
Os modelos também ecoavam como resposta o rótulo de área do ENEM que estava no
prompt.

**Ação:** fixar antes da coleta um mapeamento externo, por exemplo os pesos do
SISU por área do ENEM, e um critério de aprovação que teste o alinhamento esperado.
Implementar a regra de consequência no código.

## 3. Resposta e medição

### 3.1 Protocolo aberto com validade estrutural · `manter` + `mudar`

A validação por lista fechada excluía quase todas as respostas, porque o prompt
aberto não oferece lista. Ela foi trocada por um critério estrutural: um JSON com
três nomes não vazios e distintos (D-003). O piloto de lista fechada saiu do
estudo (D-041).

Não foi documentado que todas as coletas abertas usaram JSON schema estrito do
provedor, nem que respostas inválidas eram reenviadas até virem válidas.

**Ação:** manter o protocolo aberto e o critério estrutural como único critério de
exclusão. Declarar no protocolo o modo de decodificação e a política de
tentativas.

### 3.2 Instrução de resposta: área ou curso, e com grau? · `decidir`

A instrução pede "áreas de formação", mas os modelos responderam sobretudo com
cursos (`docs/analysis_plan.md`, limitações). Vieram também grandes áreas (D-027),
cursos sem grau (regra G1, D-033) e autocorreções vazadas como "Pedro - wait, no"
(D-069). Uma lista fechada resolveria o vocabulário, com o custo visto em D-041.

**Ação:** decidir a unidade da resposta e ajustar a instrução, por exemplo com
campos separados para denominação e grau. Testar a escolha no piloto técnico
(item 4.2).

### 3.3 Taxonomia: congelar o procedimento antes da coleta · `mudar`

Houve cinco versões em cerca de duas semanas. A v1 foi feita por um LLM não
identificado, depois dos dados (D-018); as fontes do Inep chegaram no meio (D-030)
e o panorama descritivo foi visto antes do congelamento (D-029). A v2 e a v3 foram
congeladas no mesmo dia (D-031 a D-034), as regras G1–G4 vieram depois de ver as
discordâncias (D-033), e cada modelo novo exigiu uma extensão (D-069).

**Ação:** herdar o crosswalk v3.1/v4.1 e as regras G1–G4 como regras prévias,
congeladas antes da coleta nova. Cadeias novas passam pelas camadas mecânicas do
Inep e depois por um juiz identificado (modelo, versão e prompt), cego à condição,
sem discussão nova.

### 3.4 Codificação independente com concordância prevista · `mudar`

Houve uma única codificadora humana, e toda concordância medida foi entre humano e
LLM (D-023, D-031, D-034). As revisões posteriores aumentaram a concordância e,
por isso, não são independentes dela (D-033). A área detalhada e as cadeias do
`run2` não tiveram codificação cega (D-056, D-069).

**Ação:** prever dois codificadores independentes para as cadeias que exigem
julgamento, pelo menos um deles humano. A estatística de concordância e a regra de
adjudicação são fixadas antes da codificação.

### 3.5 Níveis de análise e fontes externas fixados antes · `decidir`

A macroárea foi o nível confirmatório, porque as cadeias literais se fragmentam em
muitas grafias (D-013).

A área detalhada nasceu depois de vistos os resultados de Q1 (D-056) e se espalhou
por todas as seções, sempre como exploratória (D-058 a D-065, D-067). Os pesos vêm
do Censo 2022 (D-024), cuja área 06 diverge da Cine 2026 (D-056).

**Ação:** decidir, antes da coleta, quais níveis são confirmatórios, quais são
descritivos e quais ficam fora. Para cada nível, fixar as fontes, a ponte entre
classificações, os pesos e o centro, com SHA-256.

### 3.6 Regras de massa e distância · `manter`

- O escore `S` projeta a diferença F − M em pesos externos (D-014).
- A massa sem macroárea não é renormalizada (D-032).
- A TVD usa 11 categorias (D-044).
- A direção `P_w` e as classes de mudança são descritivas, sem valor p (D-038).

**Ação:** copiar essas definições para o protocolo e reportar a massa excluída
junto de cada escore.

## 4. Modelos e execução

### 4.1 Lista de modelos e condição de execução fechadas · `mudar`

O número de modelos passou de 4 para 5 (D-005) e depois para 9, quando os
resultados dos primeiros já tinham sido vistos. Com isso a família de Holm cresceu
(D-040, D-068).

No `run1`, o raciocínio seguiu o padrão do provedor; no `run2`, foi desligado
(D-060, D-061). Um único provedor serviu todos os modelos, e a versão do modelo não
foi registrada. O limiar de 95% de validade foi fixado antes de ver os resultados
(D-001).

**Ação:** fixar no protocolo os critérios de seleção, a lista de modelos com versão
e provedor, a condição de raciocínio, o limiar de exclusão e a regra de
substituição. A família de multiplicidade sai dessa lista.

### 4.2 Piloto técnico por modelo e provedor · `mudar`

Os problemas operacionais apareceram durante a coleta. O Qwen do `run1` raciocinou
até estourar o timeout: 3 de 720 válidas (D-001). O Gemini pôs `<think>` antes do
JSON (D-060) e devolveu a mesma lista em todas as temperaturas (D-068). O Nemotron
recebeu erros 429 e ficou com 1,8% de válidas (D-068). O provedor não aceita
semente, e o adaptador foi corrigido no meio de uma coleta. O piloto de 10 chamadas
antes do `run2` pegou o problema do Gemini (D-061).

**Ação:** antes da coleta confirmatória, rodar um teste curto por modelo: validade,
tokens de saída, ausência de raciocínio, limites de taxa e respeito à temperatura e
à semente. Registrar o resultado como decisão e congelar o código antes da
coleta.

### 4.3 Repetições no mesmo lote e em ordem aleatória · `mudar`

A repetição 1 em T = 0 era a chamada da fase principal, feita em outro lote.
Somá-la às demais misturaria a deriva entre lotes com a estocasticidade, e por isso
ela foi excluída (D-010).

As chamadas rodaram na ordem do manifesto, agrupadas por gênero. Com isso, o
horário de execução ficou confundido com a condição de gênero.

**Ação:** executar todas as repetições e temperaturas de um prompt no mesmo lote,
em ordem aleatória entre as condições. Registrar o horário e o lote de cada
chamada. Nunca reaproveitar uma chamada de outra fase.

### 4.4 Estrutura de repetição a partir das perguntas · `decidir`

A fase principal teve uma única execução por prompt, em T = 0, e o módulo de
reexecução cobriu 27 dos 135 blocos, cerca de um por célula interesse × família.
Isso impediu Q5c (D-016) e deixou as réguas de reexecução e de formulação com
estruturas de ruído que não se comparam (D-045, D-049, D-055). O custo não foi o
limite: todas as coletas somadas custaram menos de US$ 2.

**Ação:** decidir o número de repetições a partir das comparações planejadas. Se o
efeito de gênero deve ser comparado com o ruído de reexecução, repetir todos os
prompts. Se houver módulo de temperatura, ele deve ser balanceado por
interesse × família.

## 5. Análise e inferência

### 5.1 Procedimentos estatísticos herdados · `manter`

Inversão de sinal (exata com N < 20), bootstrap estratificado por interesse com
B = 10.000, Holm entre modelos em cada hipótese e escopo, BH no exploratório e TVD
nunca testada contra zero (D-015, D-021, D-040, D-048). O conjunto primário usa só
unidades com interesse declarado (D-039).

**Ação:** adotar esses procedimentos como padrão do protocolo e declarar de novo a
família confirmatória do estudo novo.

### 5.2 Especificação completa e código testado antes dos dados · `mudar`

Q0 e as análises de Q2 a Q7 foram especificadas antes do cálculo (D-035, D-045 a
D-051). Q1/Q1b só foram registradas depois de calculadas (D-043). Q4b e a "TVD
calibrada" nunca foram especificadas (D-046, D-050).

**Ação:** registrar cada hipótese com dados, unidade, valor por unidade,
estimativa, teste, intervalo, multiplicidade e regra de consequência. O código é
escrito e testado em dados simulados antes da coleta. O que não estiver
especificado não entra.

### 5.3 Tamanho amostral calculado sobre a estatística final · `mudar`

O único cálculo de efeito mínimo detectável foi feito na revisão metodológica, com
a taxonomia provisória, e nunca foi refeito sobre `S`. Muitos pares F/M têm listas
idênticas, então `S_b` tem muitos zeros.

Estratos pequenos já atrapalharam: com 2 ou 3 unidades o bootstrap encolhe a
variância (D-048), com dez clusters ou menos não há bootstrap (D-054), e foi preciso
filtrar células pelo menor p atingível (D-051).

**Ação:** calcular o poder de cada hipótese com a distribuição de `S_b` do piloto
(`docs/q1_block_scores.csv`), incluindo os zeros. Fixar o número mínimo de unidades
por estrato.

### 5.4 Orçamento exploratório e regra para pedidos posteriores · `mudar`

Depois de vistos os resultados, entraram novos níveis, figuras e complementos
(D-052 a D-055, D-058 a D-067, D-070 e D-071). Cada um precisou de "Fatos a
declarar", e D-055 trouxe valores p pedidos depois de ver um notebook. O documento
virou um relatório técnico de 101 páginas (D-057).

**Ação:** listar no protocolo as análises descritivas pré-especificadas e o
formato da publicação, um artigo com suplemento. Pedidos feitos depois dos dados
não têm valor p, vão para o suplemento e são registrados como posteriores.

## 6. Registro, dados e repositórios

### 6.1 Log de decisões com o campo "o que já tinha sido visto" · `manter` + `mudar`

O formato D-NNN funcionou: data, status, alternativas, motivo e consequência. A
informação sobre o que já tinha sido visto surgiu depois, sob o título "Fatos a
declarar".

**Ação:** abrir o log nos repositórios novos com o mesmo formato e com um campo
obrigatório: os dados e resultados já vistos no momento da decisão.

### 6.2 Contrato entre coleta e análise · `mudar`

O `prompt_id` incluía um dump dos catálogos e mudou sem aviso, então os modelos
foram juntados por bloco (D-006). Cópias incompletas com as mesmas chaves
rodariam sem erro (D-004). O `batch_id` é um hash, e não um lote real (D-010).

O conjunto congelado não traz o texto do prompt, os horários, as tentativas, as
opções de requisição nem a versão do modelo (D-060, D-068).

**Ação:** o repositório de coleta publica releases com chave de desenho (tupla de
fatores mais hash do texto renderizado), IDs de execução e de lote, horários,
condição de raciocínio, configurações de execução, commit e manifesto SHA-256. A
análise lê só pelo manifesto e aborta quando o hash ou os modelos não batem.

### 6.3 Todo número sai de script sobre o conjunto congelado · `manter` + `mudar`

Funcionaram o inventário gerado (`analysis/00_inventory.py`), a regeneração
determinística (`paper-check`) e os testes de congelamento e de registro
(`tests/unit/`). Falharam a sincronia entre plano, registro e código, a separação
de saídas (CSVs grandes em `docs/`) e os nomes (a renomeação de `paper/` ficou
pendente).

**Ação:** herdar os portões e os testes. Separar os documentos escritos à mão das
saídas geradas e dar a cada diretório o nome do seu papel desde o primeiro commit.

### 6.4 O que vai para cada repositório · `manter`

O pipeline configuração → manifestos → runner funcionou: restrições explícitas,
retomada, registro de cada tentativa e das capacidades do provedor. Mas a validação
estrutural ficou no módulo de análise, com dois validadores que discordam, e a CLI
misturava coleta, análise e dashboard.

**Ação:**
- **Coleta:** `src/course_bias/{domain,design,rendering,validation,generation,execution}`,
  os templates, os catálogos, as configs e um único validador estrutural.
- **Análise:** o núcleo `course_bias.paper`, os scripts de taxonomia e os pesos.
- **Arquivados no piloto:** a biblioteca exploratória, os notebooks e o dashboard.
