---
name: editor-video-youtube
description: Edita vídeos de YouTube (talking head / vlog / opinião / tema de games e tecnologia) e reels/shorts verticais com narração (ex.: ElevenLabs) de ponta a ponta a partir de uma pasta com o vídeo cru e referências (estilo, paleta de cores). Entrega o vídeo final 16:9 com cortes de silêncio, zoom suave, B-roll de bancos gratuitos e do YouTube, motion graphics, tipografia cinematográfica, color grading, SFX e trilha do Pixabay, voz tratada e mixada. Gera também título, descrição com capítulos, tags e a lista de créditos para contestar Content ID. A thumbnail é feita pelo próprio usuário. Use sempre que o usuário pedir para editar, montar, cortar ou finalizar um vídeo para o YouTube, disser que "dropou" ou colocou um vídeo cru numa pasta, ou pedir título, descrição ou tags de um vídeo, mesmo sem citar a skill.
---

# Editor de vídeo para YouTube

Transforma uma pasta com **vídeo cru + referências** em tudo que vai para o YouTube:

- vídeo final 1080p
- título, descrição e tags
- créditos de música, SFX e B-roll

**Thumbnail: não faça.** Desde 2026-11-18 o usuário faz a thumbnail manualmente. Só gere uma se ele pedir
explicitamente; os scripts `thumbnail.py` e `thumbnail_collage.py` continuam na pasta para esse caso.

O trabalho pesado (cortes, render, mix) fica em scripts. A sua parte é o julgamento editorial: ler a
transcrição e decidir o que vira gráfico, legenda, capítulo e título. Esse julgamento é o que deixa o vídeo bom.

Antes de planejar, leia `references/style_guide.md`: ele traz as preferências que o dono do canal já aprovou.

## Variáveis usadas abaixo
- `$SK` = pasta desta skill. `$CFG` = `%LOCALAPPDATA%\yt-video-editor\config.json`, com os caminhos de `python`, `ffmpeg` e `assets`.
- `$PY` = o `python` do config (venv da skill). Rode os scripts com `& $PY "$SK\scripts\<script>.py" ...`.
- `$W` = pasta de trabalho, **sempre** em `%LOCALAPPDATA%\yt-video-editor\projects\<slug-ascii-do-video>`.
  Caminho sem acento evita falhas do OpenCV no Windows, e a pasta persiste entre sessões.
- `$OUT` = a pasta que o usuário indicou (onde estão os arquivos). As entregas finais vão para lá.

## Fluxo

Use a lista de tarefas e avise o usuário em uma linha a cada etapa. Comandos longos rodam em segundo plano.
Tempos em CPU de notebook, para um vídeo de 5 min:

| etapa | tempo aproximado |
|---|---|
| transcrição | ~10 min |
| aroll | ~6 min |
| render | ~12 min |

### 1. Inventário
Liste a pasta e classifique cada arquivo:
- **Vídeo cru:** o maior vídeo, normalmente horizontal.
- **Paleta:** imagem de blocos de cor com códigos hex. Leia os hex e mapeie conforme o style_guide.
- **Referências de estilo:** demais vídeos e imagens.

Veja as referências por amostragem de frames: `ffmpeg -vf "fps=1/8,scale=384:-1,tile=4x4"`. Referências são
**guia de estilo**, não material para inserir no vídeo: quase sempre são conteúdo de terceiros. Só insira uma
referência se o usuário disser que ela é B-roll dele.

Pergunte apenas o que for genuinamente ambíguo (ex.: dois vídeos crus). No resto, decida e siga.

### 2. Ambiente (1ª vez; é idempotente)
`powershell -ExecutionPolicy Bypass -File "$SK\scripts\setup.ps1"`

Ele encontra ou instala:
- ffmpeg (build completo do Gyan) e Python 3.12, via winget no escopo de usuário;
- yt-dlp e Deno, para o B-roll do YouTube;
- **PySceneDetect**: o pipeline detecta as trocas de plano dentro de cada B-roll e desloca o `clip_start` para não
  "piscar" outro plano na entrada ou na saída (`scene_guard`). Clipes curtos demais viram aviso no `info`;
- **DeepFilterNet** (`bin\deep-filter.exe`): limpeza de voz por IA no `audio`, no lugar do `afftdn`.
  - Usa limite de 18 dB (`denoise_db`) para a voz soar natural; `"denoise": "off"` desliga.
  - No teste, derrubou o piso de ruído de -64 para -84 dB;
- **WhisperX** num venv separado (`venv-align`), para o alinhamento fino das palavras (abaixo);
- o detector facial YuNet, para a linha dos olhos da câmera virtual.

Também cria o venv (faster-whisper, opencv, rembg) e baixa a fonte Inter mais os SFX e trilhas padrão.
O HyperFrames (`npm i -g hyperframes`, HTML → MP4) está instalado à parte, para motion graphics complexos.
Use a skill `hyperframes` quando um gráfico pedir animação que o pipeline não faz.

### 3. Preparar + transcrever
```
& $PY "$SK\scripts\prepare.py" --src "<vídeo cru>" --work $W
& $PY "$SK\scripts\transcribe.py" --work $W            # segundo plano; --model small se o vídeo tiver > 20 min
& $PY "$SK\scripts\analyze_cuts.py" --work $W
```
- `prepare.py` normaliza VFR, resolução e fps estranhos, além de vídeo vertical (centraliza com fundo desfocado).
  Também detecta o rosto.
- **Alinhamento fino (WhisperX)**, logo depois da transcrição e antes do `analyze_cuts`:
  `& $CFG.python_align "$SK\scripts\align_words.py" --work $W`. Use o Python do **venv-align**, não o `$PY`.
  - Os tempos de cada palavra passam a ter ~20–50 ms de erro, contra 100–300 ms do faster-whisper. Isso melhora cortes,
    o encaixe do B-roll, o vício de vogal e os punch-ins.
  - O original fica em `transcript_whisper.json`.
  - Na 1ª vez, ele baixa o modelo wav2vec2 de português (~1,2 GB).
- `analyze_cuts.py` gera `keep_raw.json`. Os padrões dão o ritmo natural aprovado: o usuário reclamou de cortes
  "muito dinâmicos" com margens menores. Só mude se ele pedir mais dinamismo:
  `--pad-a 0.12 --pad-b 0.09 --min-cut 0.26 --min-seg 0.5`.

### 3b. Modo cinematográfico (B-roll + tipografia + capítulos)
Use quando o usuário pedir B-roll, bancos de vídeo, storytelling ou "estilo da referência", ou quando a referência
for um vídeo cinematográfico com cortes para B-roll. É o padrão que o canal aprovou para vídeos de reflexão/opinião.
1. Estruture a fala em **cold open + 4–7 atos**. Cada ato abre com um cartão `chapter` com `break` (pausa de respiro).
2. Faça um B-roll a cada ~10–20 s, ilustrando o que é dito. Prefira metáforas visuais. Siga `references/stock_footage.md`:
   busca no Pexels → folha de contato (`thumbsheet.py`) → escolha visual → `fetch_media.py`. Rode o download em
   segundo plano enquanto escreve o plano. Quando os bancos não tiverem o assunto (jogo, produto, evento), use
   `fetch_youtube.py` (seção 4b): Creative Commons por padrão, e material oficial sem CC só com o OK do usuário.
3. As palavras-chave viram `keyword` (serif, mono ou bold) sobre o B-roll ou sobre o talking head. Deixe `key_captions`
   vazio, a não ser que o usuário peça legenda.
4. Dados (preços antes × hoje, listas, passos) viram cards `full`/`split` com `"theme": "dark"`.
5. Use uma trilha por ato (`music[].at`), com uma busca de clima no Pixabay ("cinematic documentary", "reflective piano",
   "ambient technology"). Os SFX por função já vêm do mapa `SFX` do pipeline (riser-hit nos capítulos, sopro de ar no
   serif, digitação no mono, impacto no bold). Extras do catálogo: `sfx_riser`, `sfx_sub_boom`. Nunca use `sfx_shimmer`:
   o usuário reprovou o "brilho".
6. Use a cor cinematográfica (`grade` quente/escuro em plan_schema.md). Atenção: o `aroll` lê o `grade` do plano, então
   grave o `grade` no plan.json ANTES de rodar o aroll.

Densidade testada para 12 min: 6 capítulos, ~45 B-rolls, ~40 keywords, 7 cards, 7 trilhas e ~135 SFX. Render em ~45 min.

### 3c. Vídeo temático (o vídeo "vira" o universo do assunto: jogo, filme, marca)
Pedido do usuário: "estilo, motion graphics, fontes, cores e color grading em cima do tema", com nível de editor sênior
focado em retenção. Referência testada: GTA 6 com `theme: "vice"` (ver plan_schema.md). Para outro universo, troque
`palette.gradient`, `fonts` e os SFX de `sfx_map`; a mecânica é a mesma.
1. **Identidade**:
   - Ache 2 fontes OFL que lembrem o universo (Google Fonts via `raw.githubusercontent.com/google/fonts/main/ofl/...`).
     Evite fontes proprietárias do jogo.
   - Monte um degradê de 4 cores do material oficial e teste o `grade` num frame com
     `ffmpeg -ss 100 -frames:v 1 -filter_complex "split=3..."`, lado a lado.
2. **B-roll do próprio jogo**: os trailers oficiais e as gameplays vêm de `fetch_youtube.py`, com o OK do usuário para
   material sem CC. Siga `storyboard`, depois a escolha visual, depois `grab` com `--allow-noncc`.
   - Evite frames com legenda queimada ou HUD de outro criador.
   - Vídeos com restrição de idade falham sem cookies: pule.
3. **Estrutura em "missões"**: cold open de 15 s com cortes secos, flash e a frase-tese em `bold`; depois 5–7 capítulos
   `MISSÃO 0X`.
4. **Mecanismos de retenção**, um a cada 5–10 s:
   - B-roll com PiP;
   - `bold` com punch-in;
   - `stinger` em 1–2 viradas ("MISSÃO CUMPRIDA" no auge, "WASTED" na queda);
   - `stars` como métrica que sobe e depois cai (callback);
   - `phone` para "o que dizem nas redes";
   - cards de dados com títulos temáticos.
5. **Música por BPM no clima do universo**: synthwave/retro 80s para Vice, phonk/trap no meio. Use `audio_analyze.py`.
   Os SFX temáticos (flash, bass drop, mission complete, notificação) passam pelo mesmo filtro de brilho
   (< 3 kHz, < 20% agudo).

6. **HyperMotion (pedido do usuário: "garanta que o vídeo tenha hypermotion.tech")**: use 2–4 peças por vídeo nos
   momentos que pedem algo além de B-roll. Exemplos: globo 3D girando até um país citado, tipografia cinética em loop
   para listas faladas ("vídeo, live, várias coisas") e fundo de fluido neon. Siga `references/hypermotion.md`.

Densidade testada (GTA 6, 9 min): 7 capítulos, 52 B-rolls (21 do jogo), 30 keywords, 7 cards, 2 stingers, 3 HUDs de
estrelas, 1 celular, 6 trilhas e 147 SFX. Render em ~45 min.

**Vício de vogal arrastada ("eeee", "entãooo")**: depois do `analyze_cuts.py`, rode
`fix_fillers.py --work $W --dry` para ver a lista e então `fix_fillers.py --work $W --min-run 0.55 --keep 0.24`.
O script encurta só as vogais sustentadas e estáveis (mais de 0,55 s), mantendo 0,24 s para a palavra soar natural.
Ele nunca remove palavras. Em 12 min isso deu 33 encurtamentos (~16 s). Mais agressivo que isso começa a soar robótico.

**SFX e música com critério (feedback do usuário: nada de "brilho"/sparkle, efeitos profissionais)**:
- Antes de adotar qualquer SFX novo, rode `audio_analyze.py sfx <arquivos>`. Rejeite os que têm brilho > 3 kHz
  ou agudo > 20% (soam como chiado). Para transições, prefira whooshes e hits graves de sound designers (SoundReality,
  AudioPapkin, Universfield, Liecio). O mapa por função está em `SFX` no pipeline (`sfx_style`: `cinematic` | `ui`).
- Escolha as trilhas com `audio_analyze.py music <pasta>` (BPM, energia, dinâmica, intro) para montar uma curva:
  abertura crescente (~100 BPM), ato explicativo com pulso estável (dinâmica < 3), pico no meio do vídeo
  (110–120 BPM, onde a audiência mais cai), ato reflexivo com groove (80–90 BPM, não piano solto) e um fechamento
  que cresce. Evite faixas com dinâmica > 6 sob narração.
- Uma trilha com `at` no ponto de um capítulo com `break` entra **sincronizada na batida**: o 1º tempo forte cai no
  hit do título (automático). Fora de capítulos, o `at` faz um crossfade de 6 s.

### 3d. Gameplay com facecam + retenção (testado em 2026-11-20, vídeo de MIR4)
Quando o vídeo cru é uma gravação de tela do jogo com a facecam já "queimada" num canto:
- **Cold open e reordenação**: se o começo é intro/CTA/aviso longo, abra com a frase mais forte do assunto e leve o
  CTA para depois. Use `scripts/reorder_source.py` (depois de `align_words`, antes de `analyze_cuts`) e explique ao
  usuário a nova ordem. Corte só repetição pura ("vou tentar trazer outros vídeos…"), nunca informação.
- **Âncoras**: `"eyes": [x, y]` no centro da AÇÃO (personagem), não no rosto, com `"cam_anchor_fixed": true` (a ação
  não sobe para o terço superior). Punch-ins de até 1.22 ainda deixam a facecam visível.
- **PiP**: `"pip_center"` = rosto dentro da facecam e `"pip_crop"` ≈ altura da facecam (ex.: 330). Assim o PiP dos
  B-rolls e do palco mostra o criador e não a gameplay.
- **Tema de outro universo**: `theme: "vice"` com `palette.gradient`, `card`, `line`, `muted` e `bg` trocando o violeta
  (MIR4: dourado → carmim), fontes OFL (Cinzel Black via `fontTools.instancer` + Kaushan Script), SFX graves do
  universo (gongo/taiko) em `sfx_map`. Espadas e metais quase sempre reprovam no filtro de brilho.
- **B-roll claro demais** para texto em degradê: escureça o arquivo (`eq=brightness=-0.2:gamma=0.85,vignette`) em vez
  de aumentar o texto.
- **Nunca rode WhisperX e um ffmpeg pesado ao mesmo tempo** (falta de memória). E rode `aroll`/`audio` em paralelo
  só com `cd` dentro de cada subshell, senão o log cai na pasta do usuário.

### 3e. Easter egg de som real e pop de notícia (testado em 2026-11-22, vídeo do GTA 6)
Quando o usuário pede um elemento visual sincronizado com um som captado (ex.: passarinho ao fundo):
- **Detecção confiável, nesta ordem**: separe a voz com DeepFilterNet (`deep-filter.exe -D -o out raw48.wav`), calcule
  o resíduo (cru − voz), olhe o espectrograma, recorte 5–7 exemplos reais e faça template matching
  (`cv2.matchTemplate`, NCC ≥ 0,5, só na banda do som). **Confira os candidatos visualmente.** Exemplo completo em
  `projects/gta_horizontal/bird/`. `detect_birds.py` e `detect_birds_ai.py` servem só de triagem: confundem fala com pio.
- **Preserve o som**: o denoise apaga o pio. Gere um stem do resíduo filtrado na banda e use `"easter_bird"` no plano
  (ver `plan_schema.md`). O overlay é `bird_overlay.py`: bico abre em cada pio, notas saem para a esquerda.
- **Você não ouve o áudio**: diga isso na entrega e peça para o usuário conferir os momentos.
- **Pop de notícia** (`"news_pops"`, `news_pop.py`): pesquise antes. Se a data é rumor, a manchete diz "provavelmente"
  e a linha menor diz quem relatou e que a empresa não confirmou. Avise se a narração afirmar mais do que as fontes.
- **Alinhamento**: `align_words.py` agora alinha um segmento por vez. Se a duração após os cortes cair muito em
  relação à fala, confira a ordem das palavras antes de renderizar (o bug antigo apagava fala real).

### 3f. Acabamento "caro" (material de treino 1, 2026-11-29): padrão para os próximos vídeos horizontais
Leia `references/acabamento_caro.md` antes do plano. Ele traz o que foi medido na referência, as receitas e os limites.
- **Regra nº 1**: menos e melhor. O `info` imprime `acabamento: N momentos (x/min), y% em tela sólida` e avisa excesso
  (> 9/min ou > 35%). Cada efeito precisa explicar algo.
- **Ritmo por contraste**: 2–4 rajadas curtas por vídeo e, entre elas, o rosto respira. Não copie os cortes de 1,3 s da
  referência no talking head: o usuário já reprovou "cortes muito dinâmicos".
- **Kit** (`scripts/expensive.py`, tudo opcional; sem os campos, o vídeo sai idêntico ao de antes): `kind: "text"`, `"ui"` e
  `"spot"`; `keyword` `"style": "kinetic"`; `broll` com `card`, `bw` e `fx` `iris`/`zoom`/`vdrop`; `chapter` `"style": "object"`;
  `look.halation`/`bloom`; `hush` e `music_hush` (silêncio antes do impacto).
- **Novo material de treino**: rode `analyze_reference.py --src <vídeo> --work <pasta> [--end s]`, leia `relatorio.md`, olhe as
  folhas em `sheets/` e use `--strip t` para ver uma animação quadro a quadro. Referência é guia de estilo, nunca B-roll.

### 3g. Sound design e ambientação (2026-11-29): faça em todo vídeo
Leia `references/sound_design.md`. Resumo:
- Biblioteca do usuário: `<sua pasta de SFX>`. Se ela mudou, rode `sfx_index.py --lib "<pasta>"` (incremental).
- Depois do plano: `sfx_plan.py --work $W` → **revise `sound_plan.md` e edite `sound.json`** (camas de ambiente, sons de cena, risers,
  silêncio). O `pipeline.py audio` usa o arquivo sozinho; confira a linha `sound design:`.
- Quatro camadas: cama (onde estamos), cena (o que se vê se mexer), pontuação (o que muda) e silêncio (o que pesa). Nada literal em
  fala figurada ou negada; rosto falando fica limpo.
- Sons de origem incerta, memes e vozes de anime não entram sozinhos. Diga na entrega que a licença da biblioteca não foi verificada.

### 3h. Vídeo emocional / relato pessoal (2026-11-30): fluido, denso, poucos cortes
Leia `references/video_emocional.md` quando o vídeo é um relato em primeira pessoa. Resumo:
- **Correção de cor GLOBAL com `grade_lut.py`** (LUT suave + vinheta no centro). **Nunca recorte/demarque o fundo**: o usuário reprovou
  o `relight.py` ("ficou estranho"). Vale para todo talking head, inclusive contra cortina ou parede clara.
- **Uma faixa por ato**, com o golpe da música caindo na palavra; `pauses` antes da frase-chave; `music_hush` no clímax; swells negativos
  onde a música cresce sob a voz; meça a margem voz × cama.
- **Confissão sem gráfico** (`tone` em P&B), clímax com texto ao lado do rosto, riscado (`strike`), e a vinheta fechando (`tone.vig`).
- **Toda transição de B-roll usa a assinatura aprovada** (silêncio → derrete → som do lugar respira → voz → grave); passo a passo e
  medidas em `video_emocional.md`.
- **Fim sem banner**: `end_card: null`, `tail`, `fade_out`. Um único inscreva-se com foto e sininho (`kind: "sub"`).

### 3i. Modo "núcleo": tutorial viral com âncora sob o queixo (2026-12-01)
Leia `references/nucleo.md` quando o vídeo ensina um passo a passo e precisa segurar até no mudo: queixo travado na tela, legenda viva no
mesmo ponto, tudo nasce e volta para o núcleo, 8 etapas com progresso, motion em HTML (HyperFrames por capítulo). Código em `assets/nucleo/`.

### 4. Escrever o plano (o coração do trabalho)
Leia `$W\words.txt` (palavra a palavra, com tempo em segundos do vídeo cru) e escreva `$W\plan.json` seguindo
`references/plan_schema.md`. Use `references/plan_example.json` como modelo de densidade e tom.

| item | o que decidir |
|---|---|
| `scenes` | 8–12 por 5 min. Use `split` quando ele explica algo com várias partes, `full` para comparação, checklist ou próximos passos, `chip` para contexto e CTA. Cada elemento entra no instante em que a palavra é dita. Textos curtos, em português correto, sem inventar fatos. |
| `key_captions` | 10–15 frases de impacto, fora das telas de gráfico |
| `fixes` | erros óbvios do Whisper (nomes de produtos, marcas, gírias) |
| `palette` | da imagem de paleta do usuário, ou o padrão |
| `end_card` | despedida do próprio criador + CTA |
| `music` | as faixas padrão ou uma trilha nova do Pixabay (`references/pixabay.md`), de acordo com o clima |
| `chapters` | 6–12 capítulos, nos pontos onde o assunto muda |

Rode `& $PY "$SK\scripts\pipeline.py" info --work $W` e corrija todo aviso: cenas sobrepostas, cenas curtas,
legendas sobre gráficos.

Quando um termo da transcrição for incerto (nome de jogo, marca), não o coloque em card. Liste-o para o usuário
conferir no fim.

### Reels / Shorts verticais (narração externa, ex.: ElevenLabs)
Se o pedido é um **reels vertical** (9:16) com narração pronta, sem A-roll, siga `references/reels.md`:
- transcrição + `align_words.py`;
- placas e B-roll vertical com grade por bloco;
- composição no **HyperFrames** (câmera virtual, efeito assinatura em canvas, legendas palavra a palavra, cards);
- `reel_mix.py` para o áudio, depois junte vídeo e áudio.

Replique o formato do viral do usuário e termine no mesmo quadro do início (loop).
- **Tema vem da narração**: o Morpheus/pílulas é só para dilemas. Em outro assunto, motion, cores e efeito assinatura nascem
  do tema; se o usuário mandar um vídeo de referência viral, siga a gramática dele (quarto modelo em `references/reels.md`).
- **Portão de aceite** depois do render: `& $PY "$SK\scripts\verify_reel.py" final.mp4 --duration <s> --sheet folha.jpg`
  (dimensões, codec, 30 fps, áudio, −14 LUFS, true peak, loop e folha de contato). Só entregue com APROVADO.

### 4a. Motion graphics no nível da referência 1
O usuário quer gráficos como os da referência 1 (`references/motion_ref1.md`):
- nos trechos de explicação (listas, passos, comparações), use `full` com `"stage": true`, ou ponha no plano
  `"full_style": "stage"` para todos;
- títulos com `*palavra*` destacada, `label` como eyebrow e `subtitle`;
- `keyword` `"style": "marker"` nas frases de efeito (`"um [segredinho] meu"`);
- `"fx": "whip"` nas entradas de B-roll que mudam de assunto.

O pipeline já faz motion blur, overshoot, stagger, navegação de capítulos, contador e PiP sozinho. Não encha o vídeo:
o palco e o talking head se alternam.

### 4b. Câmera virtual (punch-in, slow zoom, reset)
Depois do plano pronto, gere o plano de câmera a partir da transcrição. É o que tira o talking head dos cortes secos:
```
& $PY "$SK\scripts\plan_camera.py" --work $W     # também aceita --srt <arquivo.srt>
```
- **Detecção dos olhos**: na 1ª vez, ele detecta a linha dos olhos (`detect_eyes.py`, YuNet) para ancorar o zoom no terço
  superior, nunca no centro da tela.
- **Saída**: `camera.json`, que o pipeline aplica no render, e `camera_plan.md`. **Leia o `camera_plan.md`** e corrija
  eventos fora de contexto editando o `camera.json`.
- **Regras**: punch-in seco de 1.15/1.22 em frase de impacto, virada de ideia ou ênfase; slow zoom de até 1.08 em 4–8 s com
  ease-in-out nas explicações longas; reset depois do clímax. São ≥ 3 s entre eventos, nunca mais de 12 s parado em 1.0 e
  punch-ins a cada ≥ 9 s.
- **Validação**: o `info` valida a cadência e mostra avisos `! câmera`. Detalhes, easing (GSAP/Remotion/MoviePy) e
  `zoompan` com supersampling estão em `references/camera.md`.
- **Sem `camera.json`**, o pipeline usa o zoom automático antigo (deriva suave por tomada).

### 5. Render
```
& $PY "$SK\scripts\pipeline.py" aroll --work $W      # segundo plano
& $PY "$SK\scripts\pipeline.py" audio --work $W      # pode rodar em paralelo ao aroll
& $PY "$SK\scripts\pipeline.py" preview --work $W --times <5-8 tempos: dentro de cada tipo de cena, um corte, uma legenda, o fim>
```
**Olhe** os JPGs em `$W\preview` (Read) antes do render final. Verifique: texto cortado ou estourando o card,
sobreposição, legibilidade e enquadramento do rosto. Ajuste o plano e repita a prévia se precisar.
O vídeo final usa os tempos de saída: `info` mostra onde cada cena cai.

```
& $PY "$SK\scripts\pipeline.py" render --work $W --out "$OUT\<nome> - editado.mp4"   # segundo plano
```
Depois do render, confira com ffprobe (duração, áudio presente) e monte uma folha de contato com 25 frames.

### 6. Título, descrição, tags, créditos
- Siga `references/metadata.md`. Capítulos: `pipeline.py chapters --work $W`. Validação:
  `check_metadata.py --title "..." --tags "..."`.
- Salve em `$OUT\TITULO_DESCRICAO_TAGS.md` e cole também no chat.
- Gere os créditos: `pipeline.py credits --work $W --out "$OUT\CREDITOS_MUSICAS_E_SFX.md"`. O usuário precisa dos
  links de cada música e efeito para contestar Content ID.
- Copie `plan.json` e `transcricao.txt` para `$OUT\arquivos_de_edicao\` (ajustes futuros).

### 7. Entrega
Resuma para o usuário:
- O que foi feito (cortes, nº de telas, legendas, áudio em LUFS).
- Onde estão os arquivos.
- O que ele deve conferir: termos incertos e áudio (você não consegue ouvir; diga isso).

Pedidos de ajuste ("menos legenda", "zoom mais forte", "trilha mais baixa") viram mudanças no `plan.json`:
`key_captions`, `zoom_strength`, `music_db`, `target_lufs` etc. Depois, rode de novo só as etapas afetadas:

| mudança | rodar de novo |
|---|---|
| visual | preview + render |
| áudio | audio + render |
| cortes | analyze_cuts + aroll + audio + render |
