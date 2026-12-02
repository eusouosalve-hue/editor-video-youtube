# Acabamento "caro" (material de treino 1, "Make Your Edits Look Expensive", 2026-11-29)

O usuário deixou um vídeo-aula de edição (4:35 de conteúdo + tela final) como treino para o horizontal, com adaptação ao
vertical. Ele **ensina** e **aplica** o que ensina. Tudo abaixo foi medido quadro a quadro (`analyze_reference.py`).
Código: `scripts/expensive.py` (horizontal) e `assets/reels/caro_kit.js` (vertical). Tudo é opcional no plano.

## A tese do vídeo (é a regra nº 1)
**Caro não é fazer mais, é fazer menos e melhor.** Antes de cada efeito: "eu preciso dele ou estou entediado?". Visual limpo,
movimento com intenção, e cada escolha (fonte, cor, som, movimento) igual de cuidada. O `info` mostra o orçamento
(efeitos por minuto, % de tela sólida) e avisa quando passa.

## O que foi medido
| tema | medida | leitura |
|---|---|---|
| Ritmo | 128 cortes secos em 275 s (28/min); mediana 1,3 s, média 2,1 s, máximo 11 s; 16 planos < 0,5 s e 24 > 4 s | **contraste**, não velocidade: rajada curta e depois um plano longo que respira |
| Paradas | 31% dos quadros quase parados; 46 pausas de quadro ≥ 0,5 s | o texto entra rápido e **fica parado** para ser lido |
| Fundo | imagem 40%, branco 27%, cor sólida 23%, preto 10% | o fundo **codifica o bloco**: branco = explicação, preto = peso/intimidade, verde = anúncio, imagem = exemplo |
| Fala | 173 palavras/min, 79% do tempo com voz | os 21% restantes são rituais de capítulo e demonstração de som |
| Som | −13,5 LUFS, LRA 4,2. Quedas a −26…−44 dB antes de golpes (0:58, 0:59, 1:30, 1:46, 2:48, 3:57) | **silêncio antes do impacto** |
| Entrada de card | 0,60 → 1 em 8 quadros, distância restante cai pela metade a cada quadro (expo-out), desfoque nos 3 primeiros, **sem overshoot** | depois fica parado |
| Texto em onda | 1 letra/quadro; cada letra sobe ~0,7 em, passa ~0,15 em e assenta em ~0,6 s | frase de contexto |
| Texto em queda | 1 palavra a cada 2 quadros, de 1,5 em abaixo, com rastro vertical e overshoot; o destaque **varre letra a letra** | promessa, virada |
| Golpe | a frase inteira em 3 quadros com borrão vertical, depois 0,965 → 1 | conclusão curta ("mas melhor") |
| Máquina de escrever | ~1 letra/1,3 quadro, colada na fala | frase íntima em fundo preto |
| Troca seca | uma palavra gigante por vez, trocando no corte da fala | clímax de uma frase |
| Íris | ~35% do raio no 1º quadro, 58% no 2º, 77% no 4º; borda difusa que afina; imagem 1,07 → 1 | sair do texto para a imagem |
| Deriva | fundo preto encolhe −1,9 a −3,4%/s; lista cresce ~+4%/s; texto em branco fica parado | nada "morto" no escuro |
| Cor (antes → depois) | saturação 41 → 129, mediana 49 → 41, altas luzes neutras → (227,185,138), sombras quase neutras | quente nas altas, preto limpo, contraste em S |

Limite da medida: a sincronia som-corte não deu para separar da voz e da trilha (62% dos cortes com subida de grave, contra
50% ao acaso). Vale o que o vídeo **diz**: som em tudo, até no clique mais discreto.

## As cinco lições e como aplicar aqui
1. **Menos efeitos** → orçamento: até ~9 momentos por minuto (`fx_per_min`) e até 35% de tela sólida/card. Um elemento
   alto por quadro.
2. **Fontes** → uma família limpa para tudo (Inter 640, tracking −0,032, minúsculas naturais) + **uma** serifada de título
   + **uma** script de detalhe. O título de capítulo muda de personalidade conforme o assunto; a legenda nunca.
3. **Cor e textura** → curva em S, altas quentes, saturação, grão, **halation** (aura vermelha só na borda da alta luz), vinheta.
   `look: {"grain": 0.008, "halation": 0.5, "bloom": 0.12}`. Vale só no B-roll por padrão (`film_on: "all"` inclui o rosto:
   cuidado com a parede branca do quarto dele). Nunca escureça o rosto para imitar a referência.
4. **Som** → whoosh no movimento, grave no impacto, clique discreto na interface, digitação na máquina de escrever,
   **som diegético** no ritual de capítulo (agulha, tecla, fita) e silêncio antes do golpe. O filtro de brilho continua valendo.
5. **Movimento** → nunca linear: expo-out para entrar, mola só em letras/palavras, expo-in para sair. Rastro na direção do
   movimento. Card não quica.

## Ritmo adaptado a este canal (importante)
A mediana de 1,3 s **não** deve ser copiada no talking head: o usuário já reprovou "cortes muito dinâmicos". Copie o contraste:
- 2 a 4 **rajadas** por vídeo (4–8 s, planos de 0,6–1,2 s) no gancho, na virada e no clímax; entre elas, o rosto respira
  (cadência da câmera virtual, ≥ 1,6 s de rosto entre telas).
- Depois de cada rajada, um plano parado ≥ 2 s.
- Tela de texto: 0,8–2,5 s, só em frase que muda o rumo. Nunca duas seguidas sem imagem ou rosto entre elas.

## Receitas (plan.json)
| efeito | como escrever |
|---|---|
| Frase na tela | `{"kind":"text","src":[a,b],"bg":"black\|white\|green\|#hex\|theme","text":"se você *pensar*","anim":"wave"}` |
| Várias frases | `"lines":[{"t":..,"text":..,"anim":..}, …]` (troca seca; `"stack":true` empilha, usando `xy` em cada linha) |
| Título de abertura | `{"kind":"text","src":[a,b],"bg":"black","overlap":{"title":"GTA 6: SEM NOVOS","script":"Criadores"}}` |
| Texto sobre imagem | `{"kind":"keyword","style":"kinetic","anim":"drop","text":"…*destaque*","pos":"b"}` ou no `text` de um `broll` |
| Palavra gigante por palavra | `"anim":"swap","color":"#FFE60A","shadow":"hard"` (segue a fala sozinho) |
| Palavra que passa pela câmera | `"out":"through"` |
| Escada | `"text":"o jeito mais rápido\nde deixar\nbarato","stair":90,"line_scale":[1,1,0.8]` |
| Vídeo em card | `broll` com `"card":{"bg":"white"}`; até 3 lado a lado: `"card":{"clips":[{"clip":..},{"clip":..}]}` |
| Transição | `broll` com `"fx":"iris"` (texto → imagem), `"zoom"` (mergulho), `"vdrop"` (a cena cai no lugar) |
| Nasce em P&B | `broll` com `"bw":1.6` |
| Lupa | `{"kind":"spot","src":[a,b],"x":..,"y":..,"r":330,"zoom":1.2}` |
| Ritual de capítulo | `chapter` com `"style":"object","clip_a":"close.mp4","clip":"aberto.mp4","title_at":1.5,"break":3.4,"hush":true` e SFX diegético em `sfx` |
| Chat / campo / botão | `{"kind":"ui","type":"chat\|input\|button\|progress", …}` com `"bg"` ou, sem ele, sobre a imagem desfocada |
| Inscreva-se | `{"kind":"ui","type":"subscribe","src":[a,b],"click":t}` |
| Silêncio antes do golpe | `"hush":true` na cena (0,45 s; aceita número) ou `"music_hush":[[t0,t1]]` no plano |

Animações: `type wave drop pop slam swap blur lens cut`. `type` e `swap` seguem a fala sozinhas; nas outras, `"sync":true`.

## Escolha da animação (uma por intenção)
`type` = pensamento íntimo · `wave` = contexto/pergunta · `drop` = promessa/virada · `slam` = conclusão de 1–3 palavras ·
`swap` = clímax · `pop` + `fill` = ironia/leveza (fundo branco) · `lens` = palavra-tema única · `blur` + `glow` = peso em fundo preto.
Não use mais de 4 tipos no mesmo vídeo.

## Estrutura narrativa copiável
Problema reconhecível (0–8 s) → golpe com nome ("realidade") → causa → consequência → **virada "mas não você"** com imagem que
ganha cor → título com silêncio → 4 ou 5 blocos, cada um com ritual próprio e **antes/depois** → CTA com identidade visual
separada (cor de fundo só dele) → despedida com botão animado. Metáforas filmadas no lugar de gráfico: relógio = realidade,
lupa = viés, caderno riscado = erro.

## Não copiar
- Cenas de filmes, clipes e comerciais de terceiros (ele usa Apple, Scream, shows). Use B-roll licenciado ou do usuário.
- Interlúdio de venda de 35 s no meio do vídeo (3:20–3:56): é onde o ritmo dele cai.
- Cortes de 0,1–0,3 s em sequência e telas "sem nada" por mais de 1,5 s fora de capítulo.

## Cuidados técnicos
- Texto cinético no centro sobre o rosto: o `info` avisa; use `pos` b/bl/l ou `xy`.
- Cada quadro de texto animando custa ~80 ms e parado ~30 ms no render.
- Fontes usadas já estão no catálogo (Inter, Instrument Serif, Mr Dafoe, Anton). Serifada fina pede `bold: 0.012`.
- `size` dentro do `text` de um `broll` só vale para o estilo `kinetic` (os estilos antigos continuam ignorando, para não mudar vídeos aprovados).
