# Vídeo emocional / relato pessoal (2026-11-30, projeto `video_1130`)

Pedido que originou o modo: "fluido porém denso, sem muitos cortes, a trilha bem escolhida para gerar impacto emocional, e toda a
composição feita para isso", com correção de cor, tratamento de voz, A-roll com B-roll pontual e **nenhum banner de despedida**.
Use quando o vídeo é um relato em primeira pessoa (propósito, fracasso, saúde mental, família), não uma lista nem uma notícia.

## Decisões que definem o modo
| item | regra | por quê |
|---|---|---|
| cortes | só silêncio longo e tropeço real (9 cortes em 8:29); `cut_dissolve` 7, `micro_dissolve` 6; sem punch-in seco | o rosto segura a emoção; corte vira nervosismo |
| câmera | só `slow`/`reset` longos (`cam_anchor_fixed`, `eyes`, `reset_smooth` ≥ 2) | o movimento é respiração |
| B-roll | ~20–25%, só quando a imagem **é** a metáfora da frase (âncora, barco à deriva, porta, janelas acesas); `xf` .4–.7 | denso não é cheio |
| texto | poucos, serif itálico, uma ideia por vez; nada de legenda corrida | frase lida = frase sentida |
| confissão | o trecho mais pessoal fica **sem gráfico nenhum**: `tone` em P&B e a cor volta na virada | o gráfico quebraria a intimidade |
| clímax | tela limpa, vinheta fecha, música some (`music_hush`), só o coração; a pausa vem **antes** da palavra-chave | o silêncio é o golpe |
| trilha | uma faixa por ato, trocando nas viradas do texto, todas sem Content ID quando der | a trilha conta a história sozinha |
| fim | `end_card: null`, `tail` 6–8 s de imagem + música + `fade_out` 3 s, sem texto | o espectador fica com a sensação |
| inscreva-se | um só, com foto do canal (`sub`), no ponto em que a fala já deu valor (~88% do vídeo) | pede depois de entregar |

## Trilha por ato (como escolher)
1. Leia o texto e marque as viradas: origem, queda, descoberta, golpe, vazio, volta, acolhimento, paz.
2. Para cada ato, busque **uma** faixa (Pixabay, `pixabay.md`) pela função, não pelo gênero: cello/piano grave para a queda, crescendo
   para a descoberta, piano só para o vazio, cordas abrindo para a volta, acorde resolvido para o fim.
3. Baixe 15–25 candidatas, meça a energia por segundo e escolha o `start` de modo que **o golpe da faixa caia na palavra**
   (`at` em segundos do cru, `beat_sync: false`, `xf` 0.2 na entrada seca; 1–2 nas trocas suaves).
4. `music_swells` positivos só onde ninguém fala (pausas, cartão de texto); **negativos** (-3 a -4) onde a faixa cresce por baixo da voz.
5. Confira com a margem voz × cama em 500–4000 Hz por meio segundo (mediana ≥ 14 dB; trechos < 4 dB que não sejam fim de frase: abaixe).
6. Pausas escritas: `pauses: [[t_src, s]]` segura o último quadro e deixa a música subir (`break_music_boost`). Use 3–5 no vídeo inteiro.

## Cor: correção global + vinheta no centro (`grade_lut.py`)
```
& $PY grade_lut.py --work $W --test 10,120,345,462   # antes | depois em check\grade.jpg; ajuste com --set / --vig
& $PY grade_lut.py --work $W                         # gera look.cube a partir de plan.look_lut
# plano: "grade": {"lut": "look.cube", ...}, "look": {"vig": {...}}  ->  pipeline.py aroll (o LUT entra aqui; a vinheta, no render)
```
- **Não recorte a pessoa.** A v1 deste vídeo usou máscara para escurecer o fundo (`relight.py`) e o usuário achou estranho; a v2 só com
  correção global e vinheta é o padrão. O `relight.py` fica na skill como experimento, só a pedido.
- Receita **aprovada** (v3 do vídeo da âncora, 2026-12-01), ponto de partida (rosto contra cortina branca): `exp` .80, `mid` .055, `contrast` 1.20, `pivot` .34, `knee` .62,
  `shoulder` .90, `sat` 1.06, `skin_red` .007, `warm` .008, `cool` .018; vinheta `cy` .45, `rx` .68, `ry` .86, `start` .06,
  `strength` .86, `gamma` 1.15 (queda longa, sem oval aparente).
- Erros já vistos: `skin_red` alto deixa a pele amarelada; `shoulder` baixo (< .80) lava a imagem; vinheta com `start` alto mostra o oval.
- Roupa clara + texto claro: `scrim` ~.42 no `keyword`. Clímax e confissão: `tone` com `vig` fecha a luz.
- `grade` neutro no resto e `broll_grade` separado para o B-roll casar com o A-roll. Encodes usam `aq-mode=3`; com grão, o render limita
  a 20 Mbps.
- Confira o topo do cabelo quando a pessoa se inclina (baixe o zoom).

## Transição de B-roll com assinatura (aprovada: "sensacional", 2026-12-01; use em TODAS)
Dissecada do momento da âncora (4:10 da v2). Vale para entrada, troca entre clipes e saída:
1. **Entrada num silêncio real da fala.** O `src[0]` cai numa lacuna ≥ 0,12 s entre palavras (rode um script como `gaps.py`). De preferência
   na suspensão da frase: "…o que falta é **[imagem]** uma âncora".
2. **A trilha recolhe antes**: `hush` .5–.7 nos 6–8 momentos fortes; nos outros, swell negativo `[a-1.3, a+.5, -6]`.
3. **Derrete**: `xf` .6 (o pipeline cruza por 2×xf, com o meio no instante da entrada), `move: in`, `amount` .08.
4. **Respira**: `pauses: [[a+.04, .6 a 1.2, 3.5]]` (3º valor = reforço da música nesta pausa). O rosto congela e derrete; o **som do lugar**
   fica sozinho: cama a -16…-19 LU, `lead` .25, `tail` 1.2.
5. **Som do próprio objeto** na chegada (splash, porta, corrente, página, soco) -13…-17 LU e um **grave curto** (`lp` 260) -18…-22 LU.
6. **A voz volta sobre a imagem**; se há texto, ele entra com a palavra (`sfx: []`) e o grave forte cai nela, com riser fraco antes.
7. **Saída** com o mesmo derretimento e a cama sobrando ~1,2 s.
- Confira: `edges.py` (nenhuma pausa corta palavra: voz dentro < -50 dB e, nas bordas, nunca > -18 dB dos **dois** lados), `breath.py` (respiro com
  médios -28…-35 dB e 1–4 kHz -36…-47 dB, como a referência) e `chk_mix.py` (margem mediana ≥ 15 dB). Estão em `scripts/checks/` (rode dentro da pasta do projeto).
- Sem lacuna, sem pausa: só imagem e som. Varie os graves e os risers (5+ diferentes). Em celular, cama só de graves some: some um ambiente médio.
- Não deixe menos de 3 s de rosto entre dois B-rolls; nesse caso, emende um no outro (o pipeline segura o primeiro cheio e derrete direto no segundo, sem o rosto vazar entre os dois).

## Conferências que o usuário já cobrou
- Card com definição: pelo menos 4–5 s **depois** do último texto entrar (conte os cortes: `src` de 3 s com corte dentro vira 2,3 s).
- Mensagem de `ui/chat` com `t` fora da cena não faz mais som (o pop vazava para a cena seguinte).
- Clique do inscreva-se e do sino tem de ser audível: `mouse click` -16 LU com `lp` 5000, sobre silêncio; o pop padrão sumia sob a voz.

## Voz
`denoise_db` ~24, `voice_eq` sob medida (meça o espectro antes): neste microfone, corte em 185/290 Hz, presença +6 dB em 2,9 kHz,
deesser, ar em 10,5 kHz. Mix a -14 LUFS, pico ≤ -1,5 dBTP.

## SFX no emocional
Camas reais e baixas (mar, vento, casa à noite, rua), sons de cena só onde a imagem pede, graves filtrados (`lp` 500–2600).
`"sfx": []` na cena cala o whoosh automático: use no clímax, em sequência rápida de palavras e sempre que a música já marca.
Referência: 13 whooshes, 17 camas e 17 sons de cena em 8:35.

## Texto e imagem
- Título (`overlap`): `script_k` .6 e `script_y` 1.36 deixam a palavra principal dominar.
- Sobre imagem clara ou cheia de luzes, escureça o clipe antes (guarde o original) ou leve o texto para a área vazia (`xy`).
- Filme antigo: recorte a perfuração da película.

## Cuidados
- Assunto sensível: descrição com CVV 188 (nota opcional), sem promessa de cura e sem inventar fala da pessoa.
- Textos ilustrativos (ex.: conversa sem resposta) devem ser avisados na entrega.
- Título/descrição vêm da frase real do relato.
