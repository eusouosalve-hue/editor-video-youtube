# Modo "núcleo": tutorial viral com âncora sob o queixo (2026-12-01, projeto `claude_editando`)

Pedido que originou: "muitos motion graphics ensinando cada etapa, cortando erros e falas duplicadas, sensação sensorial focando na parte
pouco abaixo do queixo como âncora da edição, sem um instante sem olhar, e que funcione no mudo". CTR e retenção em primeiro lugar.
Use em tutorial, passo a passo e explicação falada para a câmera. **Aprovado pelo usuário sem ajustes** (v1, 2026-12-01).

## A ideia
Um ponto fixo da tela (960, 806), logo abaixo do queixo, vira o **núcleo**: pulsa com a voz, mostra a legenda palavra a palavra, e **tudo
nasce dele e volta para ele** (cartões com fio de luz, pastas, janelas, íris de imagem cheia). O olho nunca precisa procurar.
1. `track.py`: YuNet quadro a quadro (queixo, olhos, boca). 2. `lock.py`: suaviza e trava o queixo em (960, 752) com zoom 1,10–1,24 + LUT.
   Efeito extra: os cortes somem, porque o rosto não pula. Meça o queixo do vídeo novo e ajuste.
3. Legenda-âncora: blocos de até 4 palavras / 22 letras, palavra atual em âmbar, sempre no mesmo lugar, inclusive sobre B-roll.
4. Barra de etapas no rodapé: progresso por capítulo (motivo para ficar).

## Cortes
`cuts.py`: lista `DROP` escrita à mão (recomeços, frases repetidas, "né/ali", correção de si mesmo), encaixada no silêncio mais próximo, mais
pausas > 0,30 s reduzidas a ~0,20 s e `fix_fillers.py --min-run 0.42 --keep 0.16`. Transcreva o resultado cortado e leia inteiro.
`outw.py` leva as palavras ao tempo final, corrige nomes (Cloud → Claude, IT DLP → yt-dlp) e remenda trechos perdidos (`patch`).
Nomes duvidosos: re-transcreva o trecho com e sem `initial_prompt` e confirme os projetos no GitHub antes de pôr em card.

## Motor (`assets/nucleo/`)
`eng.py` (DSL) + `scenes.py` (exemplo completo, 13 capítulos) → um projeto HyperFrames por capítulo; `render_all.sh 0 1 2…` (w 2, ~5 quadros/s:
7 min de vídeo ≈ 80 min). Só o capítulo alterado precisa ser refeito. Blocos: `iris`, `card`, `vcard`, `win` (janela com captura real da página),
`term` (terminal digitado), `sides` (frase dos dois lados do rosto), `big`, `chip`, `stepcard` (ritual da etapa), `pulse`, `panel`, `folder`.
- Títulos grandes só sobre íris; com o rosto na tela use `sides` ou cartões laterais (nada cobre a cabeça).
- Rode a conferência de vãos: nenhum trecho > ~3,5 s sem evento; nenhum fio atravessando íris.
- Fontes com nome próprio (`NInter`, `NSerif`, `NMono`) em `assets/fonts/` e um span oculto de pré-carga: com nomes genéricos a serifa caiu para
  sans no render. Íris encadeada: a de baixo termina depois que a de cima cobriu a tela.
- **Matar uma fila de render**: parar a tarefa não mata o laço do Git Bash; confira processos `hyperframes.mjs render` antes de recomeçar.
- `select` do ffmpeg com > 100 trechos estoura memória: corte por pipe (`base.py`).
- Capturas de página: Edge headless com perfil separado por página; sites com verificação anti-robô ficam de fora (faça um card próprio).

## Prova e honestidade
Gancho com o antes/depois do próprio material e números **reais** da sessão (duração bruta, trechos fora, emendas). Não invente métrica.

## Som (`mix.py`)
Cada bloco emite um tipo de som (`sfx_out.json`); `K` mapeia tipo → sons da biblioteca, alternados, com corte de brilho e LU relativo à voz;
encaixes (`slot`) sobem de tom; teclado pelo tempo da digitação; cama de ambiente em toda íris; trilha por ato (6 faixas) que recolhe antes do
golpe. Meta: margem voz × resto em 500–4000 Hz com mediana 16–19 dB e nenhum trecho < 3 dB.
