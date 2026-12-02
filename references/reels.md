# Reels / Shorts verticais (9:16) com narração

Fluxo testado em 2026-11-19 ("Pílula vermelha ou azul?", 30 s, narração ElevenLabs). O usuário quer replicar o
formato de um reels que viralizou, com tudo o que a skill sabe fazer (edição, motion, som), só que vertical.

## Por que HyperFrames (e não o pipeline.py)
O `pipeline.py` é horizontal (1920×1080) e parte de um A-roll falado. Reels de narração são **motion graphics sobre
placas e B-roll**: o HyperFrames (HTML/GSAP, 1080×1920, quadro a quadro determinístico) é o motor certo. O áudio é
mixado à parte com `reel_mix.py`, e depois é só juntar áudio e vídeo.

## Passo a passo
1. **Referência viral**:
   - folha de contato a 2 fps e transcrição (`transcribe.py`);
   - anote o formato: título fixo, placa, legenda e o "efeito assinatura" (no Matrix, a chuva verde em glitch).
2. **Narração**: copie para `$W\audio16k.wav` (16 kHz mono), rode `transcribe.py` e depois `align_words.py`
   (venv-align), para ter as palavras com precisão de ~50 ms.
3. **Placas**: reaproveite o material do próprio usuário (quadro do viral anterior). Tire textos queimados com
   `cv2.inpaint` (máscara por brilho/saturação na área do texto) e escureça com degradê o que não der para limpar.
4. **B-roll vertical**:
   - para footage horizontal (trailers, gameplay), use `scripts/reel_clips.py` (ver o segundo modelo abaixo);
   - Pexels com `?orientation=portrait` e a função `pexp` (igual à `pex`, ver `stock_footage.md`);
   - download `/download/video/ID/?h=1920&w=1080`;
   - converta para 1080×1920 30 fps com `ffmpeg -nostdin` (dentro de loops, o ffmpeg e o curl "comem" o stdin; use `</dev/null`);
   - grade por bloco com ffmpeg `colorbalance` (vermelho/azul/verde) ANTES de entrar no HyperFrames, que não aceita
     filtro CSS em footage.
5. **Roteiro visual**:
   - uma mudança de imagem a cada 1,5–3 s, sempre no tempo da palavra;
   - gancho em ≤ 0,3 s (título com impacto + SFX grave);
   - CTA de comentário fácil no fim (ex.: "Comenta 🔴 ou 🔵");
   - **último quadro igual ao primeiro** (loop).
6. **Composição** (modelo: `assets/reels/dilema_pilulas_template.html`; um script preenche os marcadores `__WORDS__`
   (palavras alinhadas), `__DUR__` e `__VIDEOS__` (tags `<video class="clip broll">`)):
   - **câmera virtual** sobre a placa: `#cam` com `transformOrigin: 0 0` e `at(px,py,s,tx,ty)` leva o ponto da placa ao
     ponto da tela. Use mergulhos (0,42 s, `power3.inOut`) no objeto falado e `clampX` para nunca mostrar borda;
   - **efeito assinatura gerado em canvas** a partir do tempo (`hf-seek`), nunca vídeo de terceiros. Ex.: a chuva de código;
   - **legendas palavra a palavra**: grupos de 2–3 palavras, Inter 900 74 px, contorno preto. A palavra ativa ganha a
     cor do bloco e cresce para 1.14. Ficam em y≈1040 (acima da zona de UI);
   - **texto embaralhando** (terminal), **contadores**, **chips** e **cards** com `back.out`; glitch + flash nas viradas;
   - para elementos que reaparecem, use `immediateRender: false` em todo `fromTo` depois do primeiro (o lint avisa).
7. **Zonas seguras 9:16**: texto entre y 240 e y 1500. Os ícones do app ficam à direita (x > 960, y 900–1650) e a
   legenda do post fica embaixo (y > 1500).
8. **Som**:
   - SFX com o mesmo critério de brilho (`audio_analyze.py sfx`);
   - trilha por BPM/energia (115–130 BPM, dinâmica estável, sem intro longa: use `--music-start` para pular a intro);
   - `reel_mix.py --voice narr.mp3 --music trilha.mp3 --music-start 4 --sfx sfx.json --duration <s> --out mix.wav`
     (ducking automático, -14 LUFS).
9. **Render e junção**:
   - `hyperframes render -o reel_video.mp4` (~10–15 min para 30 s com 9 vídeos);
   - `ffmpeg -i reel_video.mp4 -i mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest -movflags +faststart final.mp4`;
   - `verify_reel.py final.mp4 --duration <s> --sheet folha.jpg` e **olhe a folha** antes de entregar.
10. **Entrega**: título curto, legenda com CTA e hashtags do nicho, e créditos (música, SFX, B-roll).

## Segundo modelo: opinião/polêmica com cenas de jogo ("O hype do GTA 6 vai acabar?", 66 s)
Testado em 2026-11-19. Modelo em `assets/reels/opiniao_hud_template.html`; o `opiniao_hud_build.py` preenche
`__WORDS__`, `__VIDEOS__`, `__STARS__`, `__BELT__`, `__TEDIO__`, `__LEAKS__`, `__GLITCHES__` e `__FLASHES__`.
- **Fio condutor visual**: um HUD temático (estrelas de "procurado" = HYPE) que **perde uma estrela a cada argumento**
  e, no fim, deixa a última piscando. Ele segura a retenção do começo ao fim. Adapte o HUD ao tema (barra de vida,
  bateria, contador).
- **Um grafismo por frase**: contador, barra que bate no "teto", bateria esgotando, esteira de chips em loop, cadeado
  fechando, palavra riscada, carimbo, gráfico caindo, letras que caem ("tédio") e votação dupla com ícones em SVG.
  Tudo desenhado em código.
- **Bolha/objeto em canvas** desenhado a partir do tempo (`hf-seek`), estourando no **drop da trilha**. Escolha
  `--music-start` para o drop cair na palavra-chave (meça a energia da faixa a cada 50 ms e ache o primeiro golpe forte).
- **Cenas**:
  - `scripts/reel_clips.py` recorta para 9:16 por cena (centro no assunto), tira as faixas pretas e põe GOP curto;
  - cenas largas (mapa, cartela com texto) usam o modo `card`: 16:9 com borda neon sobre fundo desfocado;
  - **confira quadro a quadro**: trechos de trailer têm cortes internos e cartelas, e vídeos de criadores podem ter
    botão "Subscribe" queimado. Troque de trecho;
  - **loop**: o último clipe é o primeiro invertido (`"reverse": true`, mesmo intervalo da fonte).
- **Referências**: vídeos com a marca d'água de outro criador ou com logo queimado só servem de guia de estilo.
- **Mix**: depois do `reel_mix.py`, meça o RMS a cada 0,25 s. Baixe todo golpe > +6 dB da mediana que não seja
  intencional; os impactos graves do catálogo costumam vir fortes demais.

## Terceiro modelo: dilema com "MAS" (punch e CTR; "Ler mentes ou R$ 10 mil/dia?", 40 s, 2026-11-21)
É o padrão para o formato Morpheus/pílulas. Modelo: `assets/reels/dilema_mas_template.html` + `dilema_mas_build.py`.
Comparado ao primeiro reels: brilho médio de 24 para 80, quadros muito escuros de 95% para 10%, plano médio de 2,8 s para 1,3 s.
- **Quadro 0 = capa**: pôster completo, sem fade nem flash (o primeiro reels abria num clarão sem título). Promessas concretas
  ("LER MENTES ou R$ 10 MIL/DIA?") e as pílulas redesenhadas em SVG. O mesmo arquivo serve no TikTok, sem prefixo de thumb.
- **Placa**: suba a imagem para as pílulas ficarem acima de y 1330 (a UI do app cobre o resto).
- **Golpe "MAS"**: quadro congelado em P&B, "MAS" gigante, "tem um preço", tremor e a **música parando seco**.
- **Trilha recortada na palavra**: `reel_mix.py --music-cuts cortes.json` (`[[t_video, t_faixa, dur], ...]`). Ache o drop da
  faixa e faça cada bloco começar antes dele, para o drop cair na palavra forte.
- **Cenas**: priorize rostos e reações (busque em `?orientation=portrait` e veja a miniatura 9:16 inteira). Uma imagem
  literal por frase (boca de gesso = "sem filtro"; dedo apontando = "manda").
- **Legendas**: caixa colorida na palavra falada. Tire da legenda o que já está gigante na tela (nome da pílula, "MAS").
- **Elementos flutuantes** (notas, balões) ficam nas laterais: nunca sobre rosto ou legenda.
- **Render**: `hyperframes render -w 2`; o PC do usuário já travou com carga pesada.

### Variação: reels que recomenda um vídeo longo ("GTA 6 antes ou grana?", 38 s, 2026-11-22)
Exemplo completo em `projects/reel_gta_recomenda` (`hf/template.html`, `build.py`, `clips.json`, `sfx.json`).
- **Chamada final de ~2 s**, depois do CTA de comentário: "Vídeo completo no canal", quadro do vídeo longo com botão de play,
  título e seta para baixo (no Shorts ela aponta para o **Vídeo relacionado**). Depois volta ao pôster para o loop.
- **Fio condutor**: relógio até 48:00:00 e barra de ENERGIA drenando até 3% durante o "preço".
- **Legendas**: nunca termine um grupo em palavra solta (num, de, o) nem separe "GTA 6" ou "48 horas". Tire da legenda o que
  já está em carimbo na tela.
- **SFX**: rode `audio_analyze.py sfx` antes do mix e troque o que passar de 3 kHz ou 20% de agudo. Efeitos com silêncio longo
  no início (porta, cadeado) precisam do 6º campo do `sfx.json` (início no arquivo).

## Regra de tema (2026-11-27): a identidade vem da narração
O Morpheus e as pílulas são **um** formato (dilema "o que você prefere?"). Quando a narração não é um dilema, **não use o
Morpheus**: o usuário pediu motion e temática inteira adaptados ao assunto. Antes de montar, escreva no topo do template um
mini "frame spec" (técnica do repositório citado abaixo): tokens de cor, fontes e seus papéis, personalidade de movimento e o
efeito assinatura que nasce do tema. Ex.: narração sobre criar conteúdo → visor de câmera com REC/timecode, contagem dos
"60 segundos", cartões de app, timeline de edição. Quando o usuário mandar um **vídeo de referência viral**, a gramática dele
manda no layout (ver o quarto modelo).

## Quarto modelo: explicador em UI escura a partir de referência viral ("Comece a criar agora", 66 s, 2026-11-27)
Referência do usuário: explicador de IA com fundo escuro, cartões de interface, painéis empilhados, legenda corrida, títulos
condensados com sobrescrito mono, chips numerados, abas de passo, cartão branco de virada, recapitulação e campo de comentário.
Modelo: `assets/reels/explicador_ui_template.html` + `explicador_ui_build.py` + `explicador_ui_clips.py` (exemplo completo; os
tempos são desse reels, troque pelo seu roteiro).
- **Grade fixa (1080×1920)**: barra de tempo em y 246; painel A (cartão de UI, 960×440) em y 330; legenda corrida em y 796;
  painel B (B-roll, 960×560) em y 930–1490. Abaixo de 1500 fica vazio (legenda do post).
- **Painel A** troca de "arquivo" (`checklist.txt`, `chat • IA`, `IA • passo 3/6`) a cada ideia: checklist que marca,
  lista riscada ("você não precisa"), chips 01/02/03 que acendem, bolhas de chat, gráfico desenhando, terminal digitando,
  timeline com cortes, relógio, barra de alcance. Um cartão por frase.
- **Painel B**: B-roll vertical do Pexels dentro do cartão, enquadrado pelo rosto (ver "enquadramento seguro").
- **Telas cheias** só nas viradas: capa, cartão branco do "MAS" (a música para), tela da IA, "O MAIS IMPORTANTE"
  (a música para de novo), recapitulação com miniaturas em vídeo, pergunta final, REC em tela cheia e campo de comentário.
- **Legenda corrida**: a frase inteira aparece apagada (14%) e cada palavra acende quando é dita; a última palavra de frase
  com ponto final fica amarela. Linhas de até 34 caracteres, nunca terminando em palavra fraca. Some nas telas cheias.
- **Fio condutor**: barra "60s" drenando do "em 60 segundos" até o "Começa a gravar".
- **Loop**: o último quadro volta à capa com uma imagem igual ao quadro 0 do vídeo da capa (`poster.jpg`, mesmo
  `object-position`).

## Técnicas incorporadas do repositório `nopefallacy/vertical-video-editing-skills` (MIT, revisado em 2026-11-27)
Só entrou o que soma ao padrão do canal:
- **Contrato anti-tremor da câmera**: tudo que a câmera move ganha `will-change: transform; backface-visibility: hidden;
  transform: translateZ(0)` e `gsap.set(..., { force3D: true })`. O push contínuo usa `power1.inOut`, nunca linear.
- **Enquadramento seguro do rosto em painéis**: o B-roll vertical dentro de um painel baixo (960×560) corta a imagem; o
  padrão `object-position: 50% 50%` corta cabeças. Meça o centro do rosto **no clipe já processado** (folha com uma linha na
  fração estimada) e use `pos = (f·Hv − Hp/2)/(Hv − Hp)` em `object-position: 50% pos%`, com `Hv` = altura do vídeo
  escalado (1707 para 960 de largura) e `Hp` = altura do painel. O `transform-origin` do zoom vai para o rosto.
  Em "o que você tem na mão", o assunto é a mão com o celular, não o rosto.
- **Escada de ênfase**: um elemento "alto" por quadro (tela cheia > título > chip > legenda). Não empilhe dois.
- **Tela dividida** (painel de cima × painel de baixo) com pílula na emenda para comparações ("quem faz × quem só olha").
- **Clipes do mesmo trilho não podem encostar**: a duração exibida é `fim − início − 0,01` (o lint acusa sobreposição
  por arredondamento).
- **Portão de aceite**: `scripts/verify_reel.py final.mp4 --duration <s> --sheet folha.jpg` checa 1080×1920, h264/yuv420p,
  30 fps, áudio, duração, −14 LUFS ±1, true peak, loop (quadro 0 × último) e monta a folha de contato.
Não adotado: SFX sintetizados no ffmpeg (o canal usa Pixabay com links e o filtro de brilho), cortes de 0,2 s (o usuário
reprovou ritmo picotado), o visual "papel/editorial" do estilo `vibe-life` (não é a identidade do canal) e o instalador `npx`.

## Acabamento "caro" no vertical (material de treino 1, 2026-11-29)
Kit pronto: `assets/reels/caro_kit.js` (copie para `assets/` do projeto e carregue depois do GSAP). Testado com lint, quadros e
render. Mesma mecânica do horizontal (`acabamento_caro.md`):
- **Texto**: `K.wave`, `K.drop` (com `times` = início de cada palavra), `K.type`, `K.pop`, `K.slam`, `K.swap`, `K.lens`,
  `K.through`, `K.hl` (destaque varre letra a letra) e `K.drift` (−1,8%/s em fundo escuro).
- **Imagem**: `K.cards` (um ou vários, 70 ms entre eles), `K.iris`, `K.zoom`, `K.vdrop`.
- **Adaptação ao 9:16**: texto de 92 px ou mais (120+ no golpe, 220+ na troca seca), até 2 linhas, entre y 240 e y 1500; cards lado a
  lado no máximo 2 (ou 2 empilhados); a legenda corrida continua existindo, então o texto cinético **substitui** a legenda
  daquela frase.
- **Ritmo**: aqui a mediana de 1,3 s da referência serve (é a mesma do modelo "MAS"), mas mantenha o contraste: depois de
  3–4 planos curtos, um plano ≥ 1,5 s com o texto parado.
- **Silêncio antes do golpe**: já existe no `--music-cuts`; deixe 0,2–0,5 s sem trilha antes do "MAS" ou da revelação.
- **Fundo**: branco para explicar, preto para pesar, cor sólida só no CTA. O quadro 0 continua sendo a capa.

## Ambientação e SFX por contexto no vertical (2026-11-29)
`reel_mix.py` ganhou `--ambience` e eventos por contexto (`{"t", "tags", "role", "lu", ...}`), escolhidos na biblioteca do usuário e
misturados com as listas antigas. Regras, níveis e exemplos em `sound_design.md`. Nos dilemas, dê um mundo sonoro a cada lado.

## Direitos
- Personagem/franquia (Morpheus, Matrix): use o material que o próprio usuário já publicou. Não baixe cenas do filme
  sem o OK dele, porque os estúdios derrubam com frequência.
- Efeitos icônicos (chuva de código) são recriados por código, nunca copiados.
