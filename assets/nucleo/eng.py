"""Motor: DSL de cenas (tempos do vídeo final) -> projetos HyperFrames por capítulo + lista de SFX (sfx_out.json)."""
import json, os, subprocess, html as H, wave, shutil, sys
import numpy as np
W = os.path.dirname(os.path.abspath(__file__)); cfg = json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"), encoding="utf-8")); FF, FP, A = cfg["ffmpeg"], cfg["ffprobe"], cfg["assets"]
D = json.load(open(os.path.join(W, "out_words.json"), encoding="utf-8")); OW, TOT = D["words"], D["total"]; END = TOT + 1.4
SFX = []; AMB = []
def sfx(t, kind, g=0.0): SFX.append([round(t, 3), kind, g])
def clean(w): return w.strip()
def chunks():
    """blocos de até 3 palavras / 22 letras, quebrando em pontuação e pausas."""
    C, cur = [], []
    for i, (s, e, w) in enumerate(OW):
        cur.append([s, e, w.rstrip(",.") if not w.endswith("?") else w, w[-1] in ".?!,"]); L = sum(len(x[2]) + 1 for x in cur); nx = OW[i + 1] if i + 1 < len(OW) else None
        if nx is None or nx[2] in ("Você", "Então", "Eu", "Se", "Isso", "Peça", "Ele", "E", "Na", "O") or w[-1] in ".,?!" or nx[0] - e > .32 or len(cur) >= 4 or L + len(nx[2]) > 22:
            C.append(cur); cur = []
    # palavras soltas curtas grudam no bloco seguinte
    out = []
    for c in C:
        if out and not out[-1][-1][3] and len(" ".join(x[2] for x in out[-1])) <= 4 and c[0][0] - out[-1][-1][1] < .3 and len(" ".join(x[2] for x in out[-1] + c)) <= 24: out[-1] = out[-1] + c
        else: out.append(c)
    R = []
    for i, c in enumerate(out):
        t1 = out[i + 1][0][0] if i + 1 < len(out) else c[-1][1] + .5
        R.append(dict(t0=round(c[0][0], 3), t1=round(min(t1, c[-1][1] + .55), 3), w=c))
    return R
class Ch:
    def __init__(s, idx, t0, t1, step, label): s.i, s.t0, s.t1, s.step, s.label = idx, t0, t1, step, label; s.html = {"full": [], "mid": [], "top": []}; s.js = []; s.n = 0; s.cam = []; s.vids = []
    def L(s, t): return round(t - s.t0, 3)
    def id(s, p="e"): s.n += 1; return f"{p}{s.n}"
    def j(s, code): s.js.append(code)
    # ---------- mídia
    def vid(s, clip, t0, t1, ms=0.0, w=1920, pos="50% 50%", grade="", speed=1.0):
        """trecho preparado do B-roll; devolve a tag <video>."""
        vid = f"v{s.i}_{len(s.vids)}"; d = t1 - t0; s.vids.append((clip, ms, d + .3, vid, w, grade, speed))
        return f'<video id="{vid}" class="clip" data-start="{s.L(t0)}" data-duration="{round(d, 3)}" data-media-start="0" data-track-index="{20 + len(s.vids)}" muted playsinline style="object-position:{pos}" src="assets/media/{vid}.mp4"></video>'
    # ---------- cenas cheias
    def iris(s, t0, t1, clip=None, ms=0.0, inner="", dark=True, grade="", sound="iris", hold=False, speed=1.0, pos="50% 50%", d=.62):
        i = s.id("f"); body = s.vid(clip, t0, t1, ms, grade=grade, speed=speed, pos=pos) if clip else '<div class="stagebg"></div>'
        s.html["full"].append(f'<div class="full" id="{i}"><div class="zoom">{body}</div>{"<div class=dark></div>" if dark and clip else ""}{inner}</div>')
        s.j(f'N.iris("#{i}",{s.L(t0)},{s.L(t1)},{{hold:{str(hold).lower()},d:{d}}});'); sfx(t0, sound);
        if not hold: sfx(t1 - .40, "iris_out")
        return i
    def card(s, t0, t1, x, y, w, h, inner, thread=True, cls="", layer="mid", sound="born", tilt=0, out=True, d=.62):
        i = s.id("c"); s.html[layer].append(f'<div class="card {cls}" id="{i}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">{inner}</div>')
        if thread:
            ex = x + w if x + w / 2 < 960 else x; s.j(f'N.thread({ex + (-6 if x + w / 2 < 960 else 6)},{y + h / 2},{s.L(t0) - .06},{s.L(t1) - .1});')
        s.j(f'N.born("#{i}",{s.L(t0)},{{until:{s.L(t1)},tilt:{tilt},d:{d}}});');
        if out: s.j(f'N.swallow("#{i}",{s.L(t1) - .34});'); sfx(t1 - .30, "swallow")
        sfx(t0, sound); return i
    def big(s, t0, t1, text, x=960, y=330, size=150, kind="slam", cls="", sound="slam", align="center", layer="top"):
        i = s.id("b"); ws = "".join(f'<span class="x">{w}</span> ' for w in text.split(" ")); tr = {"center": "margin-left:-960px;width:1920px;text-align:center", "left": ""}[align]
        s.html[layer].append(f'<div class="big {cls}" id="{i}" style="left:{x}px;top:{y}px;font-size:{size}px;{tr}">{ws}</div>'); s.j(f'N.big("#{i}",{s.L(t0)},{s.L(t1)},"{kind}");'); sfx(t0, sound); return i
    def sides(s, t0, t1, left, right, size=130, y=330, cls="", sound="hit", kind="slam"):
        """frase partida dos dois lados do rosto (nada cobre a cabeça)."""
        for k, tx in enumerate((left, right)):
            i = s.id("w"); ws = "".join(f'<span class="x">{w}</span> ' for w in tx.split(" ")); st = "left:64px;text-align:left" if k == 0 else "right:64px;text-align:right"
            s.html["top"].append(f'<div class="big {cls}" id="{i}" style="{st};top:{y}px;font-size:{size}px">{ws}</div>'); s.j(f'N.big("#{i}",{s.L(t0) + k * .16},{s.L(t1)},"{kind}");')
        sfx(t0, sound)
    def chip(s, t0, t1, text, x, y, cls="", sound="pop", layer="top"):
        i = s.id("h"); s.html[layer].append(f'<div class="chip {cls}" id="{i}" style="left:{x}px;top:{y}px">{text}</div>'); s.j(f'N.pop("#{i}",{s.L(t0)});N.off("#{i}",{s.L(t1)});'); sfx(t0, sound); return i
    def pulse(s, t, k=1.0, sound="pulse"): s.j(f"N.pulse({s.L(t)},{k});"); sfx(t, sound) if sound else None
    def term(s, t0, t1, x, y, w, h, title, lines, layer="mid", thread=True):
        """lines: [(t, texto, dur)] digitadas."""
        i0 = s.n; rows = "".join(f'<span class="tl" id="t{s.i}_{i0}_{k}">{l[1]}</span>' for k, l in enumerate(lines))
        c = s.card(t0, t1, x, y, w, h, f'<div class="bar"><b></b><b></b><b></b><span>{title}</span></div><div class="term">{rows}</div>', layer=layer, thread=thread)
        for k, l in enumerate(lines):
            import re; n = max(4, len(re.sub("<[^>]+>", "", l[1]))); d = l[2] if len(l) > 2 else min(1.4, n * .030); s.j(f'N.type("#t{s.i}_{i0}_{k}",{s.L(l[0])},{round(d, 2)},{n});'); sfx(l[0], "type", d)
        return c
    def win(s, t0, t1, x, y, w, h, title, img, scroll=0, iw=None, layer="mid", thread=True, top=0, tilt=0):
        c = s.card(t0, t1, x, y, w, h, f'<div class="bar"><b></b><b></b><b></b><span>{title}</span></div><div class="cv" style="top:46px"><img id="im{s.i}_{s.n}" src="assets/media/{img}" style="position:absolute;left:0;top:{-top}px;width:{iw or w}px"></div>', layer=layer, thread=thread, tilt=tilt)
        if scroll: s.j(f'tl.to("#im{s.i}_{s.n - 1}",{{y:{-scroll},duration:{round(t1 - t0 - .5, 2)},ease:"sine.inOut"}},{s.L(t0) + .45});')
        return c
    def vcard(s, t0, t1, x, y, w, h, clip, ms=0.0, label="", thread=True, tilt=0, layer="mid", pos="50% 50%", grade="", sound="born"):
        lab = f'<div class="abs" style="left:0;right:0;bottom:0;padding:60px 26px 20px;background:linear-gradient(to top,rgba(8,6,5,.92),rgba(8,6,5,0));font-size:32px;font-weight:800;letter-spacing:-.02em">{label}</div>' if label else ""
        return s.card(t0, t1, x, y, w, h, f'<div class="cv">{s.vid(clip, t0, t1, ms, w=960, pos=pos, grade=grade)}</div>{lab}', thread=thread, tilt=tilt, layer=layer, sound=sound)
    def stepcard(s, t, n, title, dur=1.35):
        """ritual: o núcleo abre, mostra o número da etapa e volta."""
        i = s.id("s"); s.html["full"].append(f'<div class="full" id="{i}"><div class="stagebg"></div><div class="abs" id="{i}n" style="left:0;width:1920px;top:120px;text-align:center;font-size:430px;font-weight:900;letter-spacing:-.06em;line-height:1;color:var(--ac)">{n}</div><div class="abs" id="{i}t" style="left:0;width:1920px;top:560px;text-align:center;font-size:92px;font-weight:800;letter-spacing:-.04em">{title}</div></div>')
        a = s.L(t); s.j(f'N.iris("#{i}",{a},{a + dur},{{d:.42}});tl.fromTo("#{i}n",{{scale:.2,y:420,opacity:0}},{{scale:1,y:0,opacity:1,duration:.5,ease:"expo.out",immediateRender:false}},{a + .12});tl.fromTo("#{i}t",{{y:150,opacity:0}},{{y:0,opacity:1,duration:.45,ease:"expo.out",immediateRender:false}},{a + .26});N.pulse({a + .14},1.4);'); sfx(t + .02, "step"); sfx(t + dur - .40, "iris_out")
    # ---------- página
    def build(s, root, env):
        d = os.path.join(root, f"c{s.i:02d}"); md = os.path.join(d, "assets", "media"); os.makedirs(md, exist_ok=True); os.makedirs(os.path.join(d, "assets", "fonts"), exist_ok=True)
        for f in ("Inter.ttf", "InstrumentSerif-Italic.ttf", "JetBrainsMono.ttf"): shutil.copyfile(os.path.join(A, f), os.path.join(d, "assets", "fonts", f))
        for f in ("gsap.min.js",): shutil.copyfile(os.path.join(W, f), os.path.join(d, "assets", f))
        shutil.copyfile(os.path.join(W, "nucleo.js"), os.path.join(d, "assets", "nucleo.js")); dur = round(s.t1 - s.t0, 3)
        def need(o, src, key):
            k = o + ".key"
            if os.path.exists(o) and os.path.exists(k) and open(k).read() == key: return False
            open(k, "w").write(key); return True
        b = os.path.join(md, "base.mp4"); bd = min(s.t1, TOT - .02) - s.t0
        if need(b, "base", f"g2{s.t0}{s.t1}"): subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{s.t0:.4f}", "-i", os.path.join(W, "base.mp4"), "-t", f"{bd + .1:.3f}", "-an", "-vf", "colorbalance=rm=.05:gm=-.058:bm=.03:gh=-.03:bh=.0:rh=.015,eq=saturation=1.10:contrast=1.06", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-g", "15", b], check=True)
        for clip, ms, dd, vid, w, gr, sp in s.vids:
            o = os.path.join(md, vid + ".mp4")
            if not need(o, clip, f"{clip}{ms}{dd:.2f}{w}{gr}{sp}"): continue
            vf = (f"setpts=PTS/{sp}," if sp != 1 else "") + f"fps=30,scale={w}:-2:force_original_aspect_ratio=increase" + ("," + gr if gr else "")
            p = os.path.join(W, clip if clip.endswith((".mp4", ".mov")) else f"broll/{clip}.mp4"); subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-stream_loop", "3", "-ss", f"{ms:.3f}", "-i", p, "-t", f"{dd:.3f}", "-an", "-vf", vf + ",scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-g", "10", o], check=True)
        for f in os.listdir(os.path.join(W, "web")):
            if f.endswith((".png", ".jpg")):
                o = os.path.join(md, f)
                if not os.path.exists(o) or os.path.getsize(o) != os.path.getsize(os.path.join(W, "web", f)): shutil.copyfile(os.path.join(W, "web", f), o)
        C = [dict(t0=s.L(c["t0"]), t1=s.L(min(c["t1"], s.t1)), w=[[s.L(x[0]), s.L(x[1]), H.escape(x[2])] for x in c["w"]]) for c in chunks() if s.t0 - .01 <= c["t0"] < s.t1 - .05]
        # câmera: respiração ancorada no núcleo
        cam = []; t = 0.0; z = [1.0, 1.055]; k = 0
        while t < dur - .5:
            L = 6.4 + (k % 3) * 1.1; cam.append(f'tl.fromTo("#cam",{{scale:{z[k % 2]}}},{{scale:{z[(k + 1) % 2]},duration:{min(L, dur - t):.2f},ease:"sine.inOut",immediateRender:{str(k == 0).lower()}}},{t:.2f});'); t += L; k += 1
        NST = 8; PW, GAP = 92, 14; x0 = -(NST * PW + (NST - 1) * GAP) / 2; st = "".join(f'<div class="st" style="left:{x0 + q * (PW + GAP)}px;width:{PW}px"><i id="st{q}" style="transform:scaleX({1 if q + 1 < s.step else 0})"></i></div>' for q in range(NST))
        stjs = f'tl.fromTo("#st{s.step - 1}",{{scaleX:0}},{{scaleX:1,duration:{dur},ease:"none"}},0);' if 1 <= s.step <= NST else ""
        e0 = int(s.t0 * 15); ev = [round(float(v), 2) for v in env[e0:e0 + int(dur * 15)]]
        page = f'''<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=1920,height=1080"><script src="assets/gsap.min.js"></script><style>{open(os.path.join(W, "nucleo.css"), encoding="utf-8").read()}</style></head><body>
<div style="position:absolute;opacity:.001;font-size:8px;z-index:-1"><span style="font-family:NInter;font-weight:850">a</span><span style="font-family:NSerif">a</span><span style="font-family:NMono;font-weight:700">a</span></div>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="1920" data-height="1080">
<div id="pun" class="abs" style="inset:0;transform-origin:960px 806px"><div id="cam"><video id="base" class="clip" data-start="0" data-duration="{min(dur, round(bd, 3))}" data-media-start="0" data-track-index="1" muted playsinline src="assets/media/base.mp4"></video></div>
<div id="vig"></div><div id="mid" class="abs" style="inset:0">{"".join(s.html["mid"])}</div>{"".join(s.html["full"])}</div>
<div id="scrim"></div><svg id="svg" viewBox="0 0 1920 1080"></svg><div id="topl" class="abs" style="inset:0">{"".join(s.html["top"])}</div>
<div id="orb"><div class="g"></div><div class="r"></div><div class="d"></div></div><div id="caps"></div>
<div id="steps">{st}<div id="stl">{s.label}</div></div><div id="flash"></div></div>
<script src="assets/nucleo.js"></script><script>
window.__timelines=window.__timelines||{{}};const tl=gsap.timeline({{paused:true}});const N=NUCLEO(tl,{{}});
{chr(10).join(cam)}
N.voice({json.dumps(ev)},15);{stjs}
N.captions({json.dumps(C, ensure_ascii=False)});
{chr(10).join(s.js)}
window.__timelines["main"]=tl;</script></body></html>'''
        open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page)
        for f, c in (("hyperframes.json", '{"registry":"https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry"}'), ("meta.json", json.dumps({"id": f"c{s.i:02d}", "name": f"c{s.i:02d}"})), ("package.json", '{"private":true}')):
            o = os.path.join(W, "..", "reel_novo_viral", "hf", "reel", f); open(os.path.join(d, f), "w").write(open(o).read() if os.path.exists(o) else c)
def envelope():
    w = wave.open(os.path.join(W, "voice_cut.wav")); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768; h = w.getframerate() // 15; n = len(x) // h; e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)); e = e / np.percentile(e, 95); e = np.clip(e, 0, 1); o = e.copy()
    for i in range(1, n): o[i] = max(e[i], o[i - 1] * .72)
    return np.concatenate([o, np.zeros(60)])
