# Câmera virtual: punch-in, slow zoom e reset

Em talking-head, o movimento de câmera simulado (zoom/reframe) é o que tira o vídeo do "corte seco + transição
simples" e mantém a retenção. O plano de câmera é gerado **a partir da transcrição** e revisado antes do render.

## Fluxo
1. `& $PY "$SK\scripts\plan_camera.py" --work $W`. Rode depois do plano (`plan.json`) estar pronto, porque ele
   precisa saber onde há B-roll e telas cobrindo o rosto.
   - Usa `transcript.json` (faster-whisper, palavra a palavra) ou `--srt legendas.srt`. No SRT, o tempo de cada
     legenda é distribuído pelas palavras.
   - Se `meta.json` não tiver `eyes`, roda `detect_eyes.py` (YuNet) sozinho.
2. Revise `$W\camera_plan.md`: tempo no vídeo final, tipo, escala e motivo de cada evento.
   - Para mudar, edite `$W\camera.json`, que também pode ir no plano em `"camera": {"events": [...]}`.
   - Tempos no vídeo CRU, como o resto do plano.
3. `pipeline.py info` valida a cadência:
   - `! câmera: ... só Xs entre eles` = dois eventos visíveis a menos de 3 s;
   - `! câmera: rosto parado em 1.0 por mais de 12s` = trecho parado demais.
4. `preview` num punch, num slow e num reset antes do render.
5. Para voltar ao zoom automático antigo: `"camera": "off"` no plano, ou apague o `camera.json`.

## Os três movimentos
| tipo | o que é | quando (o planejador decide) | parâmetros |
|---|---|---|---|
| `punch` | Degrau **seco** de escala (1.00 → 1.15 ou 1.22) num quadro, sem transição. Simula a câmera B. | Início de frase de impacto, virada de ideia ("porém", "só que", "então"), pausa dramática, palavras de ênfase, números/preços, perguntas, keywords bold do plano e cortes reais. 1.22 só nos picos (pontuação ≥ 5) e nunca dois 1.22 seguidos. | `{"type":"punch","t":<cru>,"scale":1.15}` |
| `slow` | Aproximação contínua até 1.06/1.08 em 4–8 s, com **ease-in-out cúbico**. | Explicações longas e densas sem ênfase marcada, para nunca deixar o rosto parado. | `{"type":"slow","t":..,"to":1.08,"dur":6}` |
| `reset` | Volta a 1.00 depois do clímax da frase. | **Seco** (`mode:"cut"`) quando cai num corte ou quando um B-roll cobre o rosto (`hidden:true`, invisível). **Suave** (`mode:"smooth"`, ease-out cúbico de 0,6 s, `reset_smooth`) no meio da fala. | `{"type":"reset","t":..,"mode":"smooth"}` |

## Cadência (anti-amadorismo)
- **≥ 3 s entre quaisquer dois eventos visíveis** (`--min-gap`). Resets escondidos por B-roll não contam.
- **Nunca mais de 12 s parado em 1.0** com o rosto na tela (`--max-static`). O planejador preenche esses trechos com `slow`.
- **Punch-ins a cada ≥ 9 s** (`--punch-spacing`). O usuário já reprovou edição "dinâmica demais"; não desça disso sem
  pedido. Para um vídeo mais enérgico: `--punch-spacing 6 --threshold 2.5`.
- Hold do punch de 3 a 6,5 s (até o fim da frase de impacto) e depois reset.
- O zoom só acontece no rosto: trechos cobertos por `broll`, `full`, `split`, `chapter` ou `stinger` são ignorados.

## Composição: ancoragem nos olhos
- O zoom **não** usa o centro geométrico (`iw/2, ih/2`), que corta o topo da cabeça.
- A âncora é a **linha dos olhos**: `meta.json → eyes` (YuNet, mediana de 40 quadros) ou `plan.json → eyes: [x, y]`.
- Conforme a escala cresce, os olhos sobem gradualmente em direção ao **terço superior** (y = H/3).
- O recorte é limitado à imagem: nunca aparece borda. Se a cabeça já está alta no quadro, os olhos param onde o
  recorte permite.
- Interpolação **cúbica** (OpenCV `warpAffine`, subpixel). Não há a trepidação do `zoompan`, que arredonda o recorte
  em pixels inteiros.

## Easing (vale para qualquer ferramenta)
- **Proibido interpolação linear** em zoom animado.
  - OpenCV/pipeline: `ease_io_cubic` (slow) e `ease_out_cubic` (reset), já implementados.
  - **HyperFrames/GSAP**: `ease: "power2.out"`, `"power3.inOut"` ou `CustomEase` cúbica. Nunca `"none"`/`"linear"`.
  - **Remotion**: `interpolate(frame, [a, b], [1, 1.08], {easing: Easing.bezier(0.33, 1, 0.68, 1), extrapolateRight: "clamp"})`,
    ou `spring({fps, frame, config: {damping: 200}})`.
  - **MoviePy**: `clip.resized(lambda t: 1 + 0.08 * (1 - (1 - min(t / D, 1)) ** 3))` (ease-out cúbico). Nunca `1 + k*t`.
- O punch é a exceção: degrau seco, sem easing nenhum.

## Se precisar fazer zoom no FFmpeg (`zoompan`)
O `zoompan` arredonda x/y em pixels inteiros e treme. Faça supersampling: suba para 4K, aplique o zoom e volte para 1080p.
Exemplo (slow zoom de 6 s até 1.08 ancorado no terço superior, com ease-in-out por smoothstep):
```
ffmpeg -i in.mp4 -vf "scale=3840:2160:flags=lanczos,zoompan=z='1+0.08*(3*pow(min(on/180,1),2)-2*pow(min(on/180,1),3))':x='iw/2-(iw/zoom/2)':y='ih/3-(ih/zoom/3)':d=1:s=3840x2160:fps=30,scale=1920:1080:flags=lanczos" out.mp4
```
- `on/180` = quadro / (6 s × 30 fps).
- `y='ih/3-(ih/zoom/3)'` ancora no terço superior.
- Para punch seco no FFmpeg, não use zoompan: corte o trecho e aplique `crop` + `scale` fixos.
