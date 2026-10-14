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
- **Status:** decidido | pendente | substituída por D-NNN
- **Dados e resultados já vistos:** ...
- **Decisão:** ...
- **Alternativas consideradas:** ...
- **Motivo:** ...
- **Consequência:** ...
```

---

## Decisões tomadas

Nenhuma ainda.

---

## Pendências

Escolhas que o protocolo precisa fechar antes da primeira chamada (herança, §7):

- Escopo da alegação e status das formulações (herança 1.3).
- Perfis semânticos por interesse (herança 1.4).
- Condições de ausência (herança 2.5).
- Identidades: se são confirmatórias, e a alocação de prompts (herança 2.6).
- Unidade da resposta e instrução (herança 3.2).
- Níveis de análise, fontes e pesos (herança 3.5).
- Lista de modelos, provedor e condição de execução (herança 4.1).
- Estrutura de repetições e temperaturas (herança 4.4).
