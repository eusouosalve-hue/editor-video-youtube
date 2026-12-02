# Guia de estilo (preferências já validadas pelo usuário)

Estas escolhas vieram de iterações reais com o dono do canal. Trate-as como padrão e só mude se ele pedir.

## Ritmo e cortes (revisado em 2026-11-18, vídeo do GTA 6)
O feedback foi: "cortes muito dinâmicos", "corte entre B-roll e fala ruim desnecessariamente" e "PiP com zoom
exagerado no rosto". Os padrões do pipeline já corrigem os três:
- **Pausas**: `analyze_cuts.py` só corta pausas longas, mantém ~0,34 s de respiro e nunca deixa um trecho de fala
  menor que 0,9 s entre dois cortes. Não use os parâmetros "rápidos" sem pedido.
- **Zoom**: os microcortes (vício de vogal, pausa < 0,6 s) não mudam o enquadramento. A variação entre tomadas é sutil
  (≤ 4,5%) e o punch-in das palavras bold é de 4%. Mantenha `zoom_strength` ≤ 0,9 e `cut_swooshes: false` nos vídeos
  cinematográficos.
- **B-roll**: entra e sai no intervalo entre palavras (`broll_snap`, automático). Se sobrar menos de 1,6 s de rosto
  entre duas telas (`min_aroll`), o B-roll emenda na próxima. O `info` avisa "picotado".
- **PiP**: recorte largo do frame sem zoom (cabeça inteira, fones e ombros: `pip_crop` 800).
- **Emendas sem "vibe robótica"** (2026-11-18). Ele achou as transições mecânicas, e o diagnóstico confirmou três causas:
  25 de 41 cortes eram microcortes no meio da palavra, a pausa que sobrava era quase sempre igual (~0,39 s) e o áudio
  emendava seco (fade de 8 ms) sem ar da sala. Agora o padrão é:
  - crossfade equal-power no áudio (30/60 ms) e room tone contínuo;
  - micro-dissolvência de 3 quadros nos microcortes;
  - pausas que variam com a pontuação e com a pausa original;
  - punch-in preferindo cair exatamente nos cortes reais, para esconder o jump cut.
- **Motion graphics**: o alvo é o nível da referência 1 (`references/motion_ref1.md`). Use o palco com o apresentador
  sempre visível, navegação de capítulos, título com palavra destacada, entradas com motion blur e overshoot, whip pan
  entre cenas e marca-texto.
- **Câmera virtual** (pedido em 2026-11-18): o vídeo não deve ficar só em cortes secos.
  - Punch-in seco (1.15/1.22, "câmera B") nas frases de impacto, slow zoom de até 1.08 nas explicações e reset depois do clímax.
  - Os zooms ancoram nos olhos (terço superior), nunca no centro da tela, e nunca usam easing linear.
  - Cadência: ≥ 3 s entre movimentos e nunca mais de 12 s parado. Os punch-ins ficam espaçados (≥ 9 s), para não
    voltar ao "dinâmico demais". Ver `references/camera.md`.

- Natural e "respirável": corta silêncios e respiros longos, mas mantém as frases inteiras. Nada de cortes frenéticos de Shorts.
- Os jump cuts não ficam secos: o pipeline aplica um zoom contínuo frame a frame em cada trecho e um leve
  "assentamento" (cerca de 0,45 s) logo após cada corte. Nos momentos legendados entra um push-in suave.
- Telas de gráfico a cada ~20–40 s, sempre ligadas a algo concreto da fala: lista, número, preço, comparação,
  passos, CTA. Nunca invente informação que não foi dita.

## Legendas
- **Só nos momentos-chave** (o YouTube já tem legenda automática). 10–15 frases por vídeo de ~5 min: o gancho, a
  virada da história, opiniões fortes, perguntas para a audiência, o CTA e a despedida.
- Evite legendas durante as telas `split` e `full`, porque o texto da tela já cumpre esse papel (`pipeline.py info` avisa).
- Estilo: Inter SemiBold, centralizada embaixo, revelação palavra a palavra discreta (já implementada).

## Áudio
- Voz alta e presente: mix final a **-14 LUFS** (`target_lufs`, padrão do YouTube) e pico ≤ -1 dBTP, com compressão. A trilha fica **-17,5 dB** abaixo da voz.
- SFX em toda transição de tela e em todo elemento que entra na tela (catálogo padrão em `assets/catalog.json`),
  mais swooshes suaves em alguns cortes. Nada de whoosh cartunesco.
- Música: lo-fi/chill instrumental do Pixabay, adequada ao tom do vídeo. Content ID registrado é aceitável:
  o usuário contesta com o certificado do Pixabay. Por isso, liste SEMPRE o link de cada faixa e efeito em CREDITOS.

- **Sound design por contexto** (pedido em 2026-11-29): SFX escolhidos para ambientar, não só para transições. Camas de ambiente sob
  o B-roll, som do que aparece na tela, variação e silêncio antes do golpe (`sound_design.md`).

## Visual dos gráficos
- Estética minimalista (referência: explainers com fundo cinza-claro, cards brancos com sombra suave, rótulo
  CAIXA ALTA no topo, contador "01 / 09" e barra de progresso fina na base).
- **Paleta**: se o usuário mandar uma imagem de paleta, mapeie as cores assim:
  - `accent`: a cor mais escura e legível sobre branco (textos de destaque, ✕).
  - `bright`: a cor mais viva (barra de progresso, chips de destaque, sublinhados).
  - `mid`: o tom médio (checks, números grandes, pontos).
  - `soft`: versão bem clarinha de `bright`, quase branca (fundo de tags).

  Padrão atual do canal: `#3A6604 / #83E509 / #65B307 / #E8F8D2`.
- Referências verticais (9:16) **nunca** são esticadas. O `prepare.py` centraliza com fundo desfocado do próprio vídeo.

## Modo cinematográfico (pedido em 2026-11-14, vídeo "A bolha da IA")
O usuário quer vídeos "empolgantes e inteligentes", com fluidez, densidade e conforto, no estilo de criadores tech
cinematográficos:
- **B-roll de bancos gratuitos** (Pexels, Pixabay, Mixkit, Coverr, Life of Vids) cobrindo boa parte do vídeo, sempre
  ligado ao que é dito, com Ken Burns suave e crossfades curtos. Use cortes secos só no cold open.
- **Palavras-chave como parte da imagem**, não como legenda: serif itálico elegante, etiquetas mono digitadas e palavras
  bold de impacto. Uma ideia por vez, sem poluir.
- **Cartões de capítulo** em serif com numeral romano e pausas de respiro em que a música sobe. É isso que dá o "conforto".
- **Música trocando a cada ato**, mais SFX em tudo que entra na tela.
- **Cor quente e escura** no talking head, para casar com o B-roll. Cards de dados no tema escuro.

### Ajustes finos aprovados (2026-11-14, v2 de "A bolha da IA")
- **SFX**: nada de brilho/sparkle/glitter. Use whooshes de ar e hits graves, profissionais, que "conversem" com o que
  aparece na tela (riser até o hit no título do capítulo, sopro de ar na palavra em serifa, "tum" grave nos itens dos cards).
- **Música**: escolhida por BPM e energia para segurar a audiência, com troca por ato no tempo forte da batida.
- **Vício "é"/vogal arrastada**: encurtar com moderação (`fix_fillers.py`). Os cortes de pausa já estavam no ponto
  certo e não devem ficar mais agressivos.

### Vídeo temático (pedido em 2026-11-18, vídeo do GTA 6)
- Quando o vídeo é sobre um universo forte (jogo, filme), ele quer o vídeo "vestido" do tema: fontes, cores, motion e
  grade, em nível de editor sênior focado em retenção. Implementado como `theme: "vice"` (seção 3c do SKILL.md).
- Material oficial do jogo (trailers) e gameplays de outros canais foram autorizados como B-roll: trechos curtos, sem
  áudio original e sempre com a voz dele por cima. Créditos de cada trecho vão no arquivo de créditos e na descrição.

## Thumbnail (desativado: o usuário faz manualmente desde 2026-11-18; só gere se ele pedir)
- Estilo: texto gigante em Inter Black **atrás da cabeça** da pessoa, com glow branco e franjas vermelho/azul
  (aberração cromática). O fundo é escurecido, desfocado e ganha uma luz suave da cor `bright`.
- Use a FOTO do celular quando houver (bem mais nítida que um frame do vídeo). Sem foto, extraia o frame mais
  expressivo do vídeo (olhar para a câmera, emoção que combine com o texto).
- Texto: 1 palavra de 4–7 letras que resuma a emoção (ex.: "F#DEU"). Palavrão sempre censurado com estilo:
  um símbolo na cor `bright` (`--accent-chars "#"`) ou uma tarja "CENSURADO" (`--bar`).
  Gere 2 variações e recomende a mais legível em tamanho pequeno.
- **Estilo colagem** (pedido em 2026-11-15 para "A bolha da IA"): a pessoa fica no centro, com logos de produtos
  (IAs) em cards escuros flutuando em profundidade, e a frase embaixo com a palavra-chave numa caixa `bright`
  ("A bolha das [IAs]"). A variação com bolhas de sabão e um logo estourando reforça o tema "bolha".
  Use `thumbnail_collage.py`.

## Acabamento "caro" (material de treino enviado pelo usuário em 2026-11-29)
- Pedido: usar o padrão desse material (efeitos, fontes, ritmo, som) nas edições horizontais e adaptar ao vertical. Detalhes em
  `acabamento_caro.md`.
- O que muda no padrão: uma família limpa para textos, uma serifada para títulos e uma script de detalhe; entrada em expo-out sem
  quicar; texto que entra rápido e **fica parado**; fundo que codifica o bloco; silêncio antes do golpe; ritual de capítulo com
  som do próprio objeto; CTA com identidade separada e botão animado.
- O que **não** muda: cortes gentis, respiro do rosto, filtro de brilho dos SFX e legendas só nos momentos-chave.

## Vídeo emocional (pedido em 2026-11-30, vídeo da âncora)
- "Fluido porém denso, sem muitos cortes": só pausas longas e tropeços; câmera respira, não pula.
- A trilha é a narrativa: uma faixa por ato, silêncio no clímax, golpe na palavra. Toda a composição serve à emoção.
- **Sem banner de "tamo junto"/despedida**: o fim é imagem + música + fade.
- Inscreva-se com a foto de perfil do canal e sininho, uma vez, perto do fim (`kind: "sub"`).
- **Cor: só correção global + vinheta no centro** (`grade_lut.py`). Em 2026-12-01 o usuário aprovou a edição e reprovou a camada de fundo:
  "em vez de demarcar o fundo, apenas faça a correção de cor usando vignette focando no centro, que ficará menos estranho".
  Não use máscara/recorte de pessoa para trocar ou escurecer o fundo sem pedido.

## Gameplay de LoL / jogos com HUD (2026-11-25, "Rumo ao Mestre" EP. 01)
- **Legendas acima da HUD**: no rodapé (padrão) elas ficam sobre a barra de habilidades e ninguém lê. Use
  `caption_y` ~800, `caption_size` 46 e `caption_box` (pílula escura com filete do tema). Ver plan_schema.md.
- **Identidade "hextech"** aprovada como base para LoL: navy `#010A13`/`#0A1428`, dourado `#C89B3C` em filete
  (`palette.card_outline`), teal `#0AC8B9` de destaque, Cinzel Black + Cormorant Garamond Bold Italic, ornamento nos
  capítulos (`chapter_ornament`), janela do palco nas cores do tema (`stage_win`, `stage_glow`).
- **Plays inteiras**: o trecho começa na aproximação (5–20 s antes do abate), não na reação. Ache o abate pelo KDA do HUD.
- **Nomes nos cards**: confira na imagem quem é o campeão (o Whisper troca "Samira" por "mid", "Qiyana" por "Keanu").
- Áudios enviados pelo criador (derrota/vitória/quack) tocam **inteiros**: o mapa de SFX corta ~0,9 s depois do pico, então
  misture-os por fora (`user_audio_mix.py` do projeto lol_gameplay).
