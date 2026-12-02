"""Plano de câmera virtual (zoom/reframe) a partir da transcrição: punch-in, slow zoom-in e reset.

Lê <work>/transcript.json (faster-whisper, com palavras) ou um SRT (--srt), <work>/keep_raw.json (cortes) e
<work>/plan.json (cenas que cobrem o rosto, keywords bold, capítulos). Escreve:
  <work>/camera.json      eventos que o pipeline aplica no render (tempos no vídeo CRU, como o resto do plano)
  <work>/camera_plan.md   tabela legível para revisar ANTES de renderizar (tempo no vídeo final, tipo, escala, motivo)

uso: python plan_camera.py --work W [--srt legendas.srt] [--min-gap 3] [--max-static 12] [--punch-spacing 9]
     [--scales 1.15,1.22] [--slow-to 1.08] [--dry]

Regras (references/camera.md):
- punch-in = degrau SECO de escala (câmera B) no início de uma frase de impacto, virada de ideia ou ênfase;
- slow zoom-in = 1.0 -> 1.06/1.08 em 4–8 s, com ease-in-out, nas explicações longas sem ênfase marcada;
- reset = volta a 1.0 depois do clímax da frase: seco se cair num corte, suave (ease-out) no meio da fala;
- >= --min-gap s entre quaisquer dois eventos visíveis; nunca mais de --max-static s parado em 1.0 no rosto;
- punches espaçados por >= --punch-spacing s (o usuário reprovou edição "dinâmica demais").
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json, save_json

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True); ap.add_argument("--srt", default="")
ap.add_argument("--min-gap", type=float, default=3.0); ap.add_argument("--max-static", type=float, default=12.0)
ap.add_argument("--punch-spacing", type=float, default=9.0); ap.add_argument("--scales", default="1.15,1.22")
ap.add_argument("--slow-to", type=float, default=1.08); ap.add_argument("--threshold", type=float, default=3.0)
ap.add_argument("--dry", action="store_true")
a = ap.parse_args()
S = a.work
SC_LO, SC_HI = [float(x) for x in a.scales.split(",")]
META = load_json(os.path.join(S, "meta.json")); PLAN = load_json(os.path.join(S, "plan.json"), {})
if "eyes" not in META and "eyes" not in PLAN:   # âncora do zoom: linha dos olhos real (YuNet), não o centro da cabeça
    import subprocess
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "detect_eyes.py"), "--work", S], check=False)
    META = load_json(os.path.join(S, "meta.json"))
SRC_FPS = float(META["fps"]); FPS = SRC_FPS / 2 if SRC_FPS > 40 else SRC_FPS

# ---------------------------------------------------------------- palavras (transcript.json ou SRT)
def srt_words(path):
    txt = open(path, encoding="utf-8-sig").read(); out = []
    def ts(x):
        h, m, s = x.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
    for blk in re.split(r"\n\s*\n", txt.strip()):
        ln = [l for l in blk.splitlines() if l.strip()]
        tl = next((l for l in ln if "-->" in l), None)
        if not tl: continue
        t0, t1 = [ts(x.strip().split()[0]) for x in tl.split("-->")]
        words = " ".join(ln[ln.index(tl) + 1:]).split()
        tot = sum(len(w) for w in words) or 1; t = t0
        for w in words:   # distribui o tempo da legenda pelas palavras, proporcional ao tamanho
            d = (t1 - t0) * len(w) / tot; out.append({"w": w, "s": t, "e": t + d}); t += d
    return out
if a.srt: WORDS = srt_words(a.srt)
else: WORDS = [w for s in load_json(os.path.join(S, "transcript.json")) for w in s["words"]]
if not WORDS: raise SystemExit("sem palavras na transcrição")

# ---------------------------------------------------------------- linha do tempo (mesma lógica do pipeline)
KEEP = []
for x0, x1 in load_json(os.path.join(S, "keep_raw.json")):
    f0, f1 = int(round(x0 * FPS)), int(round(x1 * FPS))
    if f1 - f0 >= 2: KEEP.append((f0 / FPS, f1 / FPS))
BREAKS = sorted((round(s["src"][0] * FPS) / FPS, float(s["break"])) for s in PLAN.get("scenes", []) if s.get("kind") == "chapter" and s.get("break"))
def mt(src):
    o = 0.0; bi = 0
    for x0, x1 in KEEP:
        while bi < len(BREAKS) and BREAKS[bi][0] <= x0 + 1e-6: o += BREAKS[bi][1]; bi += 1
        if src < x0: return o
        if src < x1: return o + (src - x0)
        o += x1 - x0
    return o
def kept(src): return any(x0 <= src < x1 for x0, x1 in KEEP)
CUTS = [x0 for (x0, _), (_, pb) in zip(KEEP[1:], KEEP[:-1]) if x0 - pb >= 0.6]   # cortes reais (pausa removida)

# trechos em que o rosto NÃO aparece (B-roll, telas, capítulos, stingers) -> câmera invisível ali
COVER = []
for s in PLAN.get("scenes", []):
    if s["kind"] in ("broll", "full", "split", "chapter", "stinger"):
        x0, x1 = s["src"]
        if s["kind"] == "chapter": x1 = max(x1, x0 + 0.05)
        COVER.append((mt(x0) - 0.25, mt(x1) + 0.25))
COVER.sort()
VID_END = mt(KEEP[-1][1] + 1)
def covered(t): return any(c0 <= t < c1 for c0, c1 in COVER)
def next_cover(t): return min([c0 for c0, _ in COVER if c0 > t] + [VID_END])
VISIBLE = []; t = 0.0
for c0, c1 in COVER + [(VID_END, VID_END)]:
    if c0 > t + 0.5: VISIBLE.append((t, c0))
    t = max(t, c1)

# ---------------------------------------------------------------- pontuação de ênfase
def norm(w): return re.sub(r"[^\wà-ú$%]", "", w.lower())
EMPH = set("""nunca sempre jamais absurdo absurda absurdos absurdas bizarro bizarra bizarros inevitável inevitavelmente garanto
garantia esquece esqueça limitado limitada limitados maior maiores ninguém acabou acabar acaba problema verdade importante
importantíssimo cuidado atenção simplesmente literalmente exatamente zero impossível obrigatório urgente segredo erro errado
real realidade bolha estourar insano insana surreal gigante enorme absurdamente totalmente completamente nada tudo""".split())
PIVOT = set("""porém mas então agora primeiro segundo terceiro inclusive enfim resumindo portanto contudo entretanto""".split())
PIVOT2 = {("só", "que"), ("ou", "seja"), ("além", "disso"), ("por", "isso"), ("no", "final"), ("o", "ponto")}
NUM = re.compile(r"\d|r\$|%|^(mil|milhões|bilhões|bilhão|milhão|horas|anos|dólares|reais)$")
BOLD = [s["src"][0] for s in PLAN.get("scenes", []) if s.get("kind") == "keyword" and s.get("style") == "bold"]
BOLD += [s["text"]["t"] for s in PLAN.get("scenes", []) if s.get("kind") == "broll" and isinstance(s.get("text"), dict) and s["text"].get("style") == "bold" and s["text"].get("t")]

cands = []
for i, w in enumerate(WORDS):
    if not kept(w["s"] + 0.02): continue
    tout = mt(w["s"])
    if covered(tout): continue
    nw = norm(w["w"]); prev = WORDS[i - 1] if i else None
    pause = w["s"] - prev["e"] if prev else 9
    sent_start = prev is None or prev["w"].strip()[-1:] in ".?!" or pause >= 0.5
    sc = 0.0; why = []
    if pause >= 0.6: sc += 2; why.append(f"pausa {pause:.1f}s")
    elif pause >= 0.35: sc += 1; why.append("respiro")
    if sent_start: sc += 1; why.append("início de frase")
    if nw in PIVOT or (i + 1 < len(WORDS) and (nw, norm(WORDS[i + 1]["w"])) in PIVOT2):
        sc += 1.5; why.append(f"virada '{w['w'].strip()}'")
    look = WORDS[i:i + 4]   # a ênfase pode vir nas palavras logo depois do início da frase
    emph = [x["w"].strip(" ,.") for x in look if norm(x["w"]) in EMPH]
    if emph: sc += 1.5; why.append(f"ênfase '{emph[0]}'")
    nums = [x["w"].strip(" ,.") for x in look if NUM.search(norm(x["w"]))]
    if nums: sc += 1; why.append(f"número '{nums[0]}'")
    end_q = next((x for x in WORDS[i:i + 12] if x["w"].strip()[-1:] in ".?!"), None)
    if sent_start and end_q is not None and end_q["w"].strip().endswith("?"): sc += 1; why.append("pergunta")
    if any(abs(b - w["s"]) <= 0.5 for b in BOLD): sc += 3; why.append("keyword bold")
    # punch exatamente num corte real é a técnica clássica para esconder o jump cut (a troca de enquadramento justifica o pulo)
    if any(abs(c - w["s"]) <= 0.3 for c in CUTS): sc += 1.5; why.append("corte real (esconde o jump cut)")
    if sc >= a.threshold: cands.append(dict(i=i, src=w["s"], t=tout, score=sc, why=", ".join(why)))

def phrase_end(i):
    for j in range(i, min(len(WORDS), i + 40)):
        nxt = WORDS[j + 1] if j + 1 < len(WORDS) else None
        if WORDS[j]["w"].strip()[-1:] in ".?!" or (nxt and nxt["s"] - WORDS[j]["e"] >= 0.35) or nxt is None:
            if j - i >= 2: return WORDS[j]["e"] + 0.12
    return WORDS[min(len(WORDS) - 1, i + 10)]["e"]

# ---------------------------------------------------------------- punch-ins (gulosos por pontuação, respeitando cadência)
EV = []   # {type, t(out), src, ...}
def free(t0, t1):
    for e in EV:
        if e.get("hidden"): continue
        if e["type"] == "punch" and abs(e["t"] - t0) < a.punch_spacing: return False
        for et in (e["t"], e.get("t_reset", e["t"])):
            if t0 - a.min_gap < et < t1 + a.min_gap: return False
    return True
last_hi = False
for c in sorted(cands, key=lambda c: (-c["score"], c["t"])):
    t0 = c["t"]; end_src = phrase_end(c["i"]); t1 = mt(end_src)
    t1 = min(max(t1, t0 + a.min_gap), t0 + 6.5)
    nc = next_cover(t0); hidden_reset = nc < t1
    if hidden_reset: t1 = nc
    if t1 - t0 < 1.5 or not free(t0, t1 if not hidden_reset else t0 + 0.1): continue
    EV.append(dict(type="punch", t=t0, src=c["src"], score=c["score"], why=c["why"], t_reset=t1, reset_hidden=hidden_reset))
EV.sort(key=lambda e: e["t"])
for k, e in enumerate(EV):   # escalas: 1.22 nos picos, 1.15 no resto; nunca dois 1.22 seguidos (exceto pico absoluto)
    hi = e["score"] >= 5 or (e["score"] >= 4.5 and not (k and EV[k - 1]["scale"] == SC_HI))
    e["scale"] = SC_HI if hi else SC_LO

def src_of(tout):   # inverso aproximado de mt (para gravar no tempo do cru)
    lo, hi = 0.0, KEEP[-1][1] + 1
    for _ in range(40):
        mid = (lo + hi) / 2
        if mt(mid) < tout: lo = mid
        else: hi = mid
    return round(hi, 3)

events = []
for e in EV:
    events.append(dict(type="punch", t=round(e["src"], 3), scale=e["scale"], reason=e["why"]))
    cut_at_reset = any(abs(mt(c) - e["t_reset"]) <= 0.25 for c in CUTS)
    events.append(dict(type="reset", t=src_of(e["t_reset"]), mode="cut" if (e["reset_hidden"] or cut_at_reset) else "smooth",
                       hidden=bool(e["reset_hidden"]), reason="fim do clímax" if not e["reset_hidden"] else "B-roll cobre o rosto"))

# ---------------------------------------------------------------- slow zoom-in nos trechos longos sem ênfase
def timeline():
    out = []
    for ev in events: out.append((mt(ev["t"]), ev))
    return sorted(out, key=lambda x: x[0])
for _ in range(50):
    added = False
    tl = timeline()
    for v0, v1 in VISIBLE:
        inside = [(t, ev) for t, ev in tl if v0 - 0.01 <= t <= v1 + 0.01 and not ev.get("hidden")]
        marks = [v0] + [t for t, _ in inside] + [v1]
        for g0, g1 in zip(marks, marks[1:]):
            if g1 - g0 <= min(a.max_static, 8.5): continue   # trecho parado curto: deixa respirar
            # só começa a mover se o trecho estiver em 1.0 (sem punch/slow ativo)
            prior = [ev for t, ev in tl if t <= g0 + 0.01]
            if prior and prior[-1]["type"] in ("punch", "slow"): continue
            st = g0 + (a.min_gap if g0 > v0 else 0.6)
            d = min(8.0, g1 - st - (a.min_gap + 0.8 if g1 < v1 else 0.3))
            if d < 4.0: continue
            to = a.slow_to if d >= 6 else round(1 + (a.slow_to - 1) * 0.75, 3)
            events.append(dict(type="slow", t=src_of(st), to=to, dur=round(d, 2), reason=f"explicação longa ({g1 - g0:.0f}s sem movimento)"))
            hold_end = st + d + 0.8
            if g1 >= v1 - 0.01:   # o B-roll seguinte cobre o rosto: reset invisível no corte
                events.append(dict(type="reset", t=src_of(v1), mode="cut", hidden=True, reason="B-roll cobre o rosto"))
            else:
                events.append(dict(type="reset", t=src_of(min(hold_end, g1 - a.min_gap)), mode="smooth", reason="alívio depois do slow zoom"))
            added = True; break
        if added: break
    if not added: break

events.sort(key=lambda e: e["t"])
cam = {"version": 1, "rules": {"min_gap": a.min_gap, "max_static": a.max_static, "punch_spacing": a.punch_spacing,
                                "scales": [SC_LO, SC_HI], "slow_to": a.slow_to}, "events": events}
def fmt(t): return f"{int(t // 60)}:{t % 60:04.1f}"
L = ["# Plano de câmera", "", f"{sum(e['type'] == 'punch' for e in events)} punch-ins, {sum(e['type'] == 'slow' for e in events)} slow zooms, "
     f"{sum(e['type'] == 'reset' for e in events)} resets. Tempos no vídeo final.", "",
     "| tempo | tipo | escala | motivo |", "|---|---|---|---|"]
for e in events:
    if e["type"] == "punch": sc = f"1.00 → {e['scale']:.2f} (seco)"
    elif e["type"] == "slow": sc = f"→ {e['to']:.2f} em {e['dur']:.1f}s (ease-in-out)"
    else: sc = "→ 1.00 " + ("(seco, invisível)" if e.get("hidden") else ("(seco)" if e["mode"] == "cut" else "(ease-out 0,6 s)"))
    L.append(f"| {fmt(mt(e['t']))} | {e['type']} | {sc} | {e.get('reason', '')} |")
print(L[2])
if not a.dry:
    save_json(os.path.join(S, "camera.json"), cam)
    open(os.path.join(S, "camera_plan.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("->", os.path.join(S, "camera.json"), "|", os.path.join(S, "camera_plan.md"))
