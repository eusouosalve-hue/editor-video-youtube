# HyperMotion no vídeo (via HyperFrames)

O [HyperMotion](https://www.hypermotion.tech/) é uma biblioteca MIT de componentes web: WebGL, shaders, globo 3D,
fluido e tipografia cinética. Ele roda no navegador, então a peça é gravada com o **HyperFrames** (HTML → MP4) e entra
no plano como um `broll` comum (`broll/HM_*.mp4`).

## Componentes confirmados na CDN (versão 0.17.1)
| slug | uso no vídeo | props úteis |
|---|---|---|
| `globe` | país/lugar citado, lançamento mundial, "no mundo todo" | `focusOn [lat,lon]`, `markers [{location:[lat,lon], size, color}]`, `landPointColor`, `fresnelConfig {color, rimColor}`, `atmosphereConfig {color}`, `scale`, `offsetX`, `autoRotate:false`, `lockedPolarAngle:false` |
| `text-loop` | lista falada em sequência (uma palavra por vez) | `texts [...]`, `interval` (ms) |
| `fluid-simulation` | fundo vivo (modo demonstração se move sozinho) | `color`, `dissipation`, `velocityDissipation` |
| `marquee`, `text-scramble` | faixas de texto e "hacker type" | ver `schema.json` |

- **Schema**: `https://cdn.hypermotion.tech/<slug>@0.17.1/schema.json`. Bundle: `.../bundle.esm.js`, com export `render(el, props)`.
- A API do catálogo (`api.hypermotion.tech`) estava com certificado vencido em 2026-11. Não desative a verificação TLS;
  teste os slugs pela CDN, que tem certificado válido.
- O bundle **não traz CSS** (Tailwind). Dimensione o wrapper/canvas no seu CSS. Para o text-loop, defina as classes
  utilitárias `.relative .absolute .top-0 .left-0 .inline-block .invisible .w-0 .whitespace-nowrap .font-inherit .text-inherit`.

## Gravação determinística (o ponto delicado)
Os componentes animam com o próprio relógio (`requestAnimationFrame`, `Date.now`, `setInterval`), e o HyperFrames
exige que cada quadro seja função do tempo.
1. `python scripts/vclockify.py --slug globe --out "<proj>/assets/globe.js"`.
   - Ele baixa o bundle e troca as fontes de tempo por `__vcRAF`, `__vcPerf.now`, `__vcDate.now`, `__vcSetTimeout` etc.
   - Também copia `assets/hypermotion/vclock.js`. **Nunca sobrescreva os globais do navegador**: o runtime do
     HyperFrames trava.
2. No `index.html`, carregue `<script src="assets/vclock.js">` primeiro. Monte o componente dentro de
   `window.__hf.buildReady[...]`, com uma espera real de ~1,5 s para texturas e efeitos do Svelte. No `hf-seek`:
   `e.detail.waitUntil((async () => { __vclock.seekTo(t); await new Promise(r => setTimeout(r, 0)); })())`.
3. **Uma tomada por projeto.** Remontar o componente no meio da composição quebra a transição interna (o GSAP embutido
   não reinicia). Para "Brasil → Nova Zelândia", faça dois projetos (`globe`, `globe_nz`) e junte no plano com
   `fx: "flash"`.
4. O relógio virtual é sempre crescente. Seeks fora de ordem só acontecem no `snapshot`, e o render sai em ordem.
5. Confira com `hyperframes snapshot "--at=0.5,1.5,3.5" --no-end --output=<dir>`. As aspas são obrigatórias no
   PowerShell. Renderize com `hyperframes render -o "$W\broll\HM_<nome>.mp4"`, que leva ~40 s por 5 s de peça com GPU.
6. **Codificação**: edite os HTML com a ferramenta Write/Edit ou com Python em UTF-8. O `Get-Content`/`Set-Content` do
   PowerShell 5 corrompe acentos.

## Visual
- A peça deve vestir a identidade do vídeo: fundo e cores da paleta do tema, Anton/script nas legendas da peça, rótulos
  só com fatos da fala.
- Duração: 4–5,5 s por peça, alinhada ao trecho da fala. A primeira 1,5 s do globo é o giro até o `focusOn`.
- Créditos: `tools_credits` no plano (HyperMotion MIT + HyperFrames) vai para o arquivo de créditos.
