from eng import *
GR = "eq=contrast=1.10:saturation=.88:gamma=.90,colorbalance=rs=.02:bs=-.03:rh=.03:bh=-.03"
FOLD = lambda c="#F2784B": f'<svg viewBox="0 0 220 170" style="width:100%;height:100%"><path d="M10 34q0-18 18-18h52l20 22h92q18 0 18 18v88q0 18-18 18H28q-18 0-18-18z" fill="{c}" opacity=".62"/><path d="M4 66q0-14 16-14h180q16 0 15 15l-8 80q-2 15-17 15H30q-15 0-16-15z" fill="{c}"/><path d="M20 62h180" stroke="#fff" stroke-opacity=".35" stroke-width="4" stroke-linecap="round"/></svg>'
CHK = '<svg viewBox="0 0 40 40" style="width:38px;height:38px;flex:none"><circle cx="20" cy="20" r="18" fill="#7FD8A4"/><path d="M11 21l6 6 12-13" fill="none" stroke="#0E1A13" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>'
CUR = '<svg viewBox="0 0 24 24" style="width:100%;height:100%"><path d="M4 2l15 11-7 1 4 7-3 1.6-4-7-5 5z" fill="#fff" stroke="#111" stroke-width="1.4"/></svg>'
CH = []
def ch(i, a, b, step, label): c = Ch(i, a, b, step, label); CH.append(c); return c
def inner(c, html_, layer=None): c.html[layer or "top"].append(html_)
def cursor(c, t0, pts, t_click, t1):
    i = c.id("k"); inner(c, f'<div class="cur" id="{i}" style="left:0;top:0">{CUR}</div>'); a = c.L(t0)
    c.j(f'tl.set("#{i}",{{opacity:1,x:{pts[0][0]},y:{pts[0][1]}}},{a});tl.to("#{i}",{{x:{pts[1][0]},y:{pts[1][1]},duration:{max(.3, t_click - t0 - .12):.2f},ease:"power3.inOut"}},{a});tl.to("#{i}",{{scale:.72,duration:.07,yoyo:true,repeat:1}},{c.L(t_click)});tl.set("#{i}",{{opacity:0}},{c.L(t1)});'); sfx(t_click, "click")
def rows(c, cid, items, t1):
    """linhas que entram dentro de um cartão: [(t, html)] -> ids criados no html do cartão"""
    for k, (t, s_) in enumerate(items): c.j(f'tl.fromTo("#{cid}r{k}",{{x:-60,opacity:0}},{{x:0,opacity:1,duration:.4,ease:"expo.out",immediateRender:true}},{c.L(t)});'); sfx(t, s_)
def caption_src(c, t0, t1, text): # crédito/etiqueta discreta no canto
    i = c.id("q"); inner(c, f'<div class="abs lbl" id="{i}" style="right:44px;top:34px;font-size:19px;opacity:0;color:#E9DFD2">{text}</div>'); c.j(f'tl.to("#{i}",{{opacity:.8,duration:.3}},{c.L(t0)});tl.to("#{i}",{{opacity:0,duration:.2}},{c.L(t1) - .2});')

# ============================================================ 0 · GANCHO
c = ch(0, 0, 16.2, 0, "8 etapas pra uma IA editar por você")
raw = c.vid("raw_hook.mp4", 0, 6.2, 0)
c.html["mid"].append(f'<div class="abs" id="raw" style="inset:0;clip-path:inset(0 0 0 0);overflow:hidden">{raw}<div class="abs" style="left:54px;top:44px;font:700 30px NMono;color:#fff;text-shadow:0 2px 8px #000"><span id="rec" style="color:#FF4438">●</span> REC &nbsp;BRUTO</div><div class="abs" style="inset:24px;border:2px solid rgba(255,255,255,.28)"></div></div><div class="abs" id="wl" style="left:1920px;top:0;width:6px;height:1080px;background:#FFD9C2;box-shadow:0 0 44px 10px rgba(242,120,75,.9);opacity:0"></div>')
c.j('tl.to("#rec",{opacity:.15,duration:.45,yoyo:true,repeat:11,ease:"none"},0);')
c.pulse(.05, 1.8, "ignite")
c.vcard(1.28, 4.18, 64, 190, 520, 420, "Y_robo_teclado", 1.0, "A inteligência artificial", pos="40% 50%", grade=GR)
c.vcard(2.72, 4.18, 1336, 190, 520, 420, "editor2", 2.0, "O editor", pos="40% 50%", grade=GR)
c.chip(3.05, 4.05, "ou", 906, 96, "ac")
# virada bruto -> tratado, com o fio de luz
c.j('tl.set("#wl",{opacity:1},4.45);tl.fromTo("#raw",{clipPath:"inset(0px 0px 0px 0px)"},{clipPath:"inset(0px 1920px 0px 0px)",duration:1.35,ease:"power2.inOut",immediateRender:false},4.45);tl.fromTo("#wl",{x:0},{x:-1926,duration:1.35,ease:"power2.inOut",immediateRender:false},4.45);tl.set(["#raw","#wl"],{opacity:0},5.85);'); sfx(4.45, "wipe")
c.sides(5.72, 6.62, "alto", "padrão", 168, 310, "serif")
c.iris(6.45, 7.50, "own_ancora", 4.9, hold=True, sound="iris", d=.4); c.iris(7.02, 7.95, "Y_charge_explo", 2.6, hold=True, sound="iris_s", d=.36); c.iris(7.48, 8.20, "burst", 2.0, sound="iris_s", d=.36)
c.term(8.45, 12.55, 64, 150, 590, 440, "claude code — sessão desta edição", [(8.95, '<span class="y">bruto</span>      9 min 01 s', .4), (9.5, '<span class="badc">erros</span>      37 trechos fora', .45), (10.1, '<span class="k">cortes</span>     131 emendas', .4), (10.7, '<span class="okc">queixo</span>     travado na tela', .45), (11.3, '<span class="y">final</span>      6 min 56 s', .4)])
c.card(9.6, 12.55, 1290, 190, 560, 340, '<div style="padding:44px 46px"><div class="lbl">PROVA</div><div style="font-size:60px;font-weight:850;letter-spacing:-.04em;line-height:1.02;margin-top:16px">Você está vendo uma edição feita pelo <span class="k">Claude Code</span></div></div>')
c.pulse(12.0, 1.0); c.sides(12.75, 14.95, "passo", "a passo", 150, 330, sound="whoosh", kind="rise"); c.pulse(13.6, .8); c.pulse(14.4, .8)
for k, (x, n, t) in enumerate(((110, "Pro", 15.10), (1370, "Max", 15.58))):
    c.card(t, 16.12 if k else 16.10, x, 270, 440, 250, f'<div style="padding:46px;text-align:center"><div class="lbl">ASSINATURA</div><div style="font-size:124px;font-weight:880;letter-spacing:-.05em" class="{"k" if k == 0 else "y"}">{n}</div></div>')

# ============================================================ 1 · INSTALAR
c = ch(1, 16.2, 23.95, 1, "1 · Instale o Claude")
c.stepcard(16.25, 1, "Instale o Claude", 1.3)
c.card(18.0, 20.25, 110, 230, 440, 300, '<div style="padding:44px"><div class="lbl">VOCÊ PRECISA DE</div><div style="font-size:62px;font-weight:850;letter-spacing:-.04em;line-height:1.05;margin-top:18px">uma assinatura<br>do <span class="k">Claude</span></div></div>')
c.win(20.2, 23.75, 1270, 120, 590, 560, "claude.com/download", "claude.png", iw=980, top=70, scroll=0)
c.j(f'tl.to("#im1_{c.n-1}",{{scale:1.12,x:-190,duration:1.2,ease:"power2.inOut",transformOrigin:"50% 20%"}},{c.L(20.7)});')
cursor(c, 20.9, ((1180, 760), (1500, 400)), 21.85, 22.5)
c.card(22.0, 23.75, 110, 300, 440, 180, '<div style="padding:34px 38px"><div style="font-size:34px;font-weight:800">Instalando Claude…</div><div style="height:22px;border-radius:12px;background:rgba(255,255,255,.12);margin-top:24px;overflow:hidden"><div id="pb1" style="height:100%;width:100%;background:var(--ac);transform-origin:0 50%;transform:scaleX(0)"></div></div></div>')
c.j(f'tl.fromTo("#pb1",{{scaleX:0}},{{scaleX:1,duration:1.0,ease:"power2.inOut",immediateRender:false}},{c.L(22.25)});'); sfx(23.2, "ok"); c.pulse(23.22, .8, None)

# ============================================================ 2 · PASTAS
c = ch(2, 23.95, 57.0, 2, "2 · Crie as pastas e junte referências")
c.stepcard(24.0, 2, "Crie a pasta", 1.2)
def folder(c, t0, t1, x, y, w, name, tname, col="#F2784B", sound="folder", layer="mid"):
    i = c.card(t0, t1, x, y, w, int(w * .98), f'<div style="position:absolute;left:8%;top:0;width:84%;height:74%">{FOLD(col)}</div><div class="tl" id="fn{c.i}_{c.n}" style="position:absolute;left:-60px;right:-60px;top:78%;text-align:center;font-size:40px;font-weight:800;letter-spacing:-.03em;text-shadow:0 4px 18px #000;white-space:nowrap">{name}</div>', cls="flat", sound=sound, layer=layer)
    k = c.n - 1; c.j(f'N.type("#fn{c.i}_{k}",{c.L(tname)},{max(.3, len(name) * .045):.2f},{len(name)});'); sfx(tname, "type", len(name) * .045); return i
folder(c, 25.5, 34.95, 210, 190, 330, "edição de vídeo", 28.5)
folder(c, 31.35, 34.95, 1370, 190, 330, "treinamento", 34.05, "#FFC46B")
c.chip(32.5, 34.85, "subpasta", 1440, 590, "")
c.iris(35.15, 38.35, "boxer", 3.2, grade="eq=contrast=1.22:gamma=1.15:saturation=.7", sound="iris")
c.big(35.75, 38.1, "treinar a IA", y=250, size=230, kind="slam", sound="punch")
c.card(38.45, 40.6, 100, 230, 470, 260, '<div style="padding:44px"><div class="lbl">O ALUNO</div><div style="font-size:72px;font-weight:860;letter-spacing:-.04em;margin-top:14px">seu próprio<br><span class="k">Claude</span></div></div>')
c.iris(40.3, 43.1, "pottery", 1.0, grade=GR, sound="iris")
c.big(41.1, 42.95, "modelar um estilo", y=230, size=200, kind="rise", cls="serif", sound="whoosh")
for k, (x, clip, ms, t) in enumerate(((90, "tvs", 1.0, 43.6), (1330, "own_caro", 5.2, 46.2))):
    c.vcard(t, 50.9, x, 210, 500, 330, clip, ms, ("canal que já deu certo", "o seu canal")[k], grade=GR if k == 0 else "")
c.html["top"].append('<svg class="abs" id="cp" viewBox="0 0 1920 1080" style="inset:0;width:1920px;height:1080px;opacity:0"><path id="cpp" d="M600 130 C820 20 1100 20 1316 130" fill="none" stroke="#FFC46B" stroke-width="7" stroke-linecap="round"/><path d="M1316 130l-34-6m34 6l-12-32" stroke="#FFC46B" stroke-width="7" stroke-linecap="round" fill="none"/></svg>')
c.j(f'tl.set("#cp",{{opacity:1}},{c.L(46.4)});N.draw("#cpp",{c.L(46.4)},.6);tl.set("#cp",{{opacity:0}},{c.L(50.85)});'); sfx(46.4, "whoosh")
c.chip(46.8, 50.8, "modelar, não copiar", 110, 572, "ac"); c.chip(49.1, 50.8, "até gringo", 1470, 572)
c.sides(51.2, 53.4, "edições", "que você ama", 84, 330, sound="whoosh", kind="rise")
for k, (x, clip, ms, t, lb) in enumerate(((70, "own_ancora", 5.4, 53.5, "referência 1"), (70, "Y_charge_robo", 2.2, 53.86, "referência 2"), (1390, "crt", 2.0, 54.15, "referência 3"))):
    c.vcard(t, 55.75 + k * .14, x, 130 + (k % 2) * 300, 460, 270, clip, ms, lb, tilt=(-3, 2, 3)[k], grade="" if k == 0 else GR, sound="card")
folder(c, 55.2, 56.95, 1390, 470, 250, "treinamento", 55.35, "#FFC46B", sound="folder")

# ============================================================ 3 · SKILLS
c = ch(3, 57.0, 97.0, 3, "3 · Instale as skills")
c.stepcard(57.35, 3, "Instale as skills", 1.35)
c.iris(60.0, 63.35, None, sound="iris")
c.big(60.35, 63.1, "tudo na descrição", y=170, size=150, kind="slam", sound="hit")
c.html["top"].append('<svg class="abs" id="ar" viewBox="0 0 200 260" style="left:860px;top:380px;width:200px;height:260px;opacity:0"><path d="M100 14v200M26 142l74 78 74-78" fill="none" stroke="#F2784B" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/></svg>')
c.j(f'tl.set("#ar",{{opacity:1}},{c.L(60.7)});tl.fromTo("#ar",{{y:-40}},{{y:60,duration:.38,yoyo:true,repeat:5,ease:"sine.inOut",immediateRender:false}},{c.L(60.7)});tl.set("#ar",{{opacity:0}},{c.L(63.0)});')
for k in range(3): sfx(60.9 + k * .76, "tap")
c.vcard(63.5, 66.9, 100, 210, 520, 360, "clockwork", 1.0, "cada uma tem uma função", grade=GR, sound="gears")
SK = [(68.30, "Remotion", "vídeo feito com código", "remotion.png", "remotion-dev/skills"), (72.45, "FFmpeg", "corta, junta e converte", "ffmpeg.png", "ffmpeg.org"), (75.30, "Browser Use", "controla o navegador", "browser-use.png", "browser-use/browser-use"), (76.55, "Video Use", "edita com agentes", "video-use.png", "browser-use/video-use"), (78.6, "Frontend Design", "visual sem cara de IA", "frontend.png", "anthropics/skills"), (80.1, "Taste Skill", "direção de arte", "taste.png", "Leonxlnx/taste-skill")]
for k, (t, n, f, im, u) in enumerate(SK):
    t1 = SK[k + 1][0] + .02 if k + 1 < len(SK) else 81.9
    c.win(t, t1, 1290, 130, 580, 560, u, im, iw=1150, top=60, scroll=90 if t1 - t > 2 else 30)
    x, y = 60 + (k % 2) * 290, 130 + (k // 2) * 190; i = c.id("g")
    c.html["mid"].append(f'<div class="card" id="{i}" style="left:{x}px;top:{y}px;width:276px;height:172px"><div style="padding:22px 24px"><div style="display:flex;gap:12px;align-items:center">{CHK}<div class="lbl" style="font-size:19px">skill {k + 1}</div></div><div style="font-size:33px;font-weight:850;letter-spacing:-.035em;margin-top:13px;white-space:nowrap">{n}</div><div style="font-size:21px;font-weight:600;color:var(--mut);margin-top:5px;white-space:nowrap">{f}</div></div></div>')
    c.j(f'N.born("#{i}",{c.L(t + .28)},{{until:{c.L(84)}}});N.swallow("#{i}",{c.L(83.55 + k * .06)});N.pulse({c.L(t + .3)},.8);'); sfx(t + .28, "slot", k)
sfx(83.6, "swallow")
c.iris(84.0, 87.0, "ink", 4.0, sound="iris_big", grade="eq=contrast=1.1")
c.big(84.1, 86.85, "a sua própria skill", y=230, size=200, kind="slam", cls="serif", sound="hit")
c.card(87.15, 91.4, 90, 220, 500, 330, f'<div style="padding:40px 44px"><div class="lbl">SKILL.md</div><div style="font-size:58px;font-weight:850;letter-spacing:-.04em;line-height:1.05;margin-top:12px">a minha está<br>na <span class="k">descrição</span></div><div style="font-size:27px;color:var(--mut);margin-top:22px">use como ponto de partida</div></div>')
c.vcard(91.5, 95.0, 1330, 210, 500, 340, "eye", .6, "treine o seu olhar", grade=GR)
c.chip(92.6, 95.0, "procure referências", 150, 330, "ac"); c.chip(94.6, 96.9, "depois: peça a análise", 150, 430)

# ============================================================ 4 · ANÁLISE
c = ch(4, 97.0, 126.0, 4, "4 · Peça a análise das referências")
c.stepcard(97.1, 4, "Peça a análise", 1.35)
c.term(99.0, 101.75, 90, 200, 620, 300, "você → claude", [(99.3, "Analise cada vídeo", .6), (100.0, "da pasta <span class='y'>treinamento</span>.", .7), (100.9, "Camada por camada.", .6)])
# bancada de análise: 8 leituras sobre a referência
c.iris(101.7, 113.05, None, sound="iris")
def panel(c, t0, t1, n, title, body, js="", s="scan"):
    i = c.id("a"); c.html["top"].append(f'<div class="card" id="{i}" style="left:470px;top:60px;width:980px;height:630px">{body}<div class="abs" style="left:34px;top:26px;padding:9px 20px;border-radius:24px;background:rgba(10,8,6,.86);font:700 24px NMono;color:var(--am)">{n}/8 · {title}</div></div>')
    c.j(f'tl.fromTo("#{i}",{{scale:1.12,opacity:0,filter:"blur(16px)"}},{{scale:1,opacity:1,filter:"blur(0px)",duration:.26,ease:"expo.out",immediateRender:false}},{c.L(t0)});tl.to("#{i}",{{opacity:0,scale:.93,duration:.12}},{c.L(t1) - .12});N.pulse({c.L(t0)},.7);{js}'); sfx(t0, s); return i
v = lambda clip, ms, a, b, g="": f'<div class="cv">{c.vid(clip, a, b, ms, w=1200, grade=g)}</div>'
P = [101.95, 103.0, 104.9, 105.82, 106.9, 108.0, 109.1, 110.5, 113.0]
panel(c, P[0], P[1], 1, "composição", v("own_ancora", 5.6, P[0], P[1]) + '<svg viewBox="0 0 980 630" class="abs" style="inset:0"><path d="M327 0V630M653 0V630M0 210H980M0 420H980" stroke="#FFC46B" stroke-width="4"/><circle cx="653" cy="420" r="26" fill="none" stroke="#F2784B" stroke-width="7"/></svg>')
b = "".join(f'<i class="abs pc" style="left:{60 + k * 45}px;bottom:150px;width:26px;height:{h}px;border-radius:8px;background:{"#F2784B" if k in (3, 9, 15) else "#6B5A4E"};transform-origin:50% 100%;display:block"></i>' for k, h in enumerate((90, 150, 110, 330, 70, 120, 90, 160, 110, 350, 80, 130, 90, 140, 100, 340, 70, 120, 90)))
panel(c, P[1], P[2], 2, "pacing = tempo", b + '<div class="abs" style="left:60px;bottom:70px;font-size:36px;font-weight:800">o tempo de cada plano</div>', f'tl.fromTo(".pc",{{scaleY:0}},{{scaleY:1,duration:.5,stagger:.06,ease:"expo.out",immediateRender:false}},{c.L(P[1]) + .1});', "tick")
ly = "".join(f'<div class="abs ly" style="left:210px;top:{330 - k * 92}px;width:560px;height:230px;display:flex;align-items:flex-end;border-radius:20px;border:3px solid {cl};background:{cl}22;font:800 30px NInter;color:{cl};padding:16px 24px">{nm}</div>' for k, (nm, cl) in enumerate((("vídeo", "#A79F93"), ("cor", "#7FD8A4"), ("gráfico", "#FFC46B"), ("texto", "#F2784B"))))
panel(c, P[2], P[3], 3, "camadas", f'<div class="abs" style="inset:0;transform:perspective(1400px) rotateX(38deg) rotateZ(-8deg)">{ly}</div>', f'tl.fromTo(".ly",{{y:220,opacity:0}},{{y:0,opacity:1,duration:.4,stagger:.07,ease:"back.out(1.4)",immediateRender:false}},{c.L(P[2]) + .06});', "stack")
wv = "".join(f'<i class="abs" style="left:{50 + k * 14.6:.0f}px;top:{330 - h / 2:.0f}px;width:8px;height:{h}px;border-radius:5px;background:#F2784B;display:block"></i>' for k, h in enumerate([(0 if 24 <= k <= 36 else int(60 + 210 * abs(math_sin))) for k, math_sin in enumerate(__import__("numpy").sin(__import__("numpy").arange(60) * 1.7))]))
panel(c, P[3], P[4], 4, "pausas", wv + '<div class="abs" id="gap" style="left:400px;top:190px;width:190px;height:290px;border-radius:20px;border:4px dashed #FFC46B;display:flex;align-items:center;justify-content:center;font-size:36px;font-weight:850;color:#FFC46B">respiro</div>', f'tl.fromTo("#gap",{{scale:1.6,opacity:0}},{{scale:1,opacity:1,duration:.35,ease:"expo.out",immediateRender:false}},{c.L(P[3]) + .18});', "gap")
panel(c, P[4], P[5], 5, "transições", v("own_chave", .4, P[4], P[5]) + f'<div class="cv" id="tr2" style="clip-path:circle(0px at 490px 420px)">{c.vid("neural", P[4], P[5], 2, w=1200)}</div>', f'tl.fromTo("#tr2",{{clipPath:"circle(0px at 490px 420px)"}},{{clipPath:"circle(700px at 490px 420px)",duration:.6,ease:"expo.inOut",immediateRender:false}},{c.L(P[4]) + .25});', "iris_s")
panel(c, P[5], P[6], 6, "efeitos sonoros", v("faders", 4, P[5], P[6], GR), "", "fader")
panel(c, P[6], P[7], 7, "motion graphics", '<svg viewBox="0 0 980 630" class="abs" style="inset:0"><path d="M140 520H860M140 520V110" stroke="#6B5A4E" stroke-width="5"/><path id="bz" d="M140 520C420 520 300 130 860 130" fill="none" stroke="#F2784B" stroke-width="10" stroke-linecap="round"/><path d="M140 520H420M860 130H560" stroke="#FFC46B" stroke-width="3" stroke-dasharray="10 10"/><circle cx="420" cy="520" r="14" fill="#FFC46B"/><circle cx="560" cy="130" r="14" fill="#FFC46B"/><rect id="bzq" x="112" y="492" width="56" height="56" rx="14" fill="#fff"/></svg>', f'N.draw("#bz",{c.L(P[6]) + .1},.7);tl.fromTo("#bzq",{{x:0,y:0}},{{x:720,y:-390,duration:.9,ease:"power4.out",immediateRender:false}},{c.L(P[6]) + .2});', "whoosh")
panel(c, P[7], P[8], 8, "efeitos visuais", v("Y_charge_explo", 2.0, P[7], P[8]), "", "boom_s"); caption_src(c, P[7], P[8], "Charge · Blender Studio · CC BY")
c.chip(111.8, 113.0, "tudo isso ✓", 1490, 330, "ac")
c.vcard(113.4, 115.9, 90, 210, 520, 350, "cinema", 2, "a composição total", grade=GR)
c.iris(115.9, 120.6, "blueprint", 3.0, grade="eq=contrast=1.2:saturation=.55:gamma=.80", sound="iris")
c.big(116.5, 120.3, "linha de base", y=230, size=220, kind="rise", cls="serif", sound="pencil")
c.html["top"].append('<svg class="abs" viewBox="0 0 1920 1080" style="inset:0;width:1920px;height:1080px"><path id="lb" d="M300 500H1620" stroke="#F2784B" stroke-width="10" stroke-linecap="round" opacity="0"/></svg>'); c.j(f'tl.set("#lb",{{opacity:1}},{c.L(117.0)});N.draw("#lb",{c.L(117.0)},.9);tl.set("#lb",{{opacity:0}},{c.L(120.25)});')
c.card(121.2, 125.6, 90, 190, 480, 380, f'<div style="padding:38px 42px"><div class="lbl">ANTES DE TUDO</div><div id="c{c.i}r0" style="display:flex;gap:18px;align-items:center;font-size:42px;font-weight:800;margin-top:30px">{CHK}referências</div><div id="c{c.i}r1" style="display:flex;gap:18px;align-items:center;font-size:42px;font-weight:800;margin-top:26px">{CHK}análise</div><div id="c{c.i}r2" style="display:flex;gap:18px;align-items:center;font-size:42px;font-weight:800;margin-top:26px">{CHK}<span class="k">sua modelagem</span></div></div>')
rows(c, f"c{c.i}", [(122.2, "tap"), (123.0, "tap"), (124.2, "ok")], 125.6)

# ============================================================ 5 · LAPIDAR
c = ch(5, 126.0, 149.5, 5, "5 · Lapide até virar a sua skill")
c.stepcard(126.15, 5, "Lapide", 1.25)
c.iris(127.9, 131.0, "sculptor", 1.5, grade=GR, sound="iris"); c.big(128.6, 130.8, "até ficar bem definida", y=150, size=120, kind="rise", sound="chisel")
def bubble(c, t0, t1, x, y, text, me=True):
    i = c.id("u"); c.html["mid"].append(f'<div class="card" id="{i}" style="left:{x}px;top:{y}px;width:520px;height:104px;border-radius:34px;{"background:var(--ac);color:#1A0C06" if me else ""}"><div style="padding:27px 34px;font-size:38px;font-weight:780;letter-spacing:-.025em;white-space:nowrap">{text}</div></div>'); c.j(f'N.born("#{i}",{c.L(t0)},{{until:{c.L(t1)}}});N.swallow("#{i}",{c.L(t1) - .34});'); sfx(t0, "msg")
bubble(c, 132.65, 136.0, 70, 150, "ajusta esse tempo"); bubble(c, 133.5, 136.1, 70, 290, "refaz esse corte"); bubble(c, 134.9, 136.2, 70, 430, "menos efeito aqui")
bubble(c, 133.0, 136.0, 1330, 220, "tempo ajustado ✓", False); bubble(c, 134.3, 136.1, 1330, 360, "corte refeito ✓", False)
for k, (x, t, cl, ms) in enumerate(((60, 136.6, "crt", 3), (60, 137.9, "timeline", 2), (1380, 139.3, "own_ancora", 5.6))):
    c.vcard(t, 142.6, x, 110 + (k % 2) * 310, 480, 285, cl, ms, f"versão {k + 1}" + (" ✓" if k == 2 else ""), grade="eq=saturation=.15:contrast=.8" if k == 0 else (GR if k == 1 else ""))
c.pulse(140.9, 1.2, "ok")
c.iris(143.9, 147.5, "archive", 8.0, grade="eq=gamma=1.15:contrast=1.15", sound="iris"); c.big(144.3, 147.2, "arquive a skill", y=180, size=190, kind="slam", sound="drawer")
c.card(144.7, 147.1, 800, 420, 320, 210, '<div style="padding:34px;text-align:center"><div style="font:800 44px NMono" class="y">SKILL.md</div><div style="font-size:28px;color:var(--mut);margin-top:18px">seu estilo, salvo</div></div>', thread=False, layer="top")
c.chip(147.8, 149.4, "agora sim: editar", 150, 360, "ac")

# ============================================================ 6 · BRUTOS
c = ch(6, 149.5, 182.0, 6, "6 · Alimente com o material bruto")
c.stepcard(149.7, 6, "Alimente com o bruto", 1.35)
c.iris(152.3, 154.9, "sdcard", 2.2, grade=GR, sound="iris"); c.big(153.2, 154.75, "arquivos brutos", y=180, size=190, kind="slam", sound="cardin")
c.chip(155.4, 157.9, "sem mostrar o rosto? pode", 90, 330)
c.iris(157.2, 161.7, "mics", .3, grade="eq=gamma=1.2:contrast=1.12", sound="iris", speed=.8)
c.card(158.4, 161.5, 200, 170, 520, 250, '<div style="padding:40px 46px"><div class="lbl">NARRAÇÃO IA</div><div style="font-size:78px;font-weight:860;letter-spacing:-.04em;margin-top:8px">ElevenLabs</div></div>', layer="top"); c.card(159.5, 161.5, 1200, 170, 520, 250, '<div style="padding:40px 46px"><div class="lbl">OU</div><div style="font-size:78px;font-weight:860;letter-spacing:-.04em;margin-top:8px" class="k">a sua voz</div></div>', layer="top")
folder(c, 161.8, 168.2, 160, 200, 320, "bruto", 162.2)
c.card(163.6, 168.2, 1390, 150, 400, 210, '<div style="padding:34px 40px"><div class="lbl">LÊ</div><div style="font:800 52px NMono" class="y">SKILL.md</div></div>'); c.card(165.6, 168.2, 1390, 400, 400, 210, f'<div style="padding:34px 40px"><div class="lbl">ENTREGA</div><div style="font-size:54px;font-weight:860;letter-spacing:-.04em">vídeo no<br><span class="k">seu estilo</span></div></div>'); c.pulse(164.4, 1)
# recapitulação em ciclo
c.iris(168.3, 180.4, None, sound="iris")
ring = '<svg class="abs" viewBox="0 0 1920 1080" style="inset:0;width:1920px;height:1080px"><path id="rg" d="M960 110 A290 290 0 1 1 959 110" fill="none" stroke="#F2784B" stroke-width="10" stroke-linecap="round" opacity="0"/></svg>'
c.html["top"].append(ring); c.j(f'tl.set("#rg",{{opacity:1}},{c.L(168.8)});N.draw("#rg",{c.L(168.8)},8.2,"none");tl.to("#rg",{{opacity:0,duration:.2}},{c.L(179.8)});')
for k, (x, y, t, a, b_) in enumerate(((1200, 150, 169.7, "1 · perfil", "o estilo que você quer"), (760, 470, 172.0, "2 · modelagem", "definida pela análise"), (300, 150, 176.2, "3 · ajustes", "a skill fica melhor"))):
    i = c.id("y"); c.html["top"].append(f'<div class="card" id="{i}" style="left:{x}px;top:{y}px;width:420px;height:180px"><div style="padding:32px 36px"><div style="font-size:50px;font-weight:860;letter-spacing:-.04em" class="{("k", "y", "okc")[k]}">{a}</div><div style="font-size:28px;color:var(--mut);margin-top:10px">{b_}</div></div></div>'); c.j(f'N.born("#{i}",{c.L(t)},{{until:{c.L(180)}}});N.swallow("#{i}",{c.L(179.5)});N.pulse({c.L(t)},1);'); sfx(t, "slot", k * 2)
c.big(178.0, 179.6, "e repete.", x=960, y=285, size=110, kind="slam", sound="hit")
# evolução
c.card(180.6, 182.0, 100, 250, 440, 290, '<div style="padding:40px"><div class="lbl">1º VÍDEO</div><div style="font-size:76px;font-weight:860;letter-spacing:-.04em" class="badc">não vai<br>ficar bom</div></div>', out=False)

# ============================================================ 6b · EVOLUÇÃO
c = ch(7, 182.0, 215.4, 6, "6 · Cada ajuste deixa a skill melhor")
c.iris(182.2, 185.3, "crt", 4.0, grade=GR, sound="glitch"); c.big(182.5, 185.0, "nem o segundo.", y=230, size=190, kind="slam", sound="hit")
c.iris(185.4, 189.0, "seedlings", 2.0, grade=GR, sound="grow"); c.big(186.0, 188.8, "treino + ajuste + referência", y=150, size=112, kind="rise", sound="whoosh")
c.iris(189.2, 198.0, None, sound="iris")
c.html["top"].append('<svg class="abs" id="gr" viewBox="0 0 1920 1080" style="inset:0;width:1920px;height:1080px;opacity:0"><path d="M420 640H1500M420 640V90" stroke="#6B5A4E" stroke-width="6" stroke-linecap="round"/><path id="gl" d="M430 630C700 620 820 560 960 470S1200 150 1480 120" fill="none" stroke="#F2784B" stroke-width="13" stroke-linecap="round"/><g font-family="NInter" font-weight="800" font-size="30" fill="#A79F93"><text x="1430" y="694">vídeos</text><text x="436" y="80">qualidade</text></g></svg>')
c.j(f'tl.set("#gr",{{opacity:1}},{c.L(189.5)});N.draw("#gl",{c.L(189.9)},5.6,"power1.in");tl.to("#gr",{{opacity:0,duration:.25}},{c.L(197.6)});')
for k, (x, y, t, n) in enumerate(((470, 560, 190.4, "vídeo 1"), (760, 490, 192.0, "vídeo 5"), (1030, 330, 193.8, "vídeo 12"), (1290, 130, 195.2, "nível alto"))): c.chip(t, 197.7, n, x, y, "ac" if k == 3 else "", sound="slot")
c.sides(198.1, 200.2, "guarda", "isso", 150, 330, sound="whoosh", kind="rise")
for k, (x, t, n, cl, ms) in enumerate(((70, 201.9, "alimentar", "hdd", 4), (70, 202.9, "treinar", "boxer", 5), (1370, 204.6, "ajustar", "clockwork", 4))): c.vcard(t, 207.0, x, 110 + (k % 2) * 300, 470, 275, cl, ms, f"{k + 1}. {n}", grade=GR if cl != "boxer" else "eq=contrast=1.2:gamma=1.1", sound="slot")
c.pulse(206.3, 1)
i = c.vcard(208.4, 215.2, 1250, 170, 600, 400, "own_chave", .9, "", sound="born")
c.html["top"].append('<svg class="abs" viewBox="0 0 1920 1080" style="inset:0;width:1920px;height:1080px"><circle id="er1" cx="1440" cy="300" r="64" fill="none" stroke="#FF5A4D" stroke-width="9" opacity="0"/><circle id="er2" cx="1690" cy="440" r="54" fill="none" stroke="#FF5A4D" stroke-width="9" opacity="0"/></svg>')
for k, t in enumerate((212.2, 212.6)): c.j(f'tl.set("#er{k + 1}",{{opacity:1}},{c.L(t)});N.draw("#er{k + 1}",{c.L(t)},.35);tl.to("#er{k + 1}",{{stroke:"#7FD8A4",duration:.2}},{c.L(214.2)});tl.set("#er{k + 1}",{{opacity:0}},{c.L(214.85)});'); sfx(t, "err")
c.chip(209.5, 212.0, "renderização boa", 120, 250); c.chip(212.3, 213.4, "viu um erro?", 120, 250, "ac"); c.big(213.3, 215.2, "ajuste na hora", x=90, y=330, size=104, kind="slam", align="left", sound="ok")

# ============================================================ 7 · MODELO
c = ch(8, 215.4, 264.7, 7, "7 · Escolha o modelo certo")
c.stepcard(215.6, 7, "Escolha o modelo", 1.3)
c.vcard(217.6, 220.7, 90, 200, 520, 350, "chip", 1.0, "isso muda tudo no treino", grade="eq=saturation=.75")
def picker(c, t0, t1, sel_t, x=1290, y=150):
    opt = [("Fable 5.2", "o melhor, pra quem pode investir"), ("Opus 5.5", "o que o plano Pro usa"), ("Sonnet 5.5", "mais leve"), ]
    r = "".join(f'<div class="abs" id="op{c.n}_{k}" style="left:22px;right:22px;top:{86 + k * 118}px;height:104px;border-radius:20px;padding:18px 28px;background:rgba(255,255,255,.04);border:2px solid rgba(255,255,255,.07)"><div style="font-size:40px;font-weight:830;letter-spacing:-.03em">{a}</div><div style="font-size:23px;color:var(--mut)">{b_}</div></div>' for k, (a, b_) in enumerate(opt)); n = c.n
    c.card(t0, t1, x, y, 560, 470, f'<div class="lbl" style="padding:30px 34px">MODELO</div>{r}'); return n
n = picker(c, 221.6, 226.2, 224.3); c.j(f'tl.to("#op{n}_1",{{borderColor:"#F2784B",backgroundColor:"rgba(242,120,75,.22)",scale:1.03,duration:.25,ease:"back.out(2)"}},{c.L(224.4)});'); cursor(c, 223.2, ((1180, 700), (1560, 390)), 224.35, 225.2); c.big(224.35, 226.1, "Opus 5.5", x=90, y=290, size=150, kind="slam", align="left", sound="hit")
c.iris(226.3, 229.4, "eye", 1.5, grade=GR, sound="iris"); c.big(226.9, 229.2, "treinar o olhar", y=170, size=180, kind="rise", cls="serif", sound="whoosh")
c.chip(230.1, 232.0, "use o melhor modelo", 120, 280, "ac")
c.vcard(232.0, 235.0, 90, 360, 420, 260, "money", 1, "se couber no bolso", grade=GR, sound="cash")
n = picker(c, 232.6, 240.6, 0); c.j(f'tl.to("#op{n}_0",{{borderColor:"#FFC46B",backgroundColor:"rgba(255,196,107,.20)",scale:1.03,duration:.25,ease:"back.out(2)"}},{c.L(232.9)});tl.to("#op{n}_0",{{borderColor:"rgba(255,255,255,.07)",backgroundColor:"rgba(255,255,255,.04)",scale:1,duration:.2}},{c.L(237.4)});tl.to("#op{n}_1",{{borderColor:"#F2784B",backgroundColor:"rgba(242,120,75,.22)",scale:1.03,duration:.25,ease:"back.out(2)"}},{c.L(237.6)});'); sfx(232.9, "click"); sfx(237.6, "click")
c.chip(235.2, 238.5, "plano Pro → Opus 5.5", 120, 250)
# esforço
def effort(c, t0, t1, seq, x=90, y=150):
    L = ["Baixo", "Médio", "Alto", "Extra"]; n = c.n; tk = "".join(f'<div class="abs" id="ef{n}_{k}" style="left:{44 + k * 132}px;top:168px;width:110px;text-align:center;font-size:31px;font-weight:800;color:#8B8177">{a}</div>' for k, a in enumerate(L))
    c.card(t0, t1, x, y, 600, 250, f'<div class="lbl" style="padding:30px 34px">ESFORÇO</div><div class="abs" style="left:98px;top:126px;width:400px;height:12px;border-radius:6px;background:rgba(255,255,255,.14)"></div><div class="abs" id="ek{n}" style="left:80px;top:110px;width:44px;height:44px;border-radius:50%;background:var(--ac);box-shadow:0 0 30px rgba(242,120,75,.8)"></div>{tk}', layer="top")
    for t, k in seq: c.j(f'tl.to("#ek{n}",{{x:{k * 132},duration:.45,ease:"back.out(1.6)"}},{c.L(t)});tl.to("#ef{n}_{k}",{{color:"#FFC46B",scale:1.2,duration:.25}},{c.L(t) + .2});'); [c.j(f'tl.to("#ef{n}_{q}",{{color:"#8B8177",scale:1,duration:.2}},{c.L(t) + .15});') for q in range(4) if q != k]; sfx(t, "fader"); sfx(t + .36, "click")
effort(c, 238.7, 243.2, [(239.6, 2)], 90, 340)
c.iris(243.4, 247.2, "minimal", 2.0, grade="eq=contrast=1.1:gamma=.85", sound="iris"); c.big(243.7, 247.0, "minimalista", y=130, size=170, kind="rise", sound="whoosh"); c.chip(245.5, 246.95, "poucas camadas → Alto", 690, 330, "ac")
c.iris(247.3, 251.9, "traffic", 2.0, grade="eq=contrast=1.25:saturation=1.1", sound="rush", speed=1.6); c.big(249.0, 251.6, "muito densa", y=130, size=210, kind="slam", sound="hit")
effort(c, 252.1, 258.6, [(252.5, 2), (256.0, 3)], 90, 200); c.big(256.5, 258.5, "Extra", x=1390, y=290, size=170, kind="slam", align="left", sound="boom_s"); c.pulse(256.5, 1.8, None)
for k, (x, n_, ms, t) in enumerate(((80, "referência", 2.6, 259.0), (1320, "resultado", 4.5, 260.9))): c.vcard(t, 264.2, x, 220, 520, 330, "own_ancora", ms, n_)
c.chip(262.3, 264.2, "= fidedigno", 1450, 590, "ac", sound="ok")

# ============================================================ 8 · BANCO
c = ch(9, 264.7, 303.0, 8, "8 · Monte o banco de mídia")
c.stepcard(265.6, 8, "Monte o seu banco", 1.4)
for k, (x, y, t, n, col) in enumerate(((120, 150, 268.9, "visual", "#F2784B"), (1480, 150, 270.2, "referências", "#FFC46B"), (120, 450, 271.3, "sons", "#7FD8A4"))): folder(c, t, 273.6, x, y, 250, n, t + .2, col)
c.card(274.2, 280.3, 90, 200, 520, 360, '<div style="padding:40px 44px"><div class="lbl">NA DESCRIÇÃO</div><div style="font-size:56px;font-weight:860;letter-spacing:-.04em;line-height:1.06;margin-top:14px">meu arquivo com<br><span class="k">todos os efeitos sonoros</span></div></div>')
tiles = "".join(f'<div class="abs sx" style="left:{24 + (k % 3) * 178}px;top:{70 + (k // 3) * 122}px;width:164px;height:108px;border-radius:18px;background:rgba(255,255,255,.06);padding:14px 16px"><div style="font-size:23px;font-weight:780">{n}</div><svg viewBox="0 0 120 30" style="width:130px;margin-top:8px"><path d="M2 15' + "".join(f"L{6 + q * 6} {15 - (q * 7 % 13)}L{9 + q * 6} {15 + (q * 5 % 13)}" for q in range(18)) + '" fill="none" stroke="#F2784B" stroke-width="2.4"/></svg></div>' for k, n in enumerate(("whoosh", "impacto", "chuva", "porta", "coração", "clique", "riser", "vento", "fogo")))
c.card(277.6, 283.3, 1290, 130, 570, 470, f'<div class="lbl" style="padding:24px 28px">BANCO DE SONS</div>{tiles}'); c.j(f'tl.fromTo(".sx",{{scale:.4,opacity:0}},{{scale:1,opacity:1,duration:.35,stagger:.1,ease:"back.out(1.8)",immediateRender:true}},{c.L(278.0)});')
for k in range(9): sfx(278.0 + k * .1, "tap")
c.iris(283.2, 286.9, "reel", 6, grade=GR, sound="tape"); c.big(283.6, 286.7, "ambientação", y=200, size=210, kind="rise", cls="serif", sound="whoosh")
c.win(289.0, 292.9, 60, 140, 560, 500, "yt-dlp/yt-dlp", "yt-dlp.png", iw=1150, top=60, scroll=70); c.win(291.2, 295.0, 1300, 140, 560, 500, "mikf/gallery-dl", "gallery-dl.png", iw=1150, top=60, scroll=70)
c.chip(290.0, 292.8, "baixa vídeos", 190, 665, "ac"); c.chip(291.95, 294.9, "baixa imagens", 1440, 665, "ac")
MED = [("neural", 1), ("citynight", 1), ("Y_robo_move", 1), ("domino", 2), ("burst", 1), ("server", 1), ("code", 1), ("hdd", 1)]
c.iris(295.2, 302.9, None, sound="iris")
for k, (cl, ms) in enumerate(MED):
    x, y = 110 + (k % 4) * 435, 70 + (k // 4) * 270; t = 295.6 + k * .36; i = c.id("m"); c.html["top"].append(f'<div class="card" id="{i}" style="left:{x}px;top:{y}px;width:400px;height:235px"><div class="cv">{c.vid(cl, t, 302.6, ms, w=480, grade=GR)}</div></div>'); c.j(f'N.born("#{i}",{c.L(t)},{{until:{c.L(302.3)}}});N.swallow("#{i}",{c.L(301.75 + k * .07)});'); sfx(t, "card")
c.big(299.6, 301.7, "direto na sua edição", y=610, size=74, kind="rise", sound="whoosh"); sfx(301.9, "swallow")

# ============================================================ 8b · PROMPT E FONTES
c = ch(10, 303.0, 346.6, 8, "8 · Peça do jeito certo")
c.term(303.2, 315.0, 60, 150, 640, 440, "você → claude", [(304.35, "use <span class='y'>Pixabay</span>,", .5), (305.1, "<span class='y'>Pexels</span>, etc.", .6), (306.2, "por meio de <span class='k'>yt-dlp</span>", .9), (307.9, "e <span class='k'>gallery-dl</span> para baixar", .9), (309.6, "áudios, vídeos e fotos", .9), (311.2, "e compor a minha edição", .9), (312.9, "como achar melhor.", .9)])
c.vcard(309.6, 311.4, 1330, 130, 480, 270, "faders", 8, "áudios", grade=GR); c.vcard(310.0, 313.2, 1330, 420, 480, 270, "citynight", 2, "vídeos", grade=GR)
c.chip(313.2, 315.0, "copie esse prompt", 1400, 300, "ac")
c.card(316.3, 319.1, 80, 200, 460, 320, '<div style="padding:42px"><div class="lbl">VOCÊ ENTRA COM</div><div style="font-size:64px;font-weight:860;letter-spacing:-.04em;line-height:1.08;margin-top:16px">vídeo bruto<br><span class="k">ou narração</span></div></div>')
c.iris(318.9, 321.5, "Y_robo_move", .6, grade="eq=contrast=1.15:gamma=.85:saturation=.8", sound="iris"); c.big(319.3, 321.35, "ele edita", y=150, size=220, kind="slam", sound="servo")
c.sides(321.75, 323.8, "eu treinei", "o meu", 100, 330, sound="whoosh", kind="rise")
for k, (x, t, n, col) in enumerate(((110, 323.9, "Pexels", "#3FD0A8"), (110, 325.3, "Pixabay", "#7FD8A4"), (1400, 327.4, "Artlist", "#FFC46B"))): c.card(t, 331.0 if k < 2 else 333.8, x, 170 + (k % 2) * 230, 420, 190, f'<div style="padding:34px 40px"><div class="lbl">{"GRÁTIS" if k < 2 else "COM LOGIN"}</div><div style="font-size:72px;font-weight:870;letter-spacing:-.045em;color:{col}">{n}</div></div>', sound="slot")
c.card(328.6, 333.8, 1400, 400, 420, 160, '<div style="padding:28px 36px"><div style="font-size:30px;font-weight:750">logar na sua conta</div><div style="height:16px;border-radius:9px;background:rgba(255,255,255,.12);margin-top:22px;overflow:hidden"><div id="pb2" style="height:100%;background:#FFC46B;transform-origin:0 50%;transform:scaleX(0)"></div></div></div>'); c.j(f'tl.fromTo("#pb2",{{scaleX:0}},{{scaleX:1,duration:2,ease:"power1.inOut",immediateRender:false}},{c.L(329.8)});')
c.iris(333.9, 336.0, "faders", 12, grade=GR, sound="fader"); c.big(334.2, 335.85, "efeitos sonoros", y=180, size=170, kind="rise", sound="whoosh")
for k, (x, t, n) in enumerate(((150, 338.4, "Seedance"), (1290, 340.6, "Higgsfield"))): c.card(t, 343.6, x, 250, 480, 220, f'<div style="padding:40px 46px"><div class="lbl">VÍDEO POR IA</div><div style="font-size:82px;font-weight:870;letter-spacing:-.045em" class="{("k", "y")[k]}">{n}</div></div>', sound="slot")
c.iris(343.5, 346.5, "Y_charge_robo", 1.0, sound="iris_big"); c.big(343.9, 346.3, "efeitos visuais", y=180, size=190, kind="slam", sound="boom_s"); caption_src(c, 343.8, 346.3, "Ilustração: Charge · Blender Studio · CC BY")

# ============================================================ FECHO
c = ch(11, 346.6, 378.0, 9, "Uma skill quase autônoma")
c.iris(346.9, 352.0, None, sound="iris")
NODES = [(150, "bruto", "📁"), (560, "skill", "✦"), (970, "edição", "▶"), (1380, "vídeo", "✓")]
for k, (x, n, g) in enumerate(NODES):
    t = 348.0 + k * .85; i = c.id("n"); c.html["top"].append(f'<div class="card" id="{i}" style="left:{x}px;top:220px;width:350px;height:270px"><div style="text-align:center;padding:40px 0"><div style="font-size:92px;line-height:1.1" class="{"k" if k == 1 else "okc" if k == 3 else ""}">{g if k else "▣"}</div><div style="font-size:52px;font-weight:860;letter-spacing:-.04em;margin-top:14px">{n}</div></div></div>'); c.j(f'N.born("#{i}",{c.L(t)},{{until:{c.L(351.9)}}});N.swallow("#{i}",{c.L(351.5)});N.pulse({c.L(t)},.8);'); sfx(t, "slot", k)
c.iris(352.1, 355.0, "robot", 2.0, grade=GR, sound="servo"); c.big(352.2, 354.8, "quase autônomo", y=170, size=180, kind="slam", sound="hit")
folder(c, 355.2, 359.6, 170, 200, 300, "bruto", 355.4); c.card(356.8, 359.6, 1330, 190, 470, 360, f'<div style="padding:36px 42px"><div class="lbl">ELA USA</div><div id="d0" style="display:flex;gap:16px;align-items:center;font-size:38px;font-weight:800;margin-top:22px">{CHK}suas skills</div><div id="d1" style="display:flex;gap:16px;align-items:center;font-size:38px;font-weight:800;margin-top:20px">{CHK}seu banco</div><div id="d2" style="display:flex;gap:16px;align-items:center;font-size:38px;font-weight:800;margin-top:20px">{CHK}seu estilo</div></div>')
for k, t in enumerate((357.3, 357.9, 358.5)): c.j(f'tl.fromTo("#d{k}",{{x:-50,opacity:0}},{{x:0,opacity:1,duration:.35,ease:"expo.out",immediateRender:true}},{c.L(t)});'); sfx(t, "tap")
c.card(360.2, 371.0, 80, 140, 560, 500, f'<div style="padding:38px 44px"><div class="lbl">NA DESCRIÇÃO</div>' + "".join(f'<div id="e{k}" style="display:flex;gap:18px;align-items:center;font-size:41px;font-weight:820;letter-spacing:-.03em;margin-top:{30 if k == 0 else 24}px">{CHK}{n}</div>' for k, n in enumerate(("todas as skills", "banco de efeitos", "a minha skill", "já treinada"))) + '</div>')
for k, t in enumerate((361.3, 363.4, 365.7, 367.4)): c.j(f'tl.fromTo("#e{k}",{{x:-50,opacity:0}},{{x:0,opacity:1,duration:.35,ease:"expo.out",immediateRender:true}},{c.L(t)});'); sfx(t, "tap")
c.vcard(367.2, 370.9, 1330, 190, 500, 340, "cinema", 3, "treinada com referências", grade=GR)
c.sides(372.9, 374.9, "edita", "por você", 130, 330, sound="whoosh", kind="rise")
c.card(375.0, 377.9, 1300, 220, 520, 300, '<div style="padding:42px 46px"><div class="lbl">E MAIS</div><div style="font-size:60px;font-weight:860;letter-spacing:-.04em;line-height:1.06;margin-top:14px">melhora a skill<br>que <span class="k">você já tem</span></div></div>')
c.pulse(376.3, 1)

c = ch(12, 378.0, END, 9, "A parte difícil é o treino")
c.iris(378.1, 386.9, None, sound="iris")
for k, (y, n, w, col, t) in enumerate(((190, "treinar a skill", 1260, "#F2784B", 378.5), (420, "editar o vídeo", 330, "#FFC46B", 381.2))):
    i = c.id("z"); c.html["top"].append(f'<div class="abs" id="{i}l" style="left:330px;top:{y}px;font-size:50px;font-weight:850;letter-spacing:-.035em;opacity:0">{n}</div><div class="abs" id="{i}" style="left:330px;top:{y + 76}px;width:{w}px;height:92px;border-radius:26px;background:{col};transform-origin:0 50%;transform:scaleX(0)"></div>'); c.j(f'tl.to("#{i}l",{{opacity:1,duration:.25}},{c.L(t)});tl.fromTo("#{i}",{{scaleX:0}},{{scaleX:1,duration:{2.0 if k == 0 else .5},ease:"power2.out",immediateRender:false}},{c.L(t) + .1});tl.to(["#{i}","#{i}l"],{{opacity:0,duration:.2}},{c.L(386.5)});'); sfx(t, "grow_s" if k == 0 else "pop")
c.chip(383.5, 386.4, "a referência já foi digerida", 720, 518, "", sound="pop")
c.iris(387.0, 390.6, "pocketwatch", 3, grade=GR, sound="clock"); c.big(388.0, 390.4, "o que demora: treinar", y=120, size=110, kind="rise", sound="whoosh")
c.vcard(391.0, 394.2, 90, 200, 500, 340, "hdd", 8, "deixa trabalhar", grade=GR)
c.iris(394.3, 399.2, "neural", 1.0, sound="iris"); c.big(395.4, 399.0, "entender cada vídeo", y=140, size=130, kind="rise", sound="whoosh")
c.iris(399.8, 403.2, "eye", .4, grade=GR, sound="iris_big"); c.big(401.0, 403.05, "sua identidade", y=200, size=200, kind="slam", cls="serif", sound="hit")
# chamada
HEART = '<svg viewBox="0 0 64 64" style="width:110px"><path d="M6 30h12v28H6zM22 58V30l10-22c6 0 8 5 7 10l-2 8h15c5 0 8 4 7 9l-4 17c-1 4-4 6-8 6z" fill="#fff"/></svg>'
i = c.id("lk"); c.html["top"].append(f'<div class="card" id="{i}" style="left:150px;top:230px;width:330px;height:300px"><div style="text-align:center;padding-top:60px"><div id="lkh">{HEART}</div><div style="font-size:50px;font-weight:850;margin-top:20px">like</div></div></div>'); c.j(f'N.born("#{i}",{c.L(404.6)},{{until:{c.L(409)}}});N.swallow("#{i}",{c.L(409.2)});tl.to("#lkh",{{scale:1.35,rotation:-14,duration:.12,yoyo:true,repeat:1}},{c.L(405.4)});tl.set("#{i}",{{background:"#F2784B"}},{c.L(405.42)});'); sfx(404.6, "born"); sfx(405.4, "click"); c.pulse(405.42, 1.2, None)
c.card(405.7, 411.4, 1270, 220, 570, 320, '<div style="padding:36px 42px"><div class="lbl">COMENTÁRIOS</div><div style="margin-top:26px;border-radius:22px;background:rgba(255,255,255,.07);padding:28px 30px;font-size:36px;font-weight:700"><span class="tl" id="cm">minha referência é…</span></div><div style="font-size:30px;color:var(--mut);margin-top:26px">conta a sua aqui</div></div>'); c.j(f'N.type("#cm",{c.L(406.5)},1.2,19);'); sfx(406.5, "type", 1.2)
c.sides(411.7, 414.2, "o próximo", "é o seu", 140, 330, "serif", sound="whoosh", kind="rise")
c.j(f'tl.to("#cam",{{scale:1.16,duration:2.2,ease:"power2.in"}},{c.L(414.2)});tl.to("#vig",{{backgroundColor:"rgba(0,0,0,1)",duration:.9,ease:"power2.in"}},{c.L(415.4)});tl.to(["#steps","#scrim"],{{opacity:0,duration:.5}},{c.L(415.2)});tl.to("#orb .g",{{scale:2.6,opacity:1,duration:.5,ease:"power2.out"}},{c.L(415.7)});tl.to("#orb",{{scale:0,duration:.35,ease:"power4.in"}},{c.L(416.25)});')
sfx(415.6, "final")

# ---------- nada fica parado: apoios nos vãos
X = {c.i: c for c in CH}
X[3].chip(65.0, 66.8, "cada uma, uma peça", 1400, 330); X[3].vcard(88.8, 91.3, 1330, 210, 500, 340, "timeline", 4.0, "a modelagem deste vídeo", grade=GR); X[3].pulse(67.4, .8)
X[4].pulse(118.6, .8); X[5].chip(131.1, 132.5, "peça ajustes", 1430, 330, "ac")
X[6].pulse(174.2, .8); X[7].pulse(199.4, .8); X[7].pulse(200.7, 1)
X[8].chip(219.2, 221.4, "no Claude Code", 1400, 330, "ac"); X[8].pulse(236.6, .8); X[8].pulse(254.4, .8)
X[9].sides(287.0, 288.8, "vincule", "à skill", 140, 330, sound="whoosh", kind="rise"); X[9].pulse(281.4, .8)
X[10].vcard(331.2, 333.8, 80, 210, 500, 340, "citynight", 3.0, "baixa e escolhe sozinho", grade=GR); X[10].sides(336.2, 338.1, "e dá pra", "ir além", 130, 330, sound="whoosh", kind="rise")
X[11].vcard(361.8, 366.6, 1330, 190, 500, 340, "code", 3.0, "skills prontas", grade=GR); X[11].pulse(369.4, .8); X[11].chip(371.2, 372.7, "e vai ajudar em dois pontos", 110, 330)
X[12].pulse(397.4, .9); X[12].pulse(403.5, 1); X[12].chip(408.3, 411.3, "fez sentido?", 1340, 570); X[12].chip(409.9, 411.3, "faltou algo?", 1590, 570, "ac"); X[12].pulse(414.4, 1); X[12].pulse(415.0, 1.2)

if __name__ == "__main__":
    ROOT = os.path.join(W, "hf"); os.makedirs(ROOT, exist_ok=True); env = envelope(); only = set(map(int, sys.argv[1].split(","))) if len(sys.argv) > 1 else None
    for c in CH:
        if only is None or c.i in only: c.build(ROOT, env); print("c%02d %.1f s, %d vídeos, %d blocos js" % (c.i, c.t1 - c.t0, len(c.vids), len(c.js)), flush=True)
    json.dump(sorted(SFX), open(os.path.join(W, "sfx_out.json"), "w")); print(len(SFX), "sfx")
