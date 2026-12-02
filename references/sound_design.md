# Sound design: escolher SFX pelo contexto (2026-11-29)

Pedido do usuário: "usar sfx de forma mais inteligente, escolhendo para criar ambientação". Biblioteca dele:
`<sua pasta de SFX>` (mais os padrões do canal em `assets`). **Não use aniops.cc** (o usuário descartou: é
banco de clipes de anime e jogo, sem SFX). Você não ouve: tudo aqui se apoia em medida, e isso vai dito na entrega.

## Fluxo
1. `& $PY "$SK\scripts\sfx_index.py" --lib "<pasta sfx>"` — incremental; rode quando a pasta mudar. Mede cada som (duração útil, ataque,
   brilho, graves, loudness, estabilidade), ouve o conteúdo com a YAMNet, recorta golpes de arquivos com vários e acha a melhor janela
   de ambiente. Saída: `assets\sfx_library.json`. (~1 s por som.)
2. Plano pronto → `& $PY "$SK\scripts\sfx_plan.py" --work $W` → `sound.json` + `sound_plan.md`. **É rascunho: leia e edite.** Troque, tire
   e acrescente o que o julgamento pedir (próxima seção).
3. `pipeline.py audio` usa `sound.json` sozinho e imprime `sound design: ...`. `"sound": false` no plano desliga (o áudio volta a ser
   idêntico ao de antes).
4. Buscar à mão: `& $PY sfx_design.py "chuva noite" --role ambience`, `... "carro passagem" --role foley`, `--role whoosh --dur .6
   --energy .3`. Papéis: `ambience whoosh hit riser glitch transition texture foley ui magic` (+ `meme` e `game`, só a pedido).

## Como pensar (as quatro camadas)
| camada | pergunta | regra |
|---|---|---|
| **Cama** (ambience) | onde estamos? | só sob B-roll, capítulo ou cold open; entra 0,35 s antes da imagem e sai 0,6 s depois. Mesmo lugar por perto = mesma cama. Rosto falando fica só com o room tone |
| **Cena** (foley) | o que se vê se mexendo? | o som do objeto que está na tela, no quadro em que ele age. Até 4/min, ≥ 4 s entre eles, o mesmo assunto uma vez a cada 40 s |
| **Pontuação** (whoosh, hit, riser) | o que muda de estado? | 1 som por movimento, 2 no máximo empilhados. Energia do som = energia do movimento. Rajada usa o mesmo som |
| **Silêncio** | o que merece peso? | antes do golpe (`hush`). Se tudo tem som, nada impacta |

- **Nada literal em fala figurada**: "explodiu de views" não é explosão; frase negada não ganha som. Metáfora só quando a tela também
  a mostra (cadeado em "exclusivo" com card).
- **Riser termina no evento** (`"align": "peak"` no instante do golpe), nunca começa nele.
- **Distância**: `lp` 1500–3000 para som longe ou fora de quadro, `room` `small`/`big` para interior e túnel, `pan` ±0,3–0,5 para o
  que cruza a tela (na direção do movimento), `speed` 0,8 para pesar, `reverse` para sucção antes de um corte.
- **Coerência de época**: VHS/filmadora/película queimada para memória e passado; HUD/dados/glitch para tecnologia; papel, porta,
  relógio e coração para histórias humanas.
- **Humor**: `meme` e `game` só se o usuário pedir ou se o vídeo for de zoeira.

## Níveis (LU em relação à voz, medidos por loudness momentânea)
cama −23 (sobe 6 dB nas pausas) · foley −12 · whoosh −13 · transição −14 · riser −13 · UI −15 · textura −18 · golpe −8 (−5 só no
clímax). Som com mais de 40% de energia em 1–4 kHz sobre a fala é recortado em 2,4 kHz e recua 2 dB, sozinho. Cama com burburinho
entra abafada em 1,7 kHz, para virar clima e não palavra.

## Vetos automáticos
Brilhante (> 3 kHz ou > 20% agudo; "shine/glitter/shimmer" sempre), fala perceptível, parece música, estourado, muito baixo,
duplicado e **origem incerta** (nomes de Epidemic `ES_`, getmp3/ezmp3/y2mate, animes, Minecraft, Pokémon, Spongebob). Para forçar:
`"file"` com o caminho no `sound.json`, ou `--risky`/`--bright` na busca. **As vozes de anime nunca entram sozinhas**: são trechos de
obras e podem gerar reivindicação. A licença da biblioteca não foi verificada: os créditos listam cada arquivo usado.

## `sound.json`
```json
{"smart": true,
 "ambience": [{"src": [18.8, 25.3], "tags": "multidão show", "lu": -23, "lp": 1700, "lead": 0.35, "tail": 0.6, "gap": 6}],
 "foley": [{"t": 233.8, "tags": "carro passagem", "role": "foley", "align": "peak", "lu": -13, "pan": 0.45, "max": 3.5},
           {"t": 460.0, "role": "riser", "length": 2, "align": "peak", "lu": -13}]}
```
`file` fixa o arquivo; sem ele, `tags`/`role`/`length`/`energy` escolhem. `take` = qual golpe do arquivo; `off` desloca; `carve`, `hp`,
`room`, `reverse`, `speed`, `fi`, `fo` tratam. `smart: true` troca whooshes e golpes padrão por irmãos da biblioteca, variando; UI,
digitação e riser dos capítulos continuam os aprovados. Os sons usados são copiados para `$W\sfx_usados`.

## Vídeo emocional
Camas de -19 a -27 LU, sons de cena graves e filtrados, `"sfx": []` no clímax e em palavras em sequência. Ver `video_emocional.md`.

## Vertical (`reel_mix.py`)
- `--ambience amb.json`: `[{"t0", "t1", "tags", "lu": -20, "lp", "room", "gap"}]`.
- `--sfx` aceita objetos no meio das listas antigas: `{"t": 6.2, "tags": "carro passagem", "role": "foley", "align": "peak", "lu": -11}`.
- No vertical tudo é 2–3 LU mais alto (celular). Cama só de 2 s para cima; troca de cama na troca de bloco (pílula vermelha e azul com
  mundos sonoros diferentes).

## Testado
Regressão: sem `sound.json`/campos novos, o áudio sai byte a byte igual. Com tudo ligado, a fala reconhecida por transcrição ficou em
89,6% de igualdade com a voz limpa, contra 90,3% do mix antigo (diferença de ruído do método).
