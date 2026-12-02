import json, os
W = os.path.dirname(os.path.abspath(__file__)); DUR = 40.0
t = open(os.path.join(W, "hf", "template.html"), encoding="utf-8").read()
words = json.load(open(os.path.join(W, "words.json"), encoding="utf-8"))
vids = []
for n, s, ss, d, cx, mode, ex in json.load(open(os.path.join(W, "clips.json"), encoding="utf-8")):
    if n in ("p1", "p2"): continue
    vids.append(f'      <video id="v_{n}" class="clip v" data-start="{ex["t"]}" data-duration="{d}" data-media-start="0" data-track-index="2" muted playsinline src="assets/media/{n}.mp4"></video>')
def cap(k, a, b, c, d):
    return (f'<defs><linearGradient id="{k}a" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset=".52" stop-color="{b}"/><stop offset="1" stop-color="{c}"/></linearGradient></defs>'
            f'<rect x="10" y="10" width="840" height="380" rx="190" fill="url(#{k}a)" stroke="{d}" stroke-width="14"/>'
            f'<rect x="424" y="16" width="12" height="368" fill="{d}" opacity=".55"/>'
            f'<rect x="120" y="58" width="560" height="74" rx="37" fill="#fff" opacity=".62"/><ellipse cx="205" cy="94" rx="58" ry="20" fill="#fff" opacity=".95"/>')
hook = "".join(f'<span id="hw{i}">{w["text"].rstrip(".,")}</span>' for i, w in enumerate(x for x in words if x["start"] < 2.8))
items = ["Lavar o carro", "Carregar caixas", "Servir a mesa", "Dançar na rua", "Fazer 50 flexões", "Lavar a louça"]
roll = "".join(f"<div>{items[i % 6]}</div>" for i in range(11)) + "<div>Limpar o chão</div>"
rep = {"__DUR__": str(DUR), "__WORDS__": json.dumps(words, ensure_ascii=False), "__VIDEOS__": "\n".join(vids), "__HOOK__": hook, "__ROLL__": roll}
for k, v in rep.items(): t = t.replace(k, v)
# ids de gradiente únicos por uso da cápsula
for tag, args in (("__CAPR__", ("r", "#ff7a86", "#f0112f", "#92000f", "#3a0006")), ("__CAPB__", ("b", "#8fd0ff", "#1582ff", "#0039a6", "#001640"))):
    i = 0
    while tag in t:
        t = t.replace(tag, cap(args[0] + str(i), *args[1:]), 1); i += 1
open(os.path.join(W, "hf", "reel", "index.html"), "w", encoding="utf-8").write(t)
print(len(words), "palavras;", len(vids) + 2, "vídeos")
