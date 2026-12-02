# Música e SFX do Pixabay

Os SFX padrão (10 arquivos) e 2 faixas lo-fi padrão já são baixados pelo `setup.ps1` para a pasta de assets.
Para um vídeo de clima diferente, busque uma trilha nova:

1. Abra a busca no navegador embutido, por exemplo `https://pixabay.com/pt/music/search/lofi%20chill/` (troque o
   termo pelo clima: "corporate upbeat", "cinematic tension", "acoustic happy"...). Recuse cookies não essenciais.
2. Rode no console da página para listar as faixas e a URL do mp3 de cada uma:
```js
async function info(p){const t=await (await fetch(p)).text();const d=new DOMParser().parseFromString(t,'text/html');
 return {p, title:d.title.split('|')[0].trim(), cid:/ID de conte[uú]do regist/i.test(t),
 mp3:(t.match(/https:\\?\/\\?\/cdn\.pixabay\.com[^"'\s]+?\.mp3/)||[''])[0].replace(/\\\//g,'/')}}
const links=[...new Set([...document.querySelectorAll('a[href*="/music/"]')].map(a=>a.getAttribute('href'))
 .filter(h=>/\/music\/[a-z0-9-]+-\d+\/?$/.test(h)))].slice(0,10);
await Promise.all(links.map(info))
```
   O título vem como "Nome by Autor". `cid: true` significa Content ID registrado. Pode usar mesmo assim:
   o usuário contesta com o certificado. Liste no CREDITOS.
3. Baixe com PowerShell (o CDN exige Referer):
   `Invoke-WebRequest -Uri <mp3> -OutFile "<work>\music_xxx.mp3" -UserAgent "Mozilla/5.0" -Headers @{Referer="https://pixabay.com/"}`
4. No `plan.json`, adicione `{file, title, author, page, content_id}` em `music`. Para vídeos longos, encadeie 2–3
   faixas do mesmo artista/clima (crossfade automático) ou use `until` para cortar uma faixa antes de um final abrupto.

Para SFX extras, o processo é o mesmo em `https://pixabay.com/pt/sound-effects/search/<termo>/` (troque `/music/`
por `/sound-effects/` no filtro). Coloque o arquivo na pasta de assets com o nome `sfx_*.mp3` e registre em
`extra_sfx_credits`. Os SFX novos só são tocados se você editar `sfx_events()` no pipeline. Na maioria dos vídeos,
o catálogo padrão basta.
