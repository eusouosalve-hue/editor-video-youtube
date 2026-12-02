# Modelo da skill (quarto modelo, references/reels.md): copie para $Wuild.py junto com hf/template.html (= explicador_ui_template.html).
"""Monta hf/reel/index.html a partir de hf/template.html + words.json + clips.json (reels "comece a criar agora")."""
import json, os
W = os.path.dirname(os.path.abspath(__file__)); DUR = 66.0; LOOP = 65.75
t = open(os.path.join(W, "hf", "template.html"), encoding="utf-8").read()
words = json.load(open(os.path.join(W, "words.json"), encoding="utf-8"))
clips = json.load(open(os.path.join(W, "clips.json"), encoding="utf-8"))
vids, full = [], []
PW, PH = 960, 560                          # painel B: 9:16 escalado a 960 de largura = 1707 de altura
for n, s, ss, d, cx, mode, ex in sorted(clips, key=lambda c: c[6]["t"]):
    if n in ("s1", "c29", "c30", "c31"): continue      # tela dividida e miniaturas ficam no template
    f = ex.get("face", .45); vh = PW * 16 / 9
    pos = max(0, min(100, (f * vh - PH / 2) / (vh - PH) * 100))   # rosto no centro do painel (enquadramento seguro)
    oy = max(5, min(95, (f * vh - (vh - PH) * pos / 100) / PH * 100))
    tag = (f'<video id="v_{n}" class="clip" data-start="{ex["t"]}" data-duration="{ex["show"]}" data-media-start="0" '
           f'data-track-index="{3 if n == "s2" else 2}" data-origin="50% {oy:.0f}%" style="object-position: 50% {pos:.0f}%" muted playsinline src="assets/media/{n}.mp4"></video>')
    if n == "P0": p0pos = pos        # a imagem do loop usa o mesmo enquadramento do quadro 0
    if n == "c33": full.append("        " + tag.replace(f'data-origin="50% {oy:.0f}%" style="object-position: 50% {pos:.0f}%" ', 'data-origin="50% 55%" '))
    else: vids.append("        " + tag)
CHECK = '<svg viewBox="0 0 46 46"><path d="M6 24 18 36 40 10" fill="none" stroke="#12b85a" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
TICKS = "".join(f'<rect x="134" y="22" width="12" height="26" rx="4" transform="rotate({a} 140 140)"/>' for a in range(0, 360, 30))
STREAK = "".join(f'<span>{CHECK.replace("#12b85a", "#2bff88")}</span>' for d in range(7))
TABS = "".join(f'<span id="tb{i}"></span>' for i in range(6))
ROLES = "".join(f'<div class="row role" style="left: {44 + (i % 2) * 450}px; top: {96 + (i // 2) * 136}px; font-size: 54px">{r} <span class="tag who">?</span></div>'
                for i, r in enumerate(["Roteiro", "Gravação", "Edição", "Postagem"]))
hook = "".join(f'<span id="hw{i}">{w["text"].rstrip(".,")}</span> ' for i, w in enumerate(x for x in words if x["start"] < 5.9))
for k, v in {"__DUR__": str(DUR), "__LOOP__": str(LOOP), "__WORDS__": json.dumps(words, ensure_ascii=False), "__VIDEOS__": "\n".join(vids),
             "__FULLVIDEOS__": "\n".join(full), "__TABS__": TABS, "__ROLES__": ROLES, "__HOOK__": hook, "__CHECK__": CHECK, "__TICKS__": TICKS, "__STREAK__": STREAK}.items():
    t = t.replace(k, v)
t = t.replace('src="assets/media/poster.jpg" alt="" style="opacity: 0"', f'src="assets/media/poster.jpg" alt="" style="opacity: 0; object-position: 50% {p0pos:.0f}%"')
open(os.path.join(W, "hf", "reel", "index.html"), "w", encoding="utf-8").write(t)
print(len(words), "palavras;", len(vids), "vídeos")
