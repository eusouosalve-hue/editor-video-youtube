# B-roll de bancos gratuitos (Pexels, Mixkit, Pixabay, Coverr, Life of Vids)

O B-roll transforma um talking head em storytelling: a voz continua, a imagem ilustra o que está sendo dito.
Fluxo testado (vídeo "A bolha da IA": 36 clipes do Pexels, ~600 MB, ~10 min de download + conversão).

## 1. Liste os temas a partir da transcrição
Para cada trecho em que a fala cita algo visualizável, anote um termo de busca em inglês (os bancos indexam em inglês):
- objetos concretos ("graphics card", "ram memory", "server room"), lugares ("singapore skyline night");
- ações ("scrolling social media phone", "counting money");
- metáforas visuais: são as que mais elevam o vídeo ("soap bubble" para *bolha*, "hourglass" para *esperar*,
  "chess" para *concorrência*, "ocean waves dark" para *contra a maré*, "handshake" para *relação humana*).
Evite ilustrar acusações ou temas sensíveis sobre pessoas reais. Nesses trechos, mantenha o talking head.

## 2. Busque no Pexels (melhor acervo cinematográfico) pelo navegador embutido
Abra `https://www.pexels.com/search/videos/data%20center/` e defina no console:
```js
window.pex = async function(q, n=8){
 const t=await (await fetch(`/search/videos/${encodeURIComponent(q)}/?orientation=landscape`)).text();
 const d=new DOMParser().parseFromString(t,'text/html'); const out=[]; const seen=new Set();
 for (const a of d.querySelectorAll('a[href*="/video/"]')) {
   const m=a.getAttribute('href').match(/\/video\/([a-z0-9-]+)-(\d+)\/?$/); if(!m||seen.has(m[2])) continue; seen.add(m[2]);
   const art=a.closest('article')||a.parentElement; const img=art? art.querySelector('img'):null;
   out.push({id:m[2], slug:m[1], img: img? (img.getAttribute('src')||'') : ''}); if(out.length>=n) break; }
 return out; };
```
Rode `await pex(termo, 6)` para cada tema. Gere linhas `id|url_da_miniatura` (troque `w=500` por `w=320`), salve num txt e
monte a folha de contato: `thumbsheet.py --in cand.txt --out cand.jpg --cols 8`. **Olhe a folha** e escolha pelo visual:
escuro/cinematográfico, sem texto ou marcas, movimento lento.

## 3. Resolva o link 1080p de cada escolhido
```js
const r = await fetch(`/download/video/${id}/?h=1080&w=1920`, {method:'HEAD'}); r.url
```
Se `r.url` não mudar (o clipe só existe em 4K), use `fetch('/download/video/'+id+'/',{method:'HEAD'})` sem os parâmetros.
O `fetch_media.py` converte tudo para 1080p30 de qualquer forma.

## 4. Outros bancos
- **Mixkit**: a página de busca `https://mixkit.co/free-stock-video/<termo>/` tem `<video src=".../videos/<id>/<id>-360.mp4">`;
  o arquivo HD é `https://assets.mixkit.co/videos/<id>/<id>-720.mp4` (ou `-1080.mp4`, bem maior).
- **Pixabay vídeos**: `https://pixabay.com/pt/videos/search/<termo>/`. Na página do vídeo, procure no HTML por `cdn.pixabay.com/video/...mp4`.
- **Coverr / Life of Vids**: navegue no site e pegue o link direto do mp4 no `<video>` / botão de download.

## 4b. YouTube (quando os bancos não bastam): `fetch_youtube.py`
Use para temas que os bancos não cobrem: produtos, jogos, eventos e lugares específicos.
1. **Busca**: `fetch_youtube.py search --work $W --q "<termo em inglês> b-roll" --n 16`.
   - Por padrão a busca usa o filtro **Creative Commons**. Bons canais CC: "Free Stock Footage", "Volkov Visuals".
   - Para ver as miniaturas, rode `thumbsheet.py --in "$W\yt\cand_<slug>.txt" --out cand.jpg`.
2. **Escolher o momento**: `fetch_youtube.py storyboard --work $W --id <id> --step 5`.
   - Ele monta uma folha com um quadro a cada 5 s, rotulado com o tempo exato. Os rótulos batem com o `--start` do grab.
   - Escolha trechos sem texto na tela, sem marca d'água e sem o rosto de outro criador.
3. **Baixar o trecho**: `fetch_youtube.py grab --work $W --id <id> --start 83 --dur 6 --file broll/Y01.mp4 [--zoom 1.08]`.
   - O resultado sai em 1080p30 sem áudio. `--zoom` corta bordas e marcas d'água.
   - O trecho é registrado em `media_credits.json` com licença e tempo. `credits` gera o bloco de atribuição CC para a descrição.
   - Baixe com **folga**: `--dur` = duração da cena + 2 s. Assim o `scene_guard` (PySceneDetect) tem margem para fugir
     de uma troca de plano na borda.
   - **Depois do grab, confira cada trecho a 2 fps** (`ffmpeg -vf "fps=2,scale=320:-2,tile=10x1"`).
     Gameplays de criadores têm animações de "Subscribe/like", logos e facecam que aparecem no meio do clipe e
     não estavam no storyboard. Isso aconteceu no vídeo do GTA 6. Se achar, troque o trecho; não é aceitável no vídeo.
4. **Licença**:
   - O grab **recusa** vídeo que não é CC. Para material oficial (trailer de jogo, anúncio de produto), peça o OK do
     usuário e use `--allow-noncc`.
   - Riscos do material sem CC: Content ID (aceitável para o canal) e, mais grave, strike se o dono derrubar.
   - Para reduzir o risco: trechos curtos (≤ 6 s), sempre com narração ou comentário por cima e transformados
     (grade, crop, tipografia). Nunca use o áudio original.

## 5. Baixe com `fetch_media.py`
Escreva `W/media.json` (`file`, `url`, `page`, `title`, `author`, `source`, `kind: "video"`) e rode
em segundo plano: `& $PY "$SK\scripts\fetch_media.py" --work $W --list "$W\media.json"`.
Ele baixa, converte para H.264 1080p30 sem áudio, corta em 40 s e grava `media_credits.json`, que o `credits` usa.
Clipes curtos demais para o trecho: use `"speed": 0.7–0.9` na cena (câmera lenta sutil) em vez de repetir.
