# Motion graphics no estilo da referência 1 ("O Claude Code edita reels")

Análise quadro a quadro feita em 2026-11-18, a pedido do usuário, que quer motion graphics desse nível. A referência
é um vídeo de aula/explicação em que o apresentador nunca some da tela e o conteúdo vive num "palco" de apresentação.

## Gramática visual observada
| elemento | como é na referência | na skill |
|---|---|---|
| **Palco** | Fundo neutro claro (cinza-gelo). O conteúdo fica dentro de uma janela arredondada (raio ~40 px, sombra macia) que ocupa ~88% da tela. Há janela clara com "mesh" pastel (pêssego no canto sup. esq., rosa no sup. dir., azul no inf. dir.) ou janela azul-marinho com brilho violeta embaixo. | `full` com `"stage": true` (ou `"full_style": "stage"` no plano). Tema escuro = janela marinho; claro = pastel. |
| **Apresentador sempre presente** | PiP retangular (~20% da largura) no canto inferior esquerdo, **sobrepondo a borda da janela**. Isso dá profundidade, e a voz continua tendo rosto. | Automático no palco: recorte largo nos olhos, sombra e entrada deslizando com rastro. |
| **Navegação de capítulos** | Abas no topo da janela ("① O resultado ② O motor ③ A skill grátis ④ Ir além") com barra de progresso. A aba atual fica destacada e a barra enche com o tempo. | Automático a partir de `chapters` do plano. O prefixo "Missão N:" é removido; mostra até 5 abas. |
| **Contador** | Pílula escura no canto inferior direito ("01 / 10"). | Automático no palco. |
| **Título** | Sans pesada, centrada, com UMA palavra em cor de realce ("O Claude Code **edita** reels"). Eyebrow mono pequeno acima ("AULA · REELS COM CLAUDE CODE") e subtítulo cinza abaixo. | `title` com `*palavra*`, `label` (eyebrow) e `subtitle`. Cor do realce: `palette.highlight`; peso: `title_weight` (760 ≈ referência). |
| **Cards de conteúdo** | Cards brancos/arredondados entrando **um por vez** (stagger), de baixo, com leve overshoot e borrão de movimento. Rótulos numerados abaixo. | `steps`, `rows`, `vs`, `chips` dentro do palco ganham `ease: back` + motion blur automaticamente. |
| **Transições entre cenas** | **Whip pan**: a cena sai de lado e a próxima entra com borrão direcional forte no meio do movimento (claro ↔ escuro). | Palco: `"enter": "whip"` (padrão, `stage_enter`). B-roll: `"fx": "whip"` (entrada e saída; `whip_out: false` só na entrada). Toca um whoosh. |
| **Marca-texto** | Frase branca com uma palavra numa caixa amarela que "passa" por trás ("um **segredinho** meu"). | `keyword` com `"style": "marker"` e `"text": "um [segredinho] meu"`. Cor: `palette.marker` (padrão `#FFE14D`). |
| **Celular / processo** | Mockups de celular (Reels) com selo ✓ azul que "pula", setas → do vídeo cru ao resultado, janelas de app com prompt sendo digitado. | Ainda não implementado. Próximo passo sugerido: canal de sobreposição do HyperFrames (ver abaixo). |
| **Mascote** | Personagem pequeno flutuando (marca do canal). | Não usar sem um mascote do próprio usuário. |

## Princípios de movimento (vale para tudo)
1. **Nada entra sem movimento e nada se move sem rastro**: entradas deslizam 40–120 px com `ease-out`/`back` e motion
   blur proporcional à velocidade (`motion_blur: true`, padrão).
2. **Stagger**: elementos de uma lista entram um por vez, no instante em que são falados (`t` de cada item).
3. **Overshoot leve** (~6%) nos cards e no título do palco; o texto corrido entra sem overshoot.
4. **Elementos fixos de interface** (navegação, contador, PiP) dão sensação de "aula/produto" e de progresso,
   e isso segura a retenção ("onde estou e quanto falta").
5. **Duas superfícies só**: claro pastel ou marinho. Alterne entre elas nas viradas de capítulo, com whip pan.

## Quando usar
- Vídeos de explicação, tutorial ou "como eu faço": use o palco nos trechos de conteúdo (listas, passos, comparações)
  e o talking head puro nas opiniões e histórias.
- Vídeos temáticos (`theme: "vice"`): o palco funciona com janela escura. Mantenha os títulos do tema; o realce e o
  marca-texto também combinam.

## Próximo nível (não implementado)
Mockups de celular, janelas de app digitando, setas de processo e tipografia cinética por palavra ficam melhores em
HTML/GSAP. O caminho é um canal de sobreposição com transparência, renderizado no HyperFrames e composto pelo pipeline
por cima do A-roll, aproveitando os ~450 blocos do catálogo (`/hyperframes-registry`).
