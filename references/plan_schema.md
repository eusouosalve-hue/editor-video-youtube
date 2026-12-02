# plan.json — formato

O `plan.json` fica na pasta de trabalho e é o único arquivo que você escreve à mão por vídeo. Todos os tempos
(`src`, `t`, `key_captions`, `chapters`) estão em **segundos do vídeo CRU** (os mesmos de `words.txt`). O pipeline converte
sozinho para o tempo do vídeo final, mesmo depois dos cortes. Exemplo completo e real: `plan_example.json`.

## Campos de topo

| campo | tipo | padrão | para quê |
|---|---|---|---|
| `fixes` | `{errado: certo}` | `{}` | corrige palavras do Whisper nas legendas (compara o token exato, com pontuação) |
| `key_captions` | `[[ini, fim], ...]` | `[]` | trechos que ganham legenda. Use 10–15 frases de impacto |
| `captions` | `"all"` | ausente | legenda o vídeo inteiro (só se o usuário pedir) |
| `scenes` | lista | `[]` | telas de gráfico e chips (ver abaixo) |
| `end_card` | `{title, subtitle}` | `{"title":"Valeu!"}` | card final de 3,4 s. `null` desliga |
| `palette` | `{accent, bright, mid, soft}` em hex | verde do canal | ver style_guide.md |
| `music` | lista de faixas | `[]` | `{file, start?, until?, title, author, page, content_id}`. As faixas são tocadas em sequência com crossfade de 6 s e a última repete se faltar música. `file` é relativo à pasta de trabalho ou à pasta de assets |
| `music_db` | número | `-17.5` | volume da trilha em relação à voz (dB) |
| `target_lufs` | número | `-13` | loudness final do mix |
| `cut_swooshes` | bool | `true` | swoosh suave em alguns cortes (espaçados ≥3 s, fora das telas de gráfico) |
| `zoom_strength` | número | `1.0` | intensidade do zoom contínuo (0 desliga, 1.5 mais dinâmico) |
| `face` | `[x, y]` | auto (prepare.py) | ponto do rosto no quadro 1920×1080, para o zoom e o card dividido |
| `grade` | `{contrast, saturation, gamma}` | `1.05 / 1.05 / 0.98` | correção de cor leve |
| `chapters` | `[[t_src, "título"], ...]` | `[]` | capítulos. O primeiro deve ser `0` |
| `extra_sfx_credits` | lista | `[]` | `{title, author, role, page}` para SFX extras que você baixou |
| `easter_bird` | `{file, stem, gain_db}` | ausente | passarinho no canto superior direito. `file` = JSON com `chirps: [{t0, t1, ncc}]` em tempo do cru; `stem` = WAV dos piados reais devolvido ao mix; `gain_db` = ganho do stem (ver SKILL.md 3e) |
| `news_pops` | lista | `[]` | lower third de notícia: `{t, dur, tag, title, sub}`, com `t` em tempo do cru. Use `sub` para separar relato de confirmação |

## Cenas (`scenes`)

Toda cena tem `kind` e `src: [ini, fim]`. Cenas não podem se sobrepor (deixe pelo menos ~1 s entre elas).

### `kind: "chip"`: pílula discreta sobre o vídeo
`pos`: `"tl"` (topo esquerdo) ou `"tr"` (topo direito). `items: [{t, text}]` aparecem em sequência.
Um item toca uma notificação suave, vários tocam pops. Use para contexto ("Atualização do canal",
"Gravando no notebook") e para CTA ("Inscreva-se", "Like", "Comente").

### `kind: "split"`: o vídeo encolhe para um card à esquerda e o conteúdo aparece à direita (4–25 s)
`label` (texto CAIXA ALTA no topo), `title` (até ~35 caracteres; quebra em 2 linhas se precisar) e, no máximo,
cerca de 4 linhas de conteúdo combinando:
- `rows: [{type, t, text, value?, tag?}]`
  - `type: "num"`: linha numerada 01, 02... Opcional `tag: {t, text}` para uma etiqueta à direita.
  - `type: "x"`: linha com ✕ em destaque (algo deu errado).
  - `type: "check"`: linha com ✓.
  - `type: "kv"`: rótulo pequeno (`text`) + valor grande (`value`).
  - `type: "kvaccent"`: igual a `kv`, com o valor na cor de destaque (preços, números-chave).
- `stat: {t, big, label}`: número gigante + legenda ("3 sorteios por mês").
- `chips: [{t, text, accent?}]`: pílulas que quebram linha sozinhas.
- `footer: {t, text}`: pílula pequena no fim (CTA / conclusão).

### `kind: "full"`: tela cheia de gráfico, sem o vídeo (3–10 s; a voz continua)
`label`, `title` e UM bloco principal:
- `vs: [{t, small, big}]`: 2 cards lado a lado com "vs" (comparações).
- `checklist: [{text, t|null}]`: até ~6 caixas. Com `t`, a caixa é marcada naquele momento; com `null`, fica pendente.
- `chips: [{t, text, accent?}]`: pílulas centralizadas (listas curtas).
- `steps: [{t, text, num?}]`: 2–4 cards numerados (próximos passos).
- `rows` ou `stat`: também funcionam centralizados.

Mais um `footer` opcional.

### `kind: "broll"`: clipe de banco substituindo a imagem (a voz continua), 2–12 s
`clip` (caminho relativo à pasta de trabalho, ex.: `broll/B07_35008786.mp4`), `move`: `in` | `out` | `left` | `right` | `none`
(Ken Burns), `amount` (padrão 0.08), `clip_start` (s), `speed` (0.7–0.9 = câmera lenta para clipes curtos),
`cut: true` (corte seco, bom no cold open) ou `xf` (crossfade, padrão 0.22 s), `whoosh: true` (swoosh na entrada).
`text: {text, style, pos, t, size, sub}` cria uma palavra-chave sobre o clipe (ver abaixo).

### `kind: "keyword"`: palavra-chave integrada à imagem (NÃO é legenda)
`text`, `style`:
- `serif`: Instrument Serif itálico, elegante, com blur-in. É o padrão para conceitos e emoções.
- `mono`: etiqueta JetBrains Mono com borda, digitada letra a letra. Para nomes, listas e citações curtas.
- `bold`: Inter Black com impacto. Uma palavra de choque ("ABSURDO", "LUCRO?").

`pos`: `bl` (padrão serif) | `b` (padrão mono) | `c` | `l` | `r` | `t` | `tl` | `tr` | `br`.
Use `size` para ajustar: serif 124 (até 190 para uma palavra solta no centro de um B-roll); bold 110–150 em `l`,
para não cobrir o rosto. Opcionais: `sub` (linha menor sob o serif) e `scrim` (sombra difusa, padrão 80–95).
Some sozinha quando um card ou capítulo está na tela.

### `kind: "chapter"`: cartão de capítulo (serif itálico + numeral romano, fundo do clipe desfocado)
`src: [t, t]`, `title`, `label` (mono pequeno acima), `clip` + `clip_start` (fundo), `size`, `numeral` (auto I, II, …).
Com `break: 2.6–3.4`, a fala PARA nesse ponto, a música sobe (+9 dB, `break_music_boost`) e o cartão ocupa a pausa: um respiro.
Ponha `t` num silêncio entre frases (veja `words.txt`). Use 4–7 por vídeo de 10–15 min, um por ato da história.

## Campos extras de topo (modo cinematográfico)
- `theme: "dark"`: cards split/full escuros, combinando com B-roll e cor cinematográfica.
- `grade`: além de contrast/saturation/gamma, aceita `brightness`, `rs/gs/bs` (sombras), `rh/gh/bh` (altas luzes) e `vignette`.
  Look quente/escuro testado: `{"contrast":1.07,"saturation":0.92,"gamma":0.96,"brightness":-0.02,"rs":-0.02,"bs":0.03,"rh":0.05,"bh":-0.04,"vignette":0.42}`.
- `music[].at`: a faixa entra num ponto da história (tempo do cru) com crossfade. Use uma faixa por ato.
  `music[].gain_db` ajusta uma faixa específica.
- `music_swells: [[ini, fim, +dB]]`: sobe a trilha num trecho (ex.: cold open).
- `scenes[].sfx: [[arquivo, dB, "onset"|"peak", deslocamento]]`: SFX extra numa cena (ex.: `sfx_riser.mp3` no cartão-título,
  `sfx_sub_boom.mp3` numa revelação).

## Tema "vice" (vídeo temático de jogo/universo; testado no vídeo do GTA 6)
Ative com `"theme": "vice"`. A identidade vem do neon de pôr do sol:
- **Cores e fontes**: `palette.gradient` define 4 cores, do topo para a base (padrão `#FFD24A #FF7A3D #FF2E88 #9B30FF`).
  `fonts.display` é a fonte de impacto (padrão Anton) e `fonts.script` o letreiro neon (padrão Mr Dafoe). As fontes ficam em assets.
- **Palavras-chave**: `bold` vira Anton caixa-alta em degradê com contorno e brilho, e `serif` vira script neon.
  `mono` ganha borda rosa.
- **Capítulos**: viram "cartão de missão". `label` ("MISSÃO 01") em mono rosa, `title` em Anton degradê e `sub` em script neon.
- **Cards** `full`/`split` também usam títulos em Anton degradê, valores dos `vs` em degradê e cards violeta.
- `look: {"sunset": 0.2–0.35, "grain": 0.015–0.02}`: luz de pôr do sol vazando nos cantos do A-roll e grão de filme.
- **Outro universo** (ex.: MIR4): `palette.card`, `palette.line`, `palette.muted` e `palette.bg: [topo, base]` trocam o
  violeta fixo dos cards e do fundo (ex.: `#2A1416`, `#7A3A22`, `#C9A77A`, `["#120806", "#2A0A0E"]`).
- **Gameplay com facecam**: `pip_center: [x, y]` (rosto na facecam; o PiP recorta dali), `cam_anchor_fixed: true`
  (zoom ancorado em `eyes` sem subir para o terço superior). Ver SKILL.md 3d.
- `grade` aceita `rm/gm/bm` (meios-tons) e `curves` (ex.: `"0/0 0.25/0.21 0.75/0.70 1/0.93"`, que segura a parede branca estourada).

### Identidade "hextech" e legendas de gameplay (testado em 2026-11-25, vídeo de LoL)
Opções todas opcionais; sem elas o visual antigo não muda.
| campo | exemplo | para quê |
|---|---|---|
| `palette.card_outline` | `"#C89B3C"` | filete fino em todos os cards, na borda da janela do palco, no card de vídeo do `split` e na pílula da legenda |
| `palette.bg_glow` | `["#C89B3C", "#0AC8B9"]` | troca o brilho de pôr do sol do fundo dos cards por [brilho de baixo, luz fria no alto à esquerda] |
| `palette.stage_win` / `stage_glow` | `["#0A1A2E", "#04101C"]` / `"#0AC8B9"` | cores da janela do palco (no lugar do navy/violeta fixo). Com `stage_outer: "dark"`, o lado de fora usa o fundo do tema |
| `chapter_ornament` | `true` | filete ornamental com losangos que se abre sob o título do capítulo; o `sub` desce para baixo dele (com a fonte Cinzel o `sub` encostava no título) |
| `caption_y` / `caption_size` | `800` / `46` | altura (centro) e tamanho da legenda. Em gameplay, o padrão 1004 fica em cima da HUD: use ~800 |
| `caption_box` | `"#010A13C8"` | pílula escura (RRGGBBAA) atrás da legenda, para ler sobre o jogo |

### Cenas extras (funcionam em qualquer tema; o visual vice fica mais forte)
- `stinger`: tela de impacto estilo "WASTED"/"MISSION PASSED", 2–3 s.
  - `style: "wasted"`: a imagem fica cinza e o texto vermelho. Use num momento de derrota ("acabou", "já era").
  - `style: "passed"`: a imagem escurece e o texto sai em degradê dourado. Use num recorde ou conquista.
  - Campos: `text`, `sub`, `size`. Faz punch-in de zoom e SFX próprio (`sfx_map.wasted`/`passed`).
- `stars`: estrelas de "procurado" no canto superior direito.
  - `n: 5`, `label: "NÍVEL DE HYPE"`, `lit: [[t, k], ...]`: k estrelas acesas a partir de t. As que mudam piscam.
  - Ótimo para narrar uma métrica subindo e, depois, caindo.
- `phone`: celular que sobe na direita com mensagens.
  - `app`, `clock`, `msgs: [{t, from, text}]`. São no máximo 4 visíveis, cada uma com notificação (`sfx_map.msg`).
  - Use para "o que estão dizendo nas redes", sempre parafraseando a fala, sem inventar perfis reais.
- `broll` ganha 3 opções:
  - `pip: "br"|"bl"`: o rosto do criador num cartão com borda degradê. Mantém a conexão durante B-rolls longos.
  - `letterbox: true`: barras 2.39:1.
  - `fx: "flash"|"glitch"`: flash rosado ou separação RGB e fatias na entrada, com SFX (`sfx_map.flash`/`glitch`).
- Palavras `bold`, `stinger` e cenas com `"kick": true` dão um punch-in rápido de zoom (pattern interrupt).
- `sfx_map`: troca o SFX de qualquer função, ex. `{"wasted": ["sfx_v_bass_drop.mp3", -8]}`.
  Arquivos na pasta de trabalho têm prioridade sobre os do catálogo.

## Motion no estilo da referência 1 (ver `motion_ref1.md`)
| onde | campo | para quê |
|---|---|---|
| `full` | `"stage": true` (ou plano `"full_style": "stage"`) | palco: janela + PiP do apresentador + navegação de capítulos + contador |
| `full` (palco) | `subtitle`, `label` (eyebrow), `"enter": "whip"`/`"fade"` | subtítulo cinza, rótulo acima do título, transição (padrão `stage_enter` = whip) |
| títulos | `*palavra*` | destaca a palavra em `palette.highlight` |
| plano | `title_weight` (640), `motion_blur` (true), `stage_outer` ("light") | peso do título, rastro de movimento nas entradas, cor de fora da janela |
| `broll` | `"fx": "whip"`, `whip_out` | whip pan com borrão direcional na entrada (e na saída) |
| `keyword` | `"style": "marker"`, `"text": "um [segredinho] meu"` | marca-texto que varre por trás da palavra entre colchetes; cor `palette.marker` |

## Acabamento "caro" (ver `acabamento_caro.md`)
| onde | campo | para quê |
|---|---|---|
| cena `text` | `bg`, `text`, `anim`, `size`, `hl`, `color`, `lines: [{t, text, anim, xy?}]`, `stack`, `overlap: {title, script, gold?}`, `hush` | frase em tela sólida, com corte seco na entrada e na saída |
| `keyword` | `"style": "kinetic"`, `anim`, `text` com `*destaque*`, `size`, `weight`, `color`, `hl`, `hl_t`, `fill`, `shadow` (soft/hard/none), `glow`, `pos` ou `xy`, `stair`, `line_scale`, `drift`, `out` (cut/fade/through), `sync`, `bold`, `font` | texto animado sobre a imagem |
| `broll` | `card` (`true` ou `{bg, w, h, ar, cx, clips: [{clip, clip_start, ar, cx}]}`), `bw` (s), `fx`: `iris`/`zoom`/`vdrop` | vídeo em card, nasce em P&B, transições |
| cena `spot` | `x, y, r, zoom, dim` | lupa/holofote |
| cena `ui` | `type`: `chat` (`msgs: [{t, side, text, typing?}]`), `input` (`lines: [{t, text}]`), `button` (`label`, `click`), `subscribe` (`click`, `label`, `label_on`, `dy`), `progress` (`label`, `color`); `bg`, `scale` (1.3) | micro-interface; sem `bg`, fica sobre a imagem desfocada |
| `chapter` | `"style": "object"`, `clip_a` (close), `clip` (aberto), `title_at`, `size`, `color`, `bold`, `hush` | ritual de capítulo com título serifado |
| `look` | `halation` (0.5), `bloom` (0.12), `film_on` (`broll`/`all`) | textura de filme |
| plano | `music_hush: [[t0, t1, dB?]]`, `fx_per_min` (9), `palette.text_bg` | silêncio, orçamento de efeitos, cor do fundo `theme` |
| `sfx_map` | `kin_type`, `kin_wave`, `kin_drop`, `kin_pop`, `kin_slam`, `kin_swap`, `kin_lens`, `iris`, `zoom`, `vdrop`, `card_in`, `spot`, `ui_bubble`, `ui_type`, `ui_click`, `ui_in` | troca os sons padrão |

## Modo emocional (ver `video_emocional.md`)
| onde | campo | para quê |
|---|---|---|
| plano | `pauses: [[t_src, s, dB?], ...]` | segura o quadro e deixa a música subir antes/depois da frase (respiro escrito) |
| plano | `tail` (s), `fade_in`, `fade_out` | respiro depois da última palavra (o último `broll` com `src` até 600 cobre o tail) e fades |
| plano | `end_card: null` | sem cartão final |
| plano | `broll_grade` | correção própria dos B-rolls (o A-roll tratado usa `grade` neutro) |
| plano | `voice_eq` | filtros ffmpeg no lugar do equalizador padrão da voz |
| plano | `look_lut: {...}` + `grade.lut: "look.cube"` | correção global (`grade_lut.py --work $W` gera o LUT; rode antes do `aroll`) |
| `look` | `vig: {cx, cy, rx, ry, start, strength, gamma}` | vinheta no centro, aplicada no render depois da câmera, só no A-roll |
| cena `tone` | `vig` (0–1) | fecha ainda mais a vinheta (clímax, confissão) |
| `keyword` kinetic | `scrim` (~0.4) | o rodapé escurece de leve sob o texto (roupa clara); acima de 0.5 fica marcado |
| `music[]` | `xf` | duração do crossfade de entrada (0.2 = entrada seca) |
| `music_swells` | valor negativo | abaixa a trilha num trecho com fala |
| cena `tone` | `bw` (0–1), `dim` (0–1), `fi`, `fo` | o A-roll perde a cor ou escurece e depois volta |
| cena `sub` | `photo`, `crop: [x, y, tamanho]`, `title`, `sub`, `click`, `bell`, `accent`, `xy`, `scale` | inscreva-se + sininho com a foto do canal (`subscribe_pro.py`) |
| `keyword` kinetic | `behind: true` | **só se o usuário pedir** (usa recorte): texto atrás da pessoa (precisa de `aroll_matte.mp4`, gerado pelo `aroll` quando há `matte_bg.mp4`) |
| `keyword` kinetic | `strike` (t do cru), `strike_color` | traço que risca a palavra |
| qualquer cena | `sfx: []` | cala o som automático da cena |

## Sound design (ver `sound_design.md`)
| campo | padrão | para quê |
|---|---|---|
| `sound` | lê `W/sound.json` | `{smart, ambience: [...], foley: [...]}` direto no plano, ou `false` para desligar |
| `scenes[].amb` | — | `false` num `broll` impede a cama automática no rascunho do `sfx_plan.py` |

## Emendas e ritmo (feedback "vibe robótica")
| campo | padrão | para quê |
|---|---|---|
| `xf_micro` / `xf_cut` | 0.030 / 0.060 s | crossfade equal-power de áudio nas emendas (microcorte / corte de pausa) |
| `room_tone_db` | -10 | ar da sala contínuo sob a voz (`null` desliga); evita silêncio digital nas pausas |
| `micro_dissolve` / `cut_dissolve` | 3 / 0 quadros | dissolvência curta de vídeo nos microcortes (esconde o pulo da cabeça) / nos cortes reais |

## Ferramentas instaladas pelo setup
| campo | padrão | para quê |
|---|---|---|
| `scene_guard` | `true` | PySceneDetect: desloca o `clip_start` do B-roll para longe de trocas de plano nas bordas |
| `denoise` | `"auto"` | DeepFilterNet na voz (`"off"` = afftdn do FFmpeg) |
| `denoise_db` | `18` | limite de atenuação do DeepFilterNet (mais alto = mais agressivo e menos natural) |

## Câmera virtual (gerada por `plan_camera.py`; ver `camera.md`)
| campo | tipo | padrão | para quê |
|---|---|---|---|
| `camera` | `"off"` ou `{events: [...]}` | lê `W/camera.json` | `"off"` = zoom automático antigo. Os eventos também podem vir inline. |
| `eyes` | `[x, y]` | `meta.json → eyes` (YuNet) | linha dos olhos, âncora dos zooms |
| `reset_smooth` | s | `0.6` | duração do reset suave (ease-out cúbico) |
| `cam_min_gap` / `cam_max_static` | s | `3` / `12` | limites que o `info` valida |

Eventos (`t` no vídeo cru):
- `{"type":"punch","t":..,"scale":1.15|1.22}`
- `{"type":"slow","t":..,"to":1.08,"dur":4–8}`
- `{"type":"reset","t":..,"mode":"cut"|"smooth","hidden":true?}`

Com câmera ativa, os antigos `zoom_strength`, `kick` e push-in de `key_captions` são ignorados: quem manda é o plano.

`t` de cada elemento = o momento (no vídeo cru) em que a pessoa FALA aquilo. Pegue em `words.txt`.
O pipeline nunca deixa um elemento aparecer antes da animação de entrada da cena terminar.
