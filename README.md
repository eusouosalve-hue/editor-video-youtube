# editor-video-youtube

Skill para o **Claude Code** que edita vídeos de YouTube (horizontal) e reels/shorts (vertical) de ponta a ponta a partir de uma pasta com o
material bruto: cortes de silêncio e de erros, correção de cor, tratamento de voz, B-roll de bancos gratuitos e do YouTube (Creative Commons),
motion graphics, trilha por ato, sound design, título, descrição, tags e lista de créditos.

## Instalar
1. Copie a pasta `editor-video-youtube` para `~/.claude/skills/` (no Windows: `C:\Users\<você>\.claude\skills\`).
2. Na primeira vez, peça ao Claude: "prepare o ambiente da skill editor-video-youtube". Ele roda `scripts/setup.ps1`, que instala ffmpeg,
   Python e as dependências, e baixa fontes e efeitos gratuitos.
3. Coloque o vídeo bruto numa pasta e peça: "edita o vídeo da pasta X".

## Modos
- `references/style_guide.md`: preferências de estilo já aprovadas (edite para o seu canal).
- `references/acabamento_caro.md`: acabamento "caro" (menos e melhor).
- `references/video_emocional.md`: relato emocional, trilha por ato, cor global + vinheta.
- `references/nucleo.md`: tutorial com âncora visual sob o queixo e motion em HyperFrames.
- `references/reels.md`: verticais com narração.

## Efeitos sonoros
A skill trabalha melhor com a **sua** biblioteca: indexe com `scripts/sfx_index.py --lib "<pasta>"`. Use só sons que você tem direito de usar.

## Requisitos
Windows, Claude Code, ffmpeg, Python 3.12 e, para o modo núcleo, HyperFrames (`npm i -g hyperframes`).
