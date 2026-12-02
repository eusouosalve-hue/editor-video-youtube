"""Motor de edição guiado por <work>/plan.json (ver references/plan_schema.md).

uso:
  python pipeline.py info     --work W            # resumo + checagens do plano (rode sempre após editar o plano)
  python pipeline.py aroll    --work W            # cortes + cor -> W/aroll.mp4  (~0,7x tempo real)
  python pipeline.py audio    --work W            # voz tratada + trilha + SFX -> W/mix.wav
  python pipeline.py preview  --work W --times 5,40.5,61   # frames de prévia em W/preview/
  python pipeline.py render   --work W --out "<final.mp4>"  # composição final (~2-3x tempo real)
  python pipeline.py chapters --work W            # capítulos com tempos do vídeo final
  python pipeline.py credits  --work W --out "<CREDITOS.md>"
"""
import argparse, json, os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, load_json, save_json, run, read_wav, write_wav, hex2rgb

ap = argparse.ArgumentParser()
ap.add_argument("mode")
ap.add_argument("--work", required=True)
ap.add_argument("--out")
ap.add_argument("--times")
args = ap.parse_args()
MODE, S = args.mode, args.work
C = cfg(); FF = C["ffmpeg"]; A = C["assets"]
META = load_json(os.path.join(S, "meta.json"))
PLAN = load_json(os.path.join(S, "plan.json"), {})
SRC = META["src_used"]
SRC_FPS = float(META["fps"])
FPS = SRC_FPS / 2 if SRC_FPS > 40 else SRC_FPS
W, H = 1920, 1080

# ---------------------------------------------------------------- timeline (frame-exato)
KEEP = []
for a, b in load_json(os.path.join(S, "keep_raw.json")):
    fa, fb = int(round(a * FPS)), int(round(b * FPS))   # grade do fps de saída (divide o de origem)
    if fb - fa >= 2: KEEP.append((fa / FPS, fb / FPS))
# pausas de respiro (cenas "chapter" com "break": segundos) -> a fala para, a música sobe, o cartão aparece
BREAKS = sorted((round(s["src"][0] * FPS) / FPS, round(float(s["break"]) * FPS) / FPS)
                for s in PLAN.get("scenes", []) if s.get("kind") == "chapter" and s.get("break"))
BREAKS = sorted(BREAKS + [(round(float(p_[0]) * FPS) / FPS, round(float(p_[1]) * FPS) / FPS) for p_ in PLAN.get("pauses", [])])   # "pauses": [[t, s]] = respiro sem cartao (a musica sobe)
for bt, _ in BREAKS:   # divide o segmento que contém a pausa
    for i, (a, b) in enumerate(KEEP):
        if a < bt < b and bt - a >= 2 / FPS and b - bt >= 2 / FPS:
            KEEP[i:i + 1] = [(a, bt), (bt, b)]; break
if float(PLAN.get("tail", 0)) > 0: BREAKS.append((1e9, round(float(PLAN["tail"]) * FPS) / FPS))   # "tail": segundos de respiro depois da última palavra
TL = []   # itens (a, b, g): g == 0 -> trecho do vídeo cru [a, b); g > 0 -> pausa de g segundos no ponto a
bi = 0
for a, b in KEEP:
    while bi < len(BREAKS) and BREAKS[bi][0] <= a + 1e-6:
        TL.append((a, a, BREAKS[bi][1])); bi += 1
    TL.append((a, b, 0.0))
while bi < len(BREAKS): TL.append((KEEP[-1][1], KEEP[-1][1], BREAKS[bi][1])); bi += 1
OFFS = []; acc = 0.0
for a, b, g in TL:
    OFFS.append(acc); acc += (b - a) + g
VID_DUR = acc
END = PLAN.get("end_card", {"title": "Valeu!", "subtitle": ""})
END_CARD = 3.4 if END else 0.0
TOTAL = VID_DUR + END_CARD

def mt(src):
    for (a, b, g), o in zip(TL, OFFS):
        if g:
            if src < a: return o
            continue
        if src < a: return o
        if src < b: return o + (src - a)
    return VID_DUR

def gap_span(src):
    """(início, fim) no vídeo final da pausa criada no ponto src."""
    s = round(src * FPS) / FPS
    for (a, b, g), o in zip(TL, OFFS):
        if g and a >= s - 1e-6:
            return (o, o + g) if a - s <= 1.5 else None   # só a pausa criada naquele ponto
    return None

def seg_index(t):
    lo, hi = 0, len(OFFS) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if OFFS[mid] <= t: lo = mid
        else: hi = mid - 1
    return lo

def item_dur(i):
    a, b, g = TL[i]; return (b - a) + g

def fmt(t):
    t = int(t); return f"{t // 60}:{t % 60:02d}" if t < 3600 else f"{t // 3600}:{(t % 3600) // 60:02d}:{t % 60:02d}"

# ---------------------------------------------------------------- palavras / legendas
TR = load_json(os.path.join(S, "transcript.json"), [])
RAW_WORDS = [w for s in TR for w in s["words"]]
FIX = PLAN.get("fixes", {})
def clean_words():
    out = []; i = 0
    while i < len(RAW_WORDS):
        w = RAW_WORDS[i]; txt = w["w"].strip()
        if txt == "R" and i + 1 < len(RAW_WORDS) and RAW_WORDS[i + 1]["w"].strip().startswith("$"):
            nxt = RAW_WORDS[i + 1]; m = re.match(r"\$?(\d+)(.*)", nxt["w"].strip())
            if m:
                out.append({"w": "R$ " + f"{int(m.group(1)):,}".replace(",", ".") + m.group(2), "s": w["s"], "e": nxt["e"]})
                i += 2; continue
        out.append({"w": FIX.get(txt, txt), "s": w["s"], "e": w["e"]}); i += 1
    return out
WORDS = clean_words()
KEY = [tuple(k) for k in PLAN.get("key_captions", [])]
CAP_ALL = PLAN.get("captions") == "all"

def key_of(t):
    if CAP_ALL: return 0
    for i, (a, b) in enumerate(KEY):
        if a - 0.05 <= t <= b: return i
    return None

def caption_chunks():
    chunks = []; cur = []; last_k = None
    def flush():
        if cur: chunks.append(list(cur)); cur.clear()
    for w in WORDS:
        k = key_of(w["s"])
        if k is None: flush(); last_k = None; continue
        if k != last_k: flush(); last_k = k
        os_, oe = mt(w["s"]), mt(w["e"])
        if oe - os_ < 0.05: oe = os_ + 0.12
        ww = {"w": w["w"], "s": os_, "e": oe}
        if cur:
            text_len = len(" ".join(x["w"] for x in cur)) + 1 + len(ww["w"])
            gap = ww["s"] - cur[-1]["e"]; ln = len(" ".join(x["w"] for x in cur))
            if text_len > 44 or gap > 0.55 or cur[-1]["w"][-1] in ".?!" or (cur[-1]["w"][-1] == "," and ln >= 22):
                flush()
        cur.append(ww)
    flush()
    merged = []
    for c in chunks:
        txt = " ".join(x["w"] for x in c)
        if merged and len(c) == 1 and len(txt) <= 5:
            prev = merged[-1]
            if len(" ".join(x["w"] for x in prev)) + 1 + len(txt) <= 44 and c[0]["s"] - prev[-1]["e"] < 0.7:
                prev.extend(c); continue
        merged.append(c)
    res = []
    for i, c in enumerate(merged):
        st = c[0]["s"] - 0.06; en = max(c[-1]["e"] + 0.30, st + 0.6)
        if i + 1 < len(merged): en = min(en, merged[i + 1][0]["s"] - 0.06)
        res.append({"words": c, "s": st, "e": en})
    return res

# ---------------------------------------------------------------- cenas (plano -> formato interno)
def conv(sc):
    d = dict(sc); d["src"] = tuple(sc["src"])
    if "rows" in sc:
        rows = []
        for r in sc["rows"]:
            typ = r.get("type", "num")
            if typ in ("kv", "kvaccent"): extra = r.get("value", "")
            else: extra = (r["tag"]["t"], r["tag"]["text"]) if r.get("tag") else None
            rows.append((typ, r["t"], r["text"], extra))
        d["rows"] = rows
    if "vs" in sc: d["vs"] = [(x["t"], x.get("small", ""), x["big"]) for x in sc["vs"]]
    if "checklist" in sc: d["checklist"] = [(x["text"], x.get("t")) for x in sc["checklist"]]
    if "stat" in sc: d["stat"] = (sc["stat"]["t"], sc["stat"]["big"], sc["stat"]["label"])
    if "chips" in sc: d["chips"] = [(x["t"], x["text"], bool(x.get("accent"))) for x in sc["chips"]]
    if "steps" in sc: d["steps"] = [(x["t"], x.get("num", f"{i + 1:02d}"), x["text"]) for i, x in enumerate(sc["steps"])]
    if "footer" in sc: d["footer"] = (sc["footer"]["t"], sc["footer"]["text"])
    if "items" in sc: d["items"] = [(x["t"], x["text"]) for x in sc["items"]]
    d["src_pos"] = d.get("pos", "c"); d.setdefault("pos", "tl"); d.setdefault("label", ""); d.setdefault("title", "")
    return d
SCENES = []
for s in PLAN.get("scenes", []):
    SCENES.append(conv(s))
    # texto embutido num B-roll / capítulo vira uma cena "keyword" sobreposta
    if s["kind"] == "broll" and s.get("text"):
        tx = s["text"]; a0, b0 = s["src"]
        SCENES.append(conv({"kind": "keyword", "src": [tx.get("t", a0 + 0.4), tx.get("until", b0 - 0.1)],
                            "text": tx["text"], "style": tx.get("style", "serif"), "pos": tx.get("pos", "c" if tx.get("style") == "kinetic" else "bl"),
                            "sub": tx.get("sub", ""), "sfx": tx.get("sfx"), **({k: v for k, v in tx.items() if k not in ("t", "until", "text", "style", "pos", "sub", "sfx", "src", "kind")} if tx.get("style") == "kinetic" else {})}))
for sc in SCENES:
    sc["t_in"], sc["t_out"] = mt(sc["src"][0]), mt(sc["src"][1])
    if sc["kind"] == "chapter" and sc.get("break"):
        gs = gap_span(sc["src"][0])
        if gs: sc["t_in"], sc["t_out"] = gs[0] - 0.15, gs[1] + float(sc.get("extra", 0.0))
SCENES.sort(key=lambda s: s["t_in"])
BIG_KINDS = ("split", "full", "chapter", "broll", "stinger", "text", "ui")   # text/ui: references/acabamento_caro.md

# ---------------------------------------------------------------- montagem limpa (feedback 2026-11-18)
# 1) B-roll entra/sai no intervalo entre palavras (nunca no meio de uma palavra);
# 2) sem "pedacinho" de rosto: se sobra menos de MIN_AROLL s de fala entre um B-roll e a próxima tela grande,
#    o B-roll se estende até ela (ou a tela seguinte começa antes).
MIN_AROLL = float(PLAN.get("min_aroll", 1.6))
if PLAN.get("broll_snap", True):
    _ws = [mt(w["s"]) for w in WORDS]; _we = [mt(w["e"]) for w in WORDS]
    def _snap(t, pts, lim=0.6):
        best = min(pts, key=lambda p: abs(p - t), default=t)
        return best if abs(best - t) <= lim else t
    for sc in SCENES:
        if sc["kind"] != "broll": continue
        # entrada: logo antes do início de uma palavra; saída: logo depois do fim de uma palavra
        a_ = _snap(sc["t_in"], [s - 0.06 for s in _ws]); b_ = _snap(sc["t_out"], [e + 0.08 for e in _we])
        if b_ - a_ >= 1.2: sc["t_in"], sc["t_out"] = a_, b_
    _big = [s for s in SCENES if s["kind"] in ("split", "full", "chapter", "broll", "text", "ui")]
    for cur, nxt in zip(_big, _big[1:]):
        gap = nxt["t_in"] - cur["t_out"]
        if 0 < gap < MIN_AROLL:
            if cur["kind"] == "broll": cur["t_out"] = nxt["t_in"]
            elif nxt["kind"] == "broll": nxt["t_in"] = cur["t_out"]
        elif gap < 0 and cur["kind"] == "broll" and nxt["kind"] in ("broll", "text", "ui"):
            cur["t_out"] = nxt["t_in"]   # sobreposição vira corte/crossfade limpo
        elif gap < 0 and cur["kind"] in ("text", "ui") and nxt["kind"] == "broll" and nxt["t_out"] - cur["t_out"] > 0.8:
            nxt["t_in"] = cur["t_out"]
    SCENES.sort(key=lambda s: s["t_in"])
_num = 0
for sc in SCENES:
    if sc["kind"] in ("split", "full"): _num += 1; sc["num"] = _num
N_MAIN = max(_num, 1)

# ---------------------------------------------------------------- B-roll x trocas de plano (PySceneDetect)
# Trailers e gameplays têm cortes internos. Se um corte cai nos primeiros 0,5 s (ou nos últimos 0,4 s) do trecho usado,
# aparece um "flash" de outro plano: o clip_start é deslocado para logo depois/antes do corte. "scene_guard": false desliga.
def _shot_cuts(clip):
    p = next((q for q in (clip, os.path.join(S, clip), os.path.join(A, clip)) if os.path.exists(q)), None)
    if p is None: return None
    cache = p + ".cuts.json"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(p): return load_json(cache)
    try:
        from scenedetect import detect, ContentDetector
        sl = detect(p, ContentDetector(threshold=27.0, min_scene_len=8), show_progress=False)
        cuts = [round(s[0].get_seconds(), 3) for s in sl[1:]]
        dur = float(subprocess.run([C["ffprobe"], "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                                   capture_output=True, text=True).stdout.strip() or 0)
    except Exception as ex:
        print("scene_guard indisponível:", ex); return None
    d = {"cuts": cuts, "dur": dur}; save_json(cache, d); return d
SCENE_FIX = []
if PLAN.get("scene_guard", True):
    for sc in SCENES:
        if sc["kind"] != "broll" or not sc.get("clip"): continue
        info_ = _shot_cuts(sc["clip"])
        if not info_ or not info_["cuts"]: continue
        sp = float(sc.get("speed", 1.0)); cs = float(sc.get("clip_start", 0.0))
        L = (sc["t_out"] - sc["t_in"] + 0.5) * sp; dur = info_["dur"]
        def bad(c0): return [c for c in info_["cuts"] if c0 < c < c0 + 0.5 or c0 + L - 0.4 < c < c0 + L]
        if not bad(cs): continue
        opts = [cs] + [c + 0.04 for c in info_["cuts"]] + [c - L - 0.04 for c in info_["cuts"]]
        opts = [o for o in opts if 0 <= o <= max(0.0, dur - L)]
        good = sorted((o for o in opts if not bad(o)), key=lambda o: abs(o - cs))
        if good:
            SCENE_FIX.append((sc["clip"], cs, good[0])); sc["clip_start"] = good[0]
        else:   # clipe curto demais para escapar do corte: avisa (troque o trecho ou encurte a cena)
            SCENE_FIX.append((sc["clip"], cs, None))

# ---------------------------------------------------------------- câmera virtual (references/camera.md)
# Eventos de plan_camera.py (W/camera.json ou plan["camera"]["events"]); tempos no cru. "camera": "off" volta ao modo antigo.
def _ease_out_cubic(p): p = min(1.0, max(0.0, p)); return 1 - (1 - p) ** 3
def _ease_io_cubic(p): p = min(1.0, max(0.0, p)); return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2
CAM = None
if PLAN.get("camera") != "off":
    _cj = PLAN.get("camera") if isinstance(PLAN.get("camera"), dict) else load_json(os.path.join(S, "camera.json"), None)
    if _cj and _cj.get("events"):
        CAM = []; _cur = 1.0
        for _e in sorted(_cj["events"], key=lambda e: e["t"]):
            e = dict(_e); e["T"] = mt(e["t"]); e["s0"] = _cur
            if e["type"] == "punch": _cur = float(e["scale"])
            elif e["type"] == "slow": _cur = float(e["to"])
            elif e["type"] == "reset": _cur = 1.0
            CAM.append(e)
RESET_SMOOTH = float(PLAN.get("reset_smooth", 0.6))
def cam_scale(t):
    """Escala da câmera no tempo de saída t. Punch = degrau seco; slow = ease-in-out cúbico; reset = seco ou ease-out."""
    e = None
    for x in CAM:
        if x["T"] <= t + 1e-6: e = x
        else: break
    if e is None: return 1.0
    if e["type"] == "punch": return float(e["scale"])
    if e["type"] == "slow":
        return e["s0"] + (float(e["to"]) - e["s0"]) * _ease_io_cubic((t - e["T"]) / max(0.1, float(e["dur"])))
    if e.get("mode", "smooth") == "cut": return 1.0
    return 1.0 + (e["s0"] - 1.0) * (1 - _ease_out_cubic((t - e["T"]) / RESET_SMOOTH))
_F = PLAN.get("face", META.get("face", [960, 520]))
EYES = tuple(PLAN.get("eyes", META.get("eyes", [_F[0], max(300, _F[1] - 90)])))   # linha dos olhos (âncora do zoom)

# mapa de SFX por função. "cinematic" (padrão no tema escuro) = whooshes/hits graves de sound design;
# "ui" = pops e cliques de interface (visual claro/minimalista)
SFX_STYLE = PLAN.get("sfx_style", "cinematic" if PLAN.get("theme") in ("dark", "vice") else "ui")
SFX = {"ui": dict(full_in=("sfx_whoosh_motion.mp3", -13), full_out=("sfx_whoosh_swipe.mp3", -17), split_in=("sfx_quick_whoosh.mp3", -14),
                  split_out=("sfx_simple_whoosh.mp3", -18), row=("sfx_popup_open.mp3", -17), tag=("sfx_bubble_pop.mp3", -19),
                  card=("sfx_popup_open.mp3", -16), chip=("sfx_bubble_pop.mp3", -17), footer=("sfx_bubble_pop.mp3", -20),
                  serif=("sfx_reveal.mp3", -20), mono=("sfx_type.mp3", -21), bold=("sfx_hit.mp3", -16),
                  chap_hit=("sfx_riser_hit.mp3", -15), chap_out=("sfx_chapter_out.mp3", -20), broll=("sfx_whoosh_fast.mp3", -21),
                  cut=("sfx_reveal.mp3", -25), end=("sfx_whoosh_motion.mp3", -15)),
       "cinematic": dict(full_in=("sfx_whoosh_fast.mp3", -15), full_out=("sfx_whoosh_slow.mp3", -20), split_in=("sfx_whoosh_cine.mp3", -16),
                  split_out=("sfx_whoosh_slow.mp3", -21), row=("sfx_element.mp3", -19), tag=("sfx_element.mp3", -22),
                  card=("sfx_element.mp3", -17), chip=("sfx_element.mp3", -20), footer=("sfx_element.mp3", -23),
                  serif=("sfx_reveal.mp3", -21), mono=("sfx_type.mp3", -23), bold=("sfx_hit.mp3", -15),
                  chap_hit=("sfx_riser_hit.mp3", -14), chap_out=("sfx_chapter_out.mp3", -20), broll=("sfx_whoosh_fast.mp3", -22),
                  cut=("sfx_reveal.mp3", -26), end=("sfx_chapter_out.mp3", -16))}[SFX_STYLE]
for _k, _v in PLAN.get("sfx_map", {}).items(): SFX[_k] = tuple(_v)

def _norm(x): return re.sub(r"[^0-9a-z]+", "", x.lower().translate(str.maketrans("áàâãéêíóôõúüç", "aaaaeeiooouuc")))
def kin_times(text, t0, t1):
    """Tempo (no vídeo final) em que cada palavra do texto é falada; None se o texto não bate com a fala (entra no ritmo padrão)."""
    ws = [_norm(x) for x in text.replace("*", "").split()]; sp = [(_norm(w["w"]), mt(w["s"])) for w in WORDS if t0 - 0.6 <= mt(w["s"]) <= t1 + 0.1]
    out = []; j = 0
    for w in ws:
        hit = next((k for k in range(j, min(len(sp), j + 5)) if sp[k][0] == w or (len(w) > 3 and sp[k][0][:4] == w[:4])), None)
        if hit is None: out.append(None)
        else: out.append(sp[hit][1]); j = hit + 1
    if not ws or sum(v is not None for v in out) < 0.6 * len(ws): return None
    out = [max(t0, v) if v is not None else None for v in out]; ks = [i for i, v in enumerate(out) if v is not None]
    for i, v in enumerate(out):
        if v is None:
            a = max([k for k in ks if k < i], default=None); b = min([k for k in ks if k > i], default=None)
            out[i] = max(t0, out[b] - 0.12 * (b - i)) if a is None else out[a] + 0.18 * (i - a) if b is None else out[a] + (out[b] - out[a]) * (i - a) / (b - a)
    return out

def sfx_events():
    ev = []
    for n_ in PLAN.get("news_pops", []): ev.append((mt(n_["t"]), *SFX.get("msg", ("sfx_notify.mp3", -15)), "onset"))
    for sc in SCENES:
        lead = 0.5 if sc["kind"] == "split" else 0.3
        def T(st, sc=sc, lead=lead): return max(mt(st), sc["t_in"] + lead)
        if sc["kind"] == "full":
            ev.append((sc["t_in"] + 0.16, *SFX["full_in"], "peak"))
            ev.append((sc["t_out"] + 0.16, *SFX["full_out"], "peak"))
        elif sc["kind"] == "split":
            ev.append((sc["t_in"] + 0.25, *SFX["split_in"], "peak"))
            ev.append((sc["t_out"] + 0.25, *SFX["split_out"], "peak"))
        for r in sc.get("rows", []):
            ev.append((T(r[1]), *SFX["row"], "onset"))
            if r[0] == "num" and r[3]: ev.append((T(r[3][0]), *SFX["tag"], "onset"))
        for it in sc.get("vs", []) + sc.get("steps", []):
            ev.append((T(it[0]), *SFX["card"], "onset"))
        if sc["kind"] != "chip":
            for it in sc.get("chips", []): ev.append((T(it[0]), *SFX["chip"], "onset"))
        for _, t in sc.get("checklist", []):
            if t: ev.append((T(t), "sfx_click.mp3", -16, "onset"))
        if "stat" in sc: ev.append((T(sc["stat"][0]), *SFX["card"], "onset"))
        if "footer" in sc: ev.append((T(sc["footer"][0]), *SFX["footer"], "onset"))
        if sc["kind"] == "chip":
            one = len(sc["items"]) == 1
            for t, _ in sc["items"]:
                ev.append((max(mt(t), sc["t_in"]), "sfx_notify.mp3" if one else "sfx_bubble_pop.mp3", -19 if one else -17, "onset"))
        if sc["kind"] == "chapter":
            ev.append(((sc["t_in"] + float(sc.get("title_at", 0.5 * (sc["t_out"] - sc["t_in"]))) if sc.get("style") == "object" else sc["t_in"] + 0.5), *SFX["chap_hit"], "peak"))        # o "hit" cai quando o título aparece
            ev.append((sc["t_out"] + 0.2, *SFX["chap_out"], "peak"))
        if sc["kind"] == "text" or (sc["kind"] == "keyword" and sc.get("style") == "kinetic"):
            for ln in (sc.get("lines") or [sc]):
                an = ln.get("anim", "type"); t_ = sc["t_in"] if (ln is sc or ln.get("t") is None) else mt(ln["t"])
                if sc.get("overlap") or sc.get("sfx") is not None or ln.get("sfx") is not None: continue
                if an == "swap":
                    for tw in (kin_times(ln.get("text", ""), t_, sc["t_out"]) or [t_]): ev.append((tw, *SFX.get("kin_swap", (SFX["bold"][0], SFX["bold"][1] - 3)), "onset"))
                else: ev.append((t_, *SFX.get("kin_" + an, {"type": SFX["mono"], "slam": SFX["card"], "lens": SFX["full_in"], "drop": SFX["tag"], "pop": ("sfx_bubble_pop.mp3", -19)}.get(an, SFX["serif"])), "peak" if an == "lens" else "onset"))
        if sc["kind"] == "broll" and sc.get("fx") in ("iris", "zoom", "vdrop"): ev.append((sc["t_in"], *SFX.get(sc["fx"], SFX["full_in"]), "peak"))
        if sc["kind"] == "broll" and sc.get("card"): ev.append((sc["t_in"], *SFX.get("card_in", SFX["tag"]), "onset"))
        if sc["kind"] == "sub":
            D_ = sc["t_out"] - sc["t_in"]; ev.append((sc["t_in"] + 0.30, *SFX.get("sub_in", SFX["serif"]), "onset")); ev.append((sc["t_in"] + float(sc.get("click", .36)) * D_, *SFX.get("ui_click", ("sfx_bubble_pop.mp3", -13)), "onset")); ev.append((sc["t_in"] + float(sc.get("bell", .62)) * D_, *SFX.get("ui_click", ("sfx_bubble_pop.mp3", -13)), "onset"))
            if SFX.get("bell"): ev.append((sc["t_in"] + float(sc.get("bell", .62)) * D_ + 0.04, *SFX["bell"], "onset"))
        if sc["kind"] == "spot": ev.append((sc["t_in"], *SFX.get("spot", SFX["serif"]), "peak"))
        if sc["kind"] == "ui":
            for m_ in [m for m in sc.get("msgs", []) if sc["t_in"] - .05 <= mt(m["t"]) < sc["t_out"]]: ev.append((mt(m_["t"]), *SFX.get("ui_bubble", ("sfx_bubble_pop.mp3", -16)), "onset"))
            for l_ in [l for l in sc.get("lines", []) if sc["t_in"] - .05 <= mt(l["t"]) < sc["t_out"]]: ev.append((mt(l_["t"]), *SFX.get("ui_type", SFX["mono"]), "onset"))
            if sc.get("click") is not None: ev.append((mt(sc["click"]), *SFX.get("ui_click", ("sfx_bubble_pop.mp3", -13)), "onset"))
            if sc.get("type") in ("button", "subscribe"): ev.append((sc["t_in"], *SFX.get("ui_in", SFX["tag"]), "onset"))
        if sc["kind"] == "keyword" and sc.get("sfx") is None and sc.get("style") != "kinetic":
            st = sc.get("style", "serif")
            nm, g = SFX.get(st, SFX["serif"])
            ev.append((sc["t_in"] + (0.25 if st == "serif" else 0.0), nm, g, "peak" if st == "serif" else "onset"))
        if sc["kind"] == "broll" and sc.get("whoosh"):
            ev.append((sc["t_in"], *SFX["broll"], "peak"))
        if sc["kind"] == "broll" and sc.get("fx") in ("flash", "glitch"):
            ev.append((sc["t_in"], *SFX.get(sc["fx"], SFX["bold"]), "onset"))
        if sc["kind"] == "broll" and sc.get("fx") == "whip":   # whip pan = whoosh rápido no meio do movimento
            ev.append((sc["t_in"], *SFX.get("whip", SFX["full_in"]), "peak"))
        if sc["kind"] == "stinger":
            if sc.get("style", "wasted") == "wasted": ev.append((sc["t_in"], *SFX.get("wasted", ("sfx_sub_boom.mp3", -11)), "onset"))
            else: ev.append((sc["t_in"] + 0.3, *SFX.get("passed", SFX["chap_hit"]), "peak"))
        if sc["kind"] == "stars":
            for t, _k in sc.get("lit", []): ev.append((max(mt(t), sc["t_in"]), *SFX.get("star", SFX["card"]), "onset"))
        if sc["kind"] == "phone":
            for it in sc.get("msgs", []): ev.append((max(mt(it["t"]), sc["t_in"] + 0.4), *SFX.get("msg", ("sfx_notify.mp3", -17)), "onset"))
        for item in sc.get("sfx") or []:   # [arquivo, ganho_dB, "onset"|"peak", deslocamento_s]
            ev.append((sc["t_in"] + (item[3] if len(item) > 3 else 0), item[0], item[1], item[2] if len(item) > 2 else "onset"))
    if PLAN.get("cut_swooshes", True):
        busy = [(sc["t_in"] - 0.4, sc["t_out"] + 0.8) for sc in SCENES if sc["kind"] in BIG_KINDS]
        last = -10; k = 0
        for t in OFFS[1:]:
            if any(a <= t <= b for a, b in busy) or t - last < 3.0 or any(abs(t - e[0]) < 0.6 for e in ev): continue
            ev.append((t + 0.02, *SFX["cut"], "peak"))
            last = t; k += 1
    if END_CARD: ev.append((VID_DUR, *SFX["end"], "peak"))
    return ev

def measure(p):
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", p, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return json.loads(r.stderr[r.stderr.rfind("{"):r.stderr.rfind("}") + 1])

def decode(p, out, af=None, ch=2):
    cmd = [FF, "-v", "error", "-y", "-i", p, "-vn", "-ac", str(ch), "-ar", "48000"]
    if af: cmd += ["-af", af]
    run(cmd + ["-c:a", "pcm_s16le", out])

def resolve(p):
    for base in ("", S, A):
        q = os.path.join(base, p) if base else p
        if os.path.exists(q): return q
    raise SystemExit(f"arquivo não encontrado: {p}")

# ================================================================= info
if MODE == "info":
    print(f"vídeo final {fmt(VID_DUR)} ({VID_DUR:.1f}s) + card final {END_CARD}s | {len(KEEP)} segmentos | fps saída {FPS}")
    prev = None
    for sc in SCENES:
        dur = sc["t_out"] - sc["t_in"]
        desc = sc.get("label") or sc.get("title") or sc.get("text") or sc.get("clip") or sc.get("items")
        if sc["kind"] == "broll": desc = f"{os.path.basename(sc.get('clip', '?'))} {sc.get('move', '')}"
        print(f"  {sc['kind']:7s} {fmt(sc['t_in'])}-{fmt(sc['t_out'])} ({dur:4.1f}s) {desc}")
        if dur < {"broll": 1.2, "keyword": 0.5 if sc.get("style") == "kinetic" else 1.2, "chapter": 2.0, "stinger": 1.5, "stars": 2.0, "text": 0.6, "ui": 1.2, "spot": 1.0, "sub": 3.0, "tone": 1.0}.get(sc["kind"], 3): print("    ! cena curta demais")
        if sc["kind"] == "broll" and not os.path.exists(os.path.join(S, sc.get("clip", ""))) and not os.path.exists(sc.get("clip", "")):
            print("    ! clipe não encontrado")
        if sc["kind"] in BIG_KINDS and sc["kind"] != "stinger":
            if prev and sc["t_in"] < prev["t_out"] - 0.05:
                print("    ! sobrepõe a cena grande anterior")
            elif prev and not {"broll", "text", "ui"} & {prev["kind"], sc["kind"]} and sc["t_in"] < prev["t_out"] + 0.6:
                print("    ! encosta na tela anterior (deixe ~0,6 s de rosto entre duas telas)")
            elif prev and 0.05 < sc["t_in"] - prev["t_out"] < MIN_AROLL:
                print(f"    ! só {sc['t_in'] - prev['t_out']:.1f}s de rosto entre telas (picotado)")
            prev = sc
    ch = caption_chunks()
    big = [s for s in SCENES if s["kind"] in ("split", "full", "chapter", "text", "ui")]
    print(f"legendas: {len(ch)} blocos")
    for c in ch:
        clash = any(s["t_in"] - 0.3 < c["s"] < s["t_out"] - 0.1 for s in big)
        print(f"  {fmt(c['s'])} {' '.join(w['w'] for w in c['words'])}{'   ! durante tela de gráfico' if clash else ''}")
    print(f"SFX: {len(sfx_events())} eventos")
    _fx = [s for s in SCENES if s["kind"] in ("text", "ui", "spot") or s.get("style") == "kinetic" or s.get("card") or s.get("fx") in ("iris", "zoom", "vdrop")]
    if _fx:
        solid = sum(s["t_out"] - s["t_in"] for s in SCENES if s["kind"] in ("text", "ui") or s.get("card")); mn = max(VID_DUR / 60, 0.1)
        print(f"acabamento: {len(_fx)} momentos ({len(_fx) / mn:.1f}/min), {solid:.0f}s em tela sólida/card ({100 * solid / VID_DUR:.0f}%)")
        if len(_fx) / mn > float(PLAN.get("fx_per_min", 9)): print("    ! efeitos demais por minuto: pergunte 'eu preciso deste efeito?' e corte os que não explicam nada")
        if solid > 0.35 * VID_DUR: print("    ! mais de 35% em tela sólida/card: o apresentador some")
        cov_ = [(s["t_in"], s["t_out"]) for s in SCENES if s["kind"] in ("broll", "full", "text", "ui", "chapter")]
        for s in _fx:
            if s["kind"] == "keyword" and s.get("src_pos", "c") == "c" and not s.get("xy") and not any(a <= s["t_in"] + 0.2 < b for a, b in cov_):
                print(f"    ! texto cinético no centro sobre o rosto em {fmt(s['t_in'])}: use pos b/bl/l ou xy")
        hist = {}
        for s in _fx:
            k_ = s.get("anim") or (s.get("type") if s["kind"] == "ui" else None) or s.get("fx") or ("card" if s.get("card") else s["kind"]); hist[k_] = hist.get(k_, 0) + 1
        print("    " + ", ".join(f"{a}×{b}" for a, b in sorted(hist.items(), key=lambda x: -x[1])))
    for clip_, a_, b_ in SCENE_FIX:
        if b_ is None:
            print(f"    ! scene_guard: {os.path.basename(clip_)} tem troca de plano na borda do trecho e o clipe é curto demais; "
                  "baixe um trecho maior ou encurte a cena")
        else:
            print(f"  scene_guard: {os.path.basename(clip_)} clip_start {a_:.2f} -> {b_:.2f} (troca de plano na borda do trecho)")
    if CAM is None:
        print("câmera: sem camera.json (zoom automático antigo). Rode plan_camera.py para punch-in/slow/reset.")
    else:
        vis_ev = [e for e in CAM if not e.get("hidden")]
        print(f"câmera: {sum(e['type'] == 'punch' for e in CAM)} punch-ins, {sum(e['type'] == 'slow' for e in CAM)} slow zooms, "
              f"{sum(e['type'] == 'reset' for e in CAM)} resets")
        cover = [(s["t_in"], s["t_out"]) for s in SCENES if s["kind"] in ("broll", "full", "split", "chapter", "stinger", "text", "ui")]
        for e1, e2 in zip(vis_ev, vis_ev[1:]):
            if e2["T"] - e1["T"] < float(PLAN.get("cam_min_gap", 3.0)) - 0.05:
                print(f"    ! câmera: {e1['type']}→{e2['type']} em {fmt(e1['T'])} com só {e2['T'] - e1['T']:.1f}s entre eles (mín. 3 s)")
        run = 0.0; t = 0.0; MAXS = float(PLAN.get("cam_max_static", 12.0)); warned = -99
        while t < VID_DUR:
            vis = not any(a0 <= t < b0 for a0, b0 in cover)
            run = run + 0.1 if (vis and abs(cam_scale(t) - 1.0) < 1e-3) else 0.0
            if run > MAXS and t - warned > MAXS:
                print(f"    ! câmera: rosto parado em 1.0 por mais de {MAXS:.0f}s até {fmt(t)}"); warned = t
            t += 0.1

# ================================================================= aroll
if MODE == "aroll":
    sf = SRC_FPS
    expr = "+".join(f"between(n,{int(round(a * sf))},{int(round(b * sf)) - 1})" for a, b in KEEP)
    g = PLAN.get("grade", {})
    vf = (f"select='{expr}',setpts=N/({sf}*TB),fps={FPS},"
          f"eq=contrast={g.get('contrast', 1.05)}:saturation={g.get('saturation', 1.05)}:gamma={g.get('gamma', 0.98)}"
          f":brightness={g.get('brightness', 0.0)},"
          f"colorbalance=rs={g.get('rs', -0.01)}:gs={g.get('gs', 0.0)}:bs={g.get('bs', 0.01)}"
          f":rm={g.get('rm', 0.0)}:gm={g.get('gm', 0.0)}:bm={g.get('bm', 0.0)}"
          f":rh={g.get('rh', -0.015)}:gh={g.get('gh', 0.0)}:bh={g.get('bh', 0.02)},"
          + (f"curves=all='{g['curves']}'," if g.get("curves") else "") +
          f"unsharp=5:5:0.35:5:5:0.0,vignette=angle={g.get('vignette', 0.28)},format=yuv420p")
    if g.get("lut"):   # correção de cor global por LUT (grade_lut.py), sem máscara
        lut_ = (g["lut"] if os.path.isabs(g["lut"]) else os.path.join(S, g["lut"])).replace("\\", "/").replace(":", "\\:")
        vf = (f"select='{expr}',setpts=N/({sf}*TB),fps={FPS},scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp10le,"
              f"lut3d=file='{lut_}':interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,unsharp=5:5:0.25:5:5:0.0")
    open(os.path.join(S, "vf.txt"), "w").write(vf)
    _ver = re.search(r"version (?:n|N-)?(\d+)", subprocess.run([FF, "-version"], capture_output=True, text=True).stdout or "")
    _fs = "-/filter:v" if (_ver and int(_ver.group(1)) >= 7) else "-filter_script:v"   # ffmpeg 7+ removeu -filter_script
    run([FF, "-v", "error", "-stats", "-y", "-i", SRC, "-an", _fs, os.path.join(S, "vf.txt"),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-x264-params", "aq-mode=3:aq-strength=1.1", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-colorspace", "bt709", os.path.join(S, "aroll.mp4")])
    nf = subprocess.run([C["ffprobe"], "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                         "stream=nb_read_packets", "-of", "csv=p=0", os.path.join(S, "aroll.mp4")],
                        capture_output=True, text=True).stdout.strip()
    mt_ = os.path.join(S, "matte_bg.mp4")
    if os.path.exists(mt_):   # máscara do fundo com os mesmos cortes (relight.py)
        open(os.path.join(S, "vfm.txt"), "w").write(f"select='{expr}',setpts=N/({sf}*TB),fps={FPS},format=yuv420p")
        run([FF, "-v", "error", "-y", "-i", mt_, "-an", _fs, os.path.join(S, "vfm.txt"), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", os.path.join(S, "aroll_matte.mp4")])
    print(f"aroll: {nf} frames (esperado {int(round(sum(b - a for a, b in KEEP) * FPS))})")

# ================================================================= audio
if MODE == "audio":
    src_l = measure(SRC)
    pre = max(-10.0, min(20.0, -26.0 - float(src_l["input_i"])))   # leva a voz a ~-26 LUFS antes da cadeia
    # limpeza de voz: DeepFilterNet (IA, binário oficial) quando instalado; senão o afftdn do FFmpeg.
    # "denoise": "off" desliga; "denoise_db" = limite de atenuação (18 dB mantém a voz natural, 100 = máximo)
    DFN = C.get("deepfilter") or os.path.join(os.path.dirname(A), "bin", "deep-filter.exe")
    voice_in = SRC; use_df = PLAN.get("denoise", "auto") != "off" and os.path.exists(DFN)
    if use_df:
        raw48 = os.path.join(S, "voice_raw48.wav"); dfo = os.path.join(S, "_df")
        decode(SRC, raw48, None, ch=1); os.makedirs(dfo, exist_ok=True)
        r = subprocess.run([DFN, "-a", str(PLAN.get("denoise_db", 18)), "-D", "-o", dfo, raw48], capture_output=True, text=True)
        cand = os.path.join(dfo, "voice_raw48.wav")
        if r.returncode == 0 and os.path.exists(cand): voice_in = cand; print("voz: DeepFilterNet aplicado")
        else: use_df = False; print("voz: DeepFilterNet falhou, usando afftdn\n", r.stderr[-400:])
    nr = "" if use_df else "afftdn=nr=10:nf=-42,"
    voice_chain = (f"volume={pre:.1f}dB,highpass=f=80:poles=2,highpass=f=80:poles=2,{nr}"
                   + (PLAN["voice_eq"].rstrip(",") + "," if PLAN.get("voice_eq") else "equalizer=f=220:t=q:w=1.1:g=-2.5,equalizer=f=3200:t=q:w=1.0:g=2.5,highshelf=f=9000:g=1.5,") +
                   
                   "acompressor=threshold=-24dB:ratio=3.5:attack=5:release=120:makeup=2,alimiter=limit=0.95:attack=3:release=50")
    vfull = os.path.join(S, "voice_full.wav"); decode(voice_in, vfull, voice_chain, ch=1)
    x, sr = read_wav(vfull); x = x[:, 0]
    # Emendas naturais (feedback "vibe robótica"): crossfade equal-power CENTRADO em cada emenda, usando o áudio real
    # que existe além do corte (cauda do trecho anterior + cabeça do próximo). A duração total não muda (sincronia ok).
    # Microcortes (vício de vogal, < 0,6 s removidos) = 30 ms; cortes de pausa = 60 ms; pausas de capítulo = fade 40 ms.
    XF_MICRO, XF_CUT = float(PLAN.get("xf_micro", 0.030)), float(PLAN.get("xf_cut", 0.060))
    total = int(round(sum((b - a) + g for a, b, g in TL) * sr)) + 1
    out = np.zeros(total + int(sr), np.float32); pos = 0
    for i, (a, b, gp) in enumerate(TL):
        if gp: pos += int(round(gp * sr)); continue
        prev = TL[i - 1] if i else None; nxt = TL[i + 1] if i + 1 < len(TL) else None
        def xf_len(left, right):   # emenda entre dois trechos de fala
            if left is None or right is None or left[2] or right[2]: return 0.040, False
            removed = right[0] - left[1]
            return (XF_MICRO if removed < 0.6 else XF_CUT), True
        hx, h_join = xf_len(prev, (a, b, gp)); tx, t_join = xf_len((a, b, gp), nxt)
        h = int(hx * sr / 2); t = int(tx * sr / 2)
        s0, s1 = int(round(a * sr)), int(round(b * sr))
        lo, hi = max(0, s0 - h), min(len(x), s1 + t)
        seg = x[lo:hi].copy(); n = len(seg)
        hw = (s0 - lo) * 2; tw = (hi - s1) * 2
        if hw > 0:   # entrada: seno (equal-power) sobre 2h amostras centradas no início
            k = min(hw, n); seg[:k] *= np.sin(np.linspace(0, np.pi / 2, hw, dtype=np.float32))[:k] if h_join else np.linspace(0, 1, hw, dtype=np.float32)[:k]
        if tw > 0:
            k = min(tw, n); seg[-k:] *= (np.cos(np.linspace(0, np.pi / 2, tw, dtype=np.float32)) if t_join else np.linspace(1, 0, tw, dtype=np.float32))[-k:]
        w0 = pos - (s0 - lo)
        if w0 < 0: seg = seg[-w0:]; w0 = 0
        out[w0:w0 + len(seg)] += seg; pos += s1 - s0
    voice_cut = out[:total]
    # room tone: o "ar" da sala, contínuo e baixinho, para as pausas não virarem silêncio digital (o DeepFilterNet
    # zera o ruído). Vem do trecho mais silencioso do áudio ORIGINAL, em loop com crossfade. "room_tone_db": None desliga.
    rt_db = PLAN.get("room_tone_db", -10.0)
    if rt_db is not None:
        try:
            src_room = os.path.join(S, "voice_raw48.wav")
            if not os.path.exists(src_room): decode(SRC, src_room, None, ch=1)
            rx, _ = read_wav(src_room); rx = rx[:, 0] * (10 ** (pre / 20))
            win = int(1.5 * sr); hop = int(0.25 * sr)
            en = [np.sqrt(np.mean(rx[k:k + win] ** 2) + 1e-12) for k in range(0, max(1, len(rx) - win), hop)]
            k0 = int(np.argmin(en)) * hop; tone = rx[k0:k0 + win].copy()
            tone = np.convolve(tone, np.ones(3) / 3, "same")   # tira estalos
            fx = int(0.3 * sr); bed = np.zeros(len(voice_cut), np.float32); p = 0
            ramp_ = np.sin(np.linspace(0, np.pi / 2, fx, dtype=np.float32))
            while p < len(bed):
                piece = tone.copy(); piece[:fx] *= ramp_; piece[-fx:] *= ramp_[::-1]
                L_ = min(len(piece), len(bed) - p); bed[p:p + L_] += piece[:L_]; p += len(piece) - fx
            voice_cut = voice_cut + bed * (10 ** (float(rt_db) / 20))
        except Exception as ex:
            print("room tone ignorado:", ex)
    vc = os.path.join(S, "voice_cut.wav"); write_wav(vc, voice_cut, sr)
    m = measure(vc); vn = os.path.join(S, "voice_norm.wav")
    decode(vc, vn, ("loudnorm=I=-16:TP=-1.5:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
                    "measured_thresh={input_thresh}:offset={target_offset}:linear=true").format(**m), ch=1)
    voice, _ = read_wav(vn); voice = voice[:, 0]
    n_total = int(TOTAL * sr)
    mix = np.zeros((n_total, 2), np.float32)
    L = min(len(voice), n_total); mix[:L, 0] += voice[:L]; mix[:L, 1] += voice[:L]
    SOUND = PLAN.get("sound") if PLAN.get("sound") is not None else load_json(os.path.join(S, "sound.json"), None)   # sound design (sfx_plan.py); "sound": false desliga
    SDV = None
    if SOUND:
        import sfx_design as SD
        assert sr == SD.SR, "sound design espera 48 kHz"
        SDV = SD.voice_level(mix); SDG = SD.voice_gate(mix[:, 0]); SDK = os.path.join(S, "sfx_usados"); SDU = []
    # easter egg: devolve o piado real, que a limpeza de voz apagaria (stem em tempo do vídeo cru, seguindo os mesmos cortes)
    EB_ = PLAN.get("easter_bird") or {}
    if EB_.get("stem") and os.path.exists(os.path.join(S, EB_["stem"])):
        st_, sr_b = read_wav(os.path.join(S, EB_["stem"])); st_ = st_[:, 0] * (10 ** (float(EB_.get("gain_db", -24)) / 20))
        for (a_, b_, g_), o_ in zip(TL, OFFS):
            if g_: continue
            pc_ = st_[int(a_ * sr):int(b_ * sr)]; j_ = int(o_ * sr); n_ = min(len(pc_), n_total - j_)
            if n_ > 0: mix[j_:j_ + n_, 0] += pc_[:n_]; mix[j_:j_ + n_, 1] += pc_[:n_]
        del st_; print("easter egg: piados reais devolvidos ao áudio")
    # trilha: faixas em sequência com crossfade de 6s; a última repete se faltar
    tracks = PLAN.get("music", [])
    if tracks:
        def load_track(tr):
            p = resolve(tr["file"]); wv = os.path.join(S, "_m_" + os.path.basename(p) + ".wav")
            decode(p, wv); mm = measure(wv); y, _ = read_wav(wv)
            y = y[int(tr.get("start", 0) * sr):]
            if tr.get("until"): y = y[:int((tr["until"] - tr.get("start", 0)) * sr)]
            return y * (10 ** ((-16 - float(mm["input_i"]) + float(tr.get("gain_db", 0))) / 20))
        ys = [load_track(t) for t in tracks]
        def beat_grid(y):
            """BPM e fase (s do 1º tempo forte) por autocorrelação do fluxo espectral."""
            m = y.mean(1)[: int(60 * sr)][::2]; srr = sr / 2; hop = 512; nfft = 2048
            if len(m) < nfft * 4: return 100.0, 0.0
            fr = np.lib.stride_tricks.sliding_window_view(m, nfft)[::hop] * np.hanning(nfft)
            Sg = np.log1p(np.abs(np.fft.rfft(fr, axis=1))); fl = np.maximum(0, np.diff(Sg, axis=0)).sum(1)
            fl = (fl - fl.mean()) / (fl.std() + 1e-9); fps = srr / hop
            ac = np.correlate(fl, fl, "full")[len(fl) - 1:]; bpms = np.arange(60, 181)
            sc_ = np.interp(fps * 60 / bpms, np.arange(len(ac)), ac) * np.exp(-0.5 * (np.log2(bpms / 110) / 0.9) ** 2)
            bpm = float(bpms[int(np.argmax(sc_))]); per = fps * 60 / bpm
            phases = np.arange(0, per, 0.5)
            score = [fl[np.clip((ph + per * np.arange(32)).astype(int), 0, len(fl) - 1)].sum() for ph in phases]
            return bpm, float(phases[int(np.argmax(score))] / fps)
        # posiciona cada faixa: 1ª em 0; "at" sobre uma pausa de capítulo => 1º tempo forte cai no "hit" do título;
        # "at" comum => crossfade de 6 s ali; sem "at" => encadeia na anterior
        P = [0.0]; FADE_IN = [0.8]; SYNC = [False]; HIT = [0.0]
        for k in range(1, len(tracks)):
            tr = tracks[k]; gs = gap_span(tr["at"]) if tr.get("at") is not None else None
            if gs and tr.get("beat_sync", True):
                bpm, ph = beat_grid(ys[k]); H = gs[0] + 0.35
                P.append(H - ph); FADE_IN.append(0.12); SYNC.append(True); HIT.append(H)
                print(f"trilha {k} ({os.path.basename(tr['file'])}): {bpm:.0f} BPM, 1º tempo em {ph:.2f}s -> batida no capítulo {fmt(H)}")
            elif tr.get("at") is not None:
                xf_ = float(tr.get("xf", 6.0)); P.append(mt(tr["at"]) - xf_ / 2); FADE_IN.append(xf_); SYNC.append(False); HIT.append(0.0)   # "xf": crossfade da faixa (s)
            else:
                P.append(P[-1] + len(ys[k - 1]) / sr - 6.0); FADE_IN.append(6.0); SYNC.append(False); HIT.append(0.0)
        bed = np.zeros((n_total, 2), np.float32)
        for k, y in enumerate(ys):
            start = int(P[k] * sr)
            if k + 1 < len(ys):
                nx_ = float(tracks[k + 1].get("xf", 6.0)); end = int((P[k + 1] + (1.0 if SYNC[k + 1] else nx_)) * sr); fo = int((1.2 if SYNC[k + 1] else nx_) * sr)
                if SYNC[k + 1]: end = int((HIT[k + 1] + 0.25) * sr)   # anterior sai logo depois do hit
            else:
                end = n_total; fo = int(2.6 * sr)
            need = end - start
            while len(y) < need: y = np.concatenate([y, y])     # repete se a faixa for curta
            seg = y[:need].copy()
            fi = min(len(seg), int(FADE_IN[k] * sr)); seg[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)[:, None]
            fo = min(len(seg), fo); seg[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)[:, None]
            s0 = max(0, start); seg = seg[s0 - start:]
            L = min(len(seg), n_total - s0)
            if L > 0: bed[s0:s0 + L] += seg[:L]
        t = np.arange(n_total) / sr; MB = float(PLAN.get("music_db", -17.5))
        g_db = np.full(n_total, MB, np.float32)
        g_db = np.where(t < 0.6, -9 + (MB + 9) * (t / 0.6), g_db)
        end0 = VID_DUR - 0.2
        g_db = np.where(t > end0, MB + np.clip((t - end0) / 0.8, 0, 1) * 8.5, g_db)
        for (a0, b0, gp), o in zip(TL, OFFS):   # música sobe nas pausas de respiro
            if gp:
                up = np.clip((t - (o - 0.3)) / 0.5, 0, 1) * np.clip(((o + gp + 0.2) - t) / 0.6, 0, 1)
                pb_ = [float(p_[2]) for p_ in PLAN.get("pauses", []) if len(p_) > 2 and abs(float(p_[0]) - a0) < .03]   # "pauses": [[t, s, dB]]
                g_db = g_db + up * (pb_[0] if pb_ else float(PLAN.get("break_music_boost", 8.0)))
        for sw in PLAN.get("music_swells", []):   # [ini_src, fim_src, +dB] para momentos sem fala (cold open etc.)
            o0, o1 = mt(sw[0]), mt(sw[1])
            up = np.clip((t - o0) / 0.6, 0, 1) * np.clip((o1 - t) / 0.8, 0, 1)
            g_db = g_db + up * float(sw[2])
        HUSH = [(mt(h[0]), mt(h[1]), float(h[2]) if len(h) > 2 else -38.0) for h in PLAN.get("music_hush", [])]   # silêncio antes do impacto
        for sc in SCENES:
            if sc.get("hush"):   # true = 0,45 s de silêncio antes da cena; número = duração em s; capítulo cala até o título entrar
                if sc["kind"] == "chapter": HUSH.append((sc["t_in"] - 0.1, sc["t_in"] + float(sc.get("title_at", 0.5 * (sc["t_out"] - sc["t_in"]))), -60.0))
                else: HUSH.append((sc["t_in"] - (0.45 if sc["hush"] is True else float(sc["hush"])), sc["t_in"], -38.0))
        for h0, h1, hd in HUSH:   # cai em 90 ms e volta seco (15 ms): a volta é o golpe
            g_db = g_db + np.clip((t - h0) / 0.09, 0, 1) * np.clip((h1 - t) / 0.015, 0, 1) * (-abs(hd))
        if HUSH: print(f"silêncio antes do impacto: {len(HUSH)} trechos")
        g = 10 ** (g_db / 20)
        g *= (1 - np.clip((t - (TOTAL - 2.6)) / 2.6, 0, 1)) ** 1.5; g *= np.clip(t / 0.8, 0, 1)
        mix += bed * g[:, None]
    cache = {}; evs = sfx_events()
    def sd_add(y, i0):
        if i0 < 0: y = y[-i0:]; i0 = 0
        n_ = min(len(y), n_total - i0)
        if n_ > 0: mix[i0:i0 + n_] += y[:n_]
    if SOUND:
        for am in SOUND.get("ambience", []):   # camas: entram antes da imagem e saem depois, abaixadas pela voz
            f_ = am.get("file") or (lambda r: r and r[0][1]["path"])(SD.search(am.get("tags", ""), "ambience", n=1))
            if not f_: print("ambiente sem som:", am.get("tags")); continue
            t0_, t1_ = mt(am["src"][0]) - float(am.get("lead", .35)), mt(am["src"][1]) + float(am.get("tail", .6)); t0_ = max(0.0, t0_)
            if t1_ - t0_ < 1.0: continue
            y_ = SD.bed(am, SD.keep(f_, SDK), t1_ - t0_, SDV + SD.level_of("ambience", am.get("lu")))
            if y_ is None: continue
            i_ = int(t0_ * sr); n_ = min(len(y_), n_total - i_); g_ = 10 ** (((1 - SDG[i_:i_ + n_]) * float(am.get("gap", 6.0))) / 20); y_ = y_[:n_]; y_[: len(g_)] *= g_[:, None]   # sobe nas pausas da fala
            sd_add(y_, i_); SDU.append((round(t0_, 2), "ambience", f_, am.get("why", "")))
        for fo in SOUND.get("foley", []):
            f_ = fo.get("file") or (lambda r: r and r[0][1]["path"])(SD.search(fo.get("tags", ""), fo.get("role"), fo.get("length"), fo.get("energy"), 1))
            if not f_: print("SFX sem som:", fo.get("tags")); continue
            t_ = mt(fo["t"]) + float(fo.get("off", 0)); it_ = SD.item_of(f_); sp_ = float(SDG[min(len(SDG) - 1, int((t_ + .15) * sr))]); e_ = dict(fo); lu_ = SD.level_of((it_ or {}).get("role", "foley"), fo.get("lu"))
            if sp_ > .5 and it_ and it_["mid"] > 40: e_.setdefault("carve", 4); lu_ -= 2   # som na faixa da fala: recorta e recua
            r_ = SD.shot(e_, SD.keep(f_, SDK), SDV + lu_)
            if r_: sd_add(r_[0], int(t_ * sr) - r_[1]); SDU.append((round(t_, 2), (it_ or {}).get("role", "foley"), f_, fo.get("why", "")))
        if SOUND.get("smart", True):   # transições: irmãos da biblioteca, variando e com nível por loudness; no máximo 2 sons em 0,22 s
            evs = sorted(evs, key=lambda e: e[0]); keep_ = []
            for e in evs:
                near = [k for k in keep_ if abs(k[0] - e[0]) < .22]
                if len(near) >= 2:
                    lo_ = min(near + [e], key=lambda k: k[2])
                    if lo_ is e: continue
                    keep_.remove(lo_)
                keep_.append(e)
            drop_ = len(evs) - len(keep_); evs = []; rec_ = []; cnt_ = {}; last_ = {}
            for at, name, gdb, align in keep_:
                if name in last_ and at - last_[name][0] < 1.2: v_ = last_[name][1]   # rajada (troca seca, linhas): o mesmo som, senão vira bagunça
                else: v_ = None if os.path.exists(os.path.join(S, name)) else SD.variant(name, gdb, rec_, cnt_); rec_ = rec_[-5:]
                if v_: last_[name] = (at, v_)
                if v_ is None: evs.append((at, name, gdb, align)); continue
                r_ = SD.shot({"align": align, "max": 2.4}, SD.keep(v_[0]["path"], SDK), SDV + v_[1])
                if r_: sd_add(r_[0], int(at * sr) - r_[1]); SDU.append((round(at, 2), v_[0]["role"], v_[0]["path"], "no lugar de " + name))
            print(f"sound design: voz {SDV:.1f} LUFS, {sum(u[1] == 'ambience' for u in SDU)} camas, {len(SOUND.get('foley', []))} sons de cena, {len(cnt_)} transições diferentes, {drop_} empilhados removidos")
        save_json(os.path.join(S, "sound_used.json"), SDU)
    for at, name, gdb, align in evs:
        if name not in cache:
            p = os.path.join(S, name) if os.path.exists(os.path.join(S, name)) else os.path.join(A, name)   # SFX do projeto ou do catálogo
            if not os.path.exists(p): print("SFX ausente:", name); cache[name] = None; continue
            wv = os.path.join(S, "_" + name + ".wav"); decode(p, wv)
            y, _ = read_wav(wv); y = y / (np.abs(y).max() + 1e-9); env = np.abs(y).max(1)
            on = int(np.argmax(env > 0.03)); y = y[on:]; env = env[on:]
            pk = int(np.argmax(np.convolve(env[:int(6 * sr)], np.ones(480) / 480, mode="same")))
            y = y[:int(max(1.6 * sr, pk + 0.9 * sr))].copy(); fl = min(len(y), int(0.3 * sr))   # risers: mantém até o hit
            y[-fl:] *= np.linspace(1, 0, fl, dtype=np.float32)[:, None]
            cache[name] = (y, pk)
        if cache[name] is None: continue
        y, pk = cache[name]; y = y * (10 ** (gdb / 20))
        i0 = int(at * sr) - (pk if align == "peak" else 0)
        if i0 < 0: y = y[-i0:]; i0 = 0
        Lx = min(len(y), n_total - i0)
        if Lx > 0: mix[i0:i0 + Lx] += y[:Lx]
    pre_p = os.path.join(S, "mix_pre.wav"); write_wav(pre_p, mix * 0.8, sr)
    m = measure(pre_p); gain = float(PLAN.get("target_lufs", -14)) - float(m["input_i"])
    decode(pre_p, os.path.join(S, "mix.wav"), f"volume={gain:.2f}dB,alimiter=limit=0.80:attack=2:release=60:level=disabled")   # ~-2 dBFS: folga p/ o AAC
    fm = measure(os.path.join(S, "mix.wav"))
    print(f"mix final: {fm['input_i']} LUFS, pico {fm['input_tp']} dBTP, {len(evs)} SFX")
    save_json(os.path.join(S, "sfx_events.json"), evs)

# ================================================================= chapters
if MODE == "chapters":
    chs = PLAN.get("chapters", [])
    out = []; ok = True
    for i, (st, title) in enumerate(chs):
        t = 0.0 if i == 0 else mt(st); out.append((t, title))
    for i, (t, title) in enumerate(out):
        nxt = out[i + 1][0] if i + 1 < len(out) else VID_DUR
        flag = "" if nxt - t >= 10 else "   ! menos de 10s (YouTube exige >=10s)"
        if flag: ok = False
        print(f"{fmt(t)} {title}{flag}")
    if len(out) < 3: print("! YouTube exige pelo menos 3 capítulos"); ok = False
    open(os.path.join(S, "chapters.txt"), "w", encoding="utf-8").write("\n".join(f"{fmt(t)} {ti}" for t, ti in out))
    print("OK" if ok else "CORRIJA OS CAPÍTULOS")

# ================================================================= credits
if MODE == "credits":
    cat = load_json(os.path.join(C["skill"], "assets", "catalog.json"))
    used = sorted({e[1] for e in sfx_events()})
    L = ["# Créditos — músicas, efeitos sonoros e vídeos de banco", "",
         "Músicas e efeitos: **Pixabay** (Licença de Conteúdo do Pixabay, uso gratuito inclusive comercial/YouTube).",
         "Para contestar Content ID: abra o link, clique em **Download gratuito** logado e baixe o **certificado de licença**; anexe na contestação.",
         "", "## Músicas", "", "| Faixa | Artista | Content ID | Link |", "|---|---|---|---|"]
    seen_m = set()
    for t in PLAN.get("music", []):
        if t.get("page") in seen_m: continue
        seen_m.add(t.get("page"))
        L.append(f"| {t.get('title', os.path.basename(t['file']))} | {t.get('author', '?')} | {'**Sim**' if t.get('content_id') else 'Não'} | {t.get('page', '?')} |")
    used_clips = {os.path.normpath(s.get("clip", "")) for s in SCENES if s.get("clip")} | {os.path.normpath(s["clip_a"]) for s in SCENES if s.get("clip_a")} | {os.path.normpath(c["clip"]) for s in SCENES if isinstance(s.get("card"), dict) for c in s["card"].get("clips", []) if c.get("clip")}
    vids = [m for m in load_json(os.path.join(S, "media_credits.json"), [])
            if m.get("kind", "video") == "video" and os.path.normpath(m["file"]) in used_clips]
    stock = [m for m in vids if m.get("source") != "YouTube"]
    ytv = [m for m in vids if m.get("source") == "YouTube"]
    if stock:
        L += ["", "## Vídeos de banco (B-roll)", "", "Licenças gratuitas (Pexels / Pixabay / Mixkit / Coverr / Life of Vids): uso livre em vídeos, sem atribuição obrigatória.",
              "", "| Clipe | Autor | Banco | Link |", "|---|---|---|---|"]
        for m in stock: L.append(f"| {m.get('title', m['file'])} | {m.get('author', '?')} | {m.get('source', '?')} | {m.get('page', '?')} |")
    if ytv:
        L += ["", "## Trechos do YouTube (B-roll)", "",
              "Creative Commons (CC BY) exige atribuição: **cole o bloco abaixo na descrição do vídeo**.",
              "Trechos sem CC (licença padrão) foram usados com o seu OK e podem gerar reivindicação de Content ID.",
              "", "| Arquivo | Trecho | Vídeo | Canal | Licença | Link |", "|---|---|---|---|---|---|"]
        for m in ytv:
            L.append(f"| {m['file']} | {m.get('range', '')} | {str(m.get('title', '?')).replace('|', '·')} | {m.get('author', '?')} | "
                     f"{'CC BY' if m.get('cc') else '**Não-CC**'} | {m.get('page', '?')} |")
        seen_y = {}
        for m in ytv: seen_y.setdefault(m["page"].split("&t=")[0], m)
        L += ["", "```", "Imagens de apoio:"] + [f"• \"{m.get('title')}\", de {m.get('author')} ({u}), {'licença CC BY' if m.get('cc') else 'trecho usado para comentário e crítica'}"
                                               for u, m in seen_y.items()] + ["```"]
    L += ["", "## Efeitos sonoros", "", "| Efeito | Autor | Uso | Link |", "|---|---|---|---|"]
    for s in cat["sfx"]:
        if s["file"] in used: L.append(f"| {s['title']} | {s['author']} | {s['role']} | {s['page']} |")
    for s in {(os.path.basename(u[2]), u[1]) for u in load_json(os.path.join(S, "sound_used.json"), []) or []}:
        L.append(f"| {s[0]} | biblioteca do usuário | {s[1]} | pasta sfx (licença não verificada) |")
    for s in PLAN.get("extra_sfx_credits", []):
        L.append(f"| {s['title']} | {s.get('author', '?')} | {s.get('role', '')} | {s['page']} |")
    if PLAN.get("tools_credits"):
        L += ["", "## Ferramentas de motion", ""] + [f"- {x}" for x in PLAN["tools_credits"]]
    L += ["", "## Fontes", "", f"- {cat['font']['credit']}"]
    if PLAN.get("theme") == "vice":
        L += ["- Anton (Vernon Adams) — SIL Open Font License — https://fonts.google.com/specimen/Anton",
              "- Mr Dafoe (Sudtipos) — SIL Open Font License — https://fonts.google.com/specimen/Mr+Dafoe"]
    if any(s["kind"] in ("keyword", "chapter") for s in SCENES):
        L += ["- Instrument Serif (Instrument) — SIL Open Font License — https://fonts.google.com/specimen/Instrument+Serif",
              "- JetBrains Mono (JetBrains) — SIL Open Font License — https://fonts.google.com/specimen/JetBrains+Mono"]
    open(args.out, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("créditos ->", args.out)

# ================================================================= preview / render
if MODE in ("preview", "render"):
    import cv2
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    FONT = os.path.join(A, "Inter.ttf")
    _fc = {}
    def F(size, wght=400):
        k = (size, wght)
        if k not in _fc:
            f = ImageFont.truetype(FONT, size); f.set_variation_by_axes([min(32, max(14, size)), wght]); _fc[k] = f
        return _fc[k]
    PAL = PLAN.get("palette", {})
    ACC = hex2rgb(PAL.get("accent", "#3A6604"))      # textos de destaque (escuro)
    LIME = hex2rgb(PAL.get("bright", "#83E509"))     # barra de progresso, chips de destaque, sublinhados
    GREEN = hex2rgb(PAL.get("mid", "#65B307"))       # checks, números grandes, pontos
    ACC_SOFT = hex2rgb(PAL.get("soft", "#E8F8D2"))   # fundo de tags
    INK = (20, 24, 16); MUTED = (124, 132, 118); LINE = (218, 224, 210); CARD = (255, 255, 255)
    VICE = PLAN.get("theme") == "vice"   # tema "Vice": neon de pôr do sol (rosa/laranja/violeta), estilo GTA VI
    DARK = PLAN.get("theme") in ("dark", "vice")
    if DARK:   # cards escuros (visual cinematográfico)
        INK = (240, 240, 236); MUTED = (150, 152, 146); LINE = (70, 72, 68); CARD = (30, 31, 30)
        ACC_SOFT = tuple(int(c * 0.25) for c in LIME); ACC = LIME
    if VICE:
        INK = (252, 246, 255); MUTED = (190, 172, 214); LINE = (110, 70, 150); CARD = (44, 26, 66)
        # outro universo (ex.: MIR4 carmim/dourado): palette.card / line / muted / bg = [topo, base] trocam o violeta
        if PAL.get("card"): CARD = hex2rgb(PAL["card"])
        if PAL.get("line"): LINE = hex2rgb(PAL["line"])
        if PAL.get("muted"): MUTED = hex2rgb(PAL["muted"])
    # contorno fino em todos os cards (ex.: dourado hextech no tema LoL); sem palette.card_outline = sem contorno
    CARD_OUT = hex2rgb(PAL["card_outline"]) if PAL.get("card_outline") else None
    VBG = [hex2rgb(c) for c in PAL.get("bg", ["#0E081E", "#220A30"])]
    GRAD = [hex2rgb(c) for c in PAL.get("gradient", ["#FFD24A", "#FF7A3D", "#FF2E88", "#9B30FF"])]   # topo -> base
    ON_BRIGHT = tuple(int(c * 0.25) for c in hex2rgb(PAL.get("accent", "#3A6604")))    # texto sobre chip brilhante
    def mixc(a, b, t): return np.array(a, np.float32) * (1 - t) + np.array(b, np.float32) * t

    def bg_image():
        y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
        if VICE:   # noite violeta com brilho de pôr do sol embaixo + scanlines sutis
            img = np.array(VBG[0], np.float32) * (1 - y[..., None]) + np.array(VBG[1], np.float32) * y[..., None]
            img = np.broadcast_to(img, (H, W, 3)).copy()
            xx, yy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
            g1, g2 = ([hex2rgb(c) for c in PAL["bg_glow"]] if PAL.get("bg_glow") else [GRAD[2], GRAD[1]])   # palette.bg_glow troca o brilho
            img += np.exp(-((xx * 0.75) ** 2 + ((yy - 1.05) * 1.6) ** 2) * 1.2)[..., None] * (np.array(g1, np.float32) * 0.30)
            img += np.exp(-((xx * 1.3) ** 2 + ((yy - 1.15) * 2.4) ** 2) * 1.2)[..., None] * (np.array(g2, np.float32) * 0.22)
            if PAL.get("bg_glow"):   # brilho frio no alto, à esquerda (luz "hextech")
                img += np.exp(-(((xx + 0.85) * 1.2) ** 2 + ((yy + 0.9) * 1.5) ** 2))[..., None] * (np.array(g2, np.float32) * 0.12)
            img[::4] *= 0.93
            return np.clip(img, 0, 255).astype(np.uint8)
        if DARK:
            top, bot = mixc((24, 25, 24), LIME, 0.02), mixc((10, 10, 10), LIME, 0.01)
            img = top * (1 - y[..., None]) + bot * y[..., None]; img = np.broadcast_to(img, (H, W, 3)).copy()
            xx, yy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
            img += np.exp(-((xx * 0.9) ** 2 + (yy + 0.35) ** 2) * 1.6)[..., None] * 14
            return np.clip(img, 0, 255).astype(np.uint8)
        top, bot = mixc((246, 246, 243), LIME, 0.03), mixc((233, 234, 229), LIME, 0.05)
        img = top * (1 - y[..., None]) + bot * y[..., None]
        img = np.broadcast_to(img, (H, W, 3)).copy()
        xx, yy = np.meshgrid(np.linspace(-1, 1, W), np.linspace(-1, 1, H))
        glow = np.exp(-((xx * 0.9) ** 2 + (yy + 0.35) ** 2) * 1.6)[..., None] * 6
        return np.clip(img + glow, 0, 255).astype(np.uint8)
    BG = bg_image()
    def to_np(im): return np.array(im.convert("RGBA"), dtype=np.uint8)

    def shadowed(w, h, r=22, fill=CARD, outline=None, blur=22, sh_alpha=34, dy=10):
        if outline is None: outline = CARD_OUT
        pad = blur * 2 + 6
        im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
        sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).rounded_rectangle([pad, pad + dy, pad + w, pad + h + dy], r, fill=sh_alpha)
        sh = sh.filter(ImageFilter.GaussianBlur(blur))
        sh2 = Image.new("L", im.size, 0); ImageDraw.Draw(sh2).rounded_rectangle([pad, pad + 2, pad + w, pad + h + 2], r, fill=16)
        sh2 = sh2.filter(ImageFilter.GaussianBlur(3))
        im = Image.composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im, Image.fromarray(np.maximum(np.asarray(sh), np.asarray(sh2))))
        ss = 3; card = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=tuple(fill) + (255,),
                                               outline=(tuple(outline) + (255,)) if outline else None, width=(2 * ss if outline else 0))
        im.alpha_composite(card.resize((w, h), Image.LANCZOS), (pad, pad))
        return im, pad
    def text_w(s, f): return f.getlength(s)
    def circle(d, cx, cy, r, fill=None, outline=None, width=2): d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=width)
    def ss_draw(w, h, fn, ss=3):
        im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0)); fn(ImageDraw.Draw(im), ss)
        return im.resize((w, h), Image.LANCZOS)

    class El:
        def __init__(self, img, x, y, t, dy=22, dur=0.42, alt=None, t_alt=None, dx=0, ease="out"):
            self.img = to_np(img) if not isinstance(img, np.ndarray) else img
            self.x, self.y, self.t, self.dy, self.dur = int(x), int(y), t, dy, dur
            self.alt = to_np(alt) if alt is not None and not isinstance(alt, np.ndarray) else alt
            self.t_alt = t_alt; self.dx = dx; self.ease = ease

    def blend(dst, src, x, y, a=1.0):
        if a <= 0.003: return
        h, w = src.shape[:2]
        x0, y0 = max(0, x), max(0, y); x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
        if x1 <= x0 or y1 <= y0: return
        s = src[y0 - y:y1 - y, x0 - x:x1 - x]
        al = s[..., 3:4].astype(np.float32) * (a / 255.0)
        d = dst[y0:y1, x0:x1].astype(np.float32)
        dst[y0:y1, x0:x1] = (d + (s[..., :3].astype(np.float32) - d) * al).astype(np.uint8)
    def ease_out(p): p = min(1, max(0, p)); return 1 - (1 - p) ** 3
    def ease_io(p): p = min(1, max(0, p)); return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2

    def wrap(text, f, maxw):
        words = text.split(); lines = []; cur = ""
        for w_ in words:
            t2 = (cur + " " + w_).strip()
            if text_w(t2, f) > maxw and cur: lines.append(cur); cur = w_
            else: cur = t2
        lines.append(cur); return lines
    def comp_title(text, maxw, size=58, align="left"):
        if VICE:   # títulos dos cards em Anton caixa-alta com degradê de pôr do sol
            sz = int(size * 1.3)
            while True:
                arr, pd_ = neon_text(text.replace("*", "").upper(), FT(DISPLAY, sz), "grad", stroke=5, glow=GRAD[2], glow_r=(8, 22), pad=34, shadow=140)
                if arr.shape[1] - 2 * pd_ <= maxw or sz <= 40: break
                sz -= 4
            im = Image.fromarray(rgba8(arr)).crop((pd_ - 6, pd_ - 6, arr.shape[1] - pd_ + 6, arr.shape[0] - pd_ + 6))
            if align != "left":
                c_ = Image.new("RGBA", (maxw, im.height), (0, 0, 0, 0)); c_.alpha_composite(im, (max(0, (maxw - im.width) // 2), 0)); im = c_
            return im
        # *palavra* = destaque na cor de realce (referência 1: "O Claude Code *edita* reels")
        HIL = hex2rgb(PAL.get("highlight", PAL.get("bright", "#83E509")))
        wt = int(PLAN.get("title_weight", 640)); f = F(size, wt); plain = text.replace("*", "")
        lines = wrap(plain, f, maxw); lh = int(size * 1.12)
        hot = {w_.strip("*.,!?:") for w_ in text.split() if w_.startswith("*")}
        wmax = int(max(text_w(l, f) for l in lines)) + 8
        im = Image.new("RGBA", (wmax if align == "left" else maxw, lh * len(lines) + 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        for i, l in enumerate(lines):
            x = 0 if align == "left" else (maxw - text_w(l, f)) / 2
            for j, w_ in enumerate(l.split(" ")):
                tok = w_ + (" " if j < len(l.split(" ")) - 1 else "")
                d.text((x, i * lh), tok, font=f, fill=(HIL if w_.strip(".,!?:") in hot else INK) + (255,)); x += text_w(tok, f)
        return im
    def comp_label(text):
        f = F(19, 600); im = Image.new("RGBA", (1200, 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 0
        for ch in text: d.text((x, 8), ch, font=f, fill=MUTED + (255,)); x += text_w(ch, f) + 2.2
        circle(d, x + 16, 19, 4, fill=GREEN + (255,)); return im.crop((0, 0, int(x + 26), 40))
    def comp_counter(n, tot):
        f = F(19, 600); s = f"{n:02d} / {tot:02d}"; im = Image.new("RGBA", (int(text_w(s, f)) + 4, 40), (0, 0, 0, 0))
        ImageDraw.Draw(im).text((0, 8), s, font=f, fill=MUTED + (255,)); return im
    def fit(text, f, maxw):
        if text_w(text, f) <= maxw: return text
        while text and text_w(text + "…", f) > maxw: text = text[:-1]
        return text + "…"
    def comp_row(kind, text, value=None, idx=1, w=780):
        h = 104 if kind.startswith("kv") else 96
        im, pad = shadowed(w, h, r=20, blur=18, sh_alpha=26, dy=8); d = ImageDraw.Draw(im); ox, oy = pad, pad
        if kind in ("num", "x", "check"):
            def icon(dd, ss):
                c = 26 * ss
                if kind == "x":
                    circle(dd, c, c, 24 * ss, fill=ACC + (255,)); o = 9 * ss
                    dd.line([c - o, c - o, c + o, c + o], fill=(255, 255, 255, 255), width=4 * ss)
                    dd.line([c - o, c + o, c + o, c - o], fill=(255, 255, 255, 255), width=4 * ss)
                elif kind == "check":
                    circle(dd, c, c, 24 * ss, fill=GREEN + (255,))
                    dd.line([c - 10 * ss, c, c - 3 * ss, c + 8 * ss, c + 11 * ss, c - 8 * ss], fill=(255, 255, 255, 255), width=4 * ss, joint="curve")
                else:
                    circle(dd, c, c, 23 * ss, outline=LINE + (255,), width=2 * ss)
            im.alpha_composite(ss_draw(52, 52, icon), (ox + 26, oy + (h - 52) // 2))
            if kind == "num":
                fn = F(20, 600); s = f"{idx:02d}"
                d.text((ox + 52 - text_w(s, fn) / 2, oy + h / 2), s, font=fn, fill=MUTED + (255,), anchor="lm")
            ft = F(34, 560)
            d.text((ox + 100, oy + h / 2 + 1), fit(text, ft, w - 130), font=ft, fill=(ACC if kind == "x" else INK) + (255,), anchor="lm")
        else:
            fl = F(20, 560); fv = F(34, 600)
            d.text((ox + 32, oy + 24), text.upper(), font=fl, fill=MUTED + (255,))
            d.text((ox + 32, oy + 52), fit(value or "", fv, w - 64), font=fv, fill=(ACC if kind == "kvaccent" else INK) + (255,))
        return im, pad
    def comp_tag(text):
        f = F(22, 600); w, h = int(text_w(text, f)) + 36, 40
        im = ss_draw(w, h, lambda dd, ss: dd.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], h * ss // 2, fill=ACC_SOFT + (255,)))
        ImageDraw.Draw(im).text((18, h / 2 + 1), text, font=f, fill=ACC + (255,), anchor="lm"); return im
    def comp_pill(text, accent=False, size=30, h=66):
        f = F(size, 600); w = int(text_w(text, f)) + 64
        im, pad = shadowed(w, h, r=h // 2, fill=(LIME if accent else CARD), blur=16, sh_alpha=28, dy=6)
        ImageDraw.Draw(im).text((pad + 32, pad + h / 2 + 1), text, font=f, fill=(ON_BRIGHT if accent else INK) + (255,), anchor="lm")
        return im, pad
    def comp_check(text, active, w=300):
        h = 92
        im, pad = shadowed(w, h, r=20, blur=16, sh_alpha=24 if active else 14, dy=7, outline=(LIME if active else None))
        def box(dd, ss):
            if active:
                dd.rounded_rectangle([0, 0, 36 * ss - 1, 36 * ss - 1], 9 * ss, fill=GREEN + (255,))
                dd.line([9 * ss, 19 * ss, 15 * ss, 25 * ss, 27 * ss, 12 * ss], fill=(255, 255, 255, 255), width=4 * ss, joint="curve")
            else:
                dd.rounded_rectangle([1 * ss, 1 * ss, 35 * ss - 1, 35 * ss - 1], 9 * ss, outline=LINE + (255,), width=3 * ss)
        im.alpha_composite(ss_draw(36, 36, box), (pad + 26, pad + 28))
        f = F(30, 600 if active else 500)
        ImageDraw.Draw(im).text((pad + 80, pad + h / 2 + 1), fit(text, f, w - 100), font=f, fill=(INK if active else MUTED) + (255,), anchor="lm")
        return im, pad
    def comp_vs_card(small, big):
        w, h = 520, 270; im, pad = shadowed(w, h, r=26, blur=22, sh_alpha=30); d = ImageDraw.Draw(im)
        d.text((pad + w / 2, pad + 92), small.upper(), font=F(22, 600), fill=MUTED + (255,), anchor="mm")
        if VICE:
            sz = 96
            while True:
                arr, pd_ = neon_text(big.upper(), FT(DISPLAY, sz), "grad", stroke=4, pad=20, shadow=120)
                if arr.shape[1] - 2 * pd_ <= w - 60 or sz <= 40: break
                sz -= 6
            bi = Image.fromarray(rgba8(arr)); im.alpha_composite(bi, (int(pad + w / 2 - bi.width / 2), int(pad + 160 - bi.height / 2)))
        else:
            fb = F(76, 700); sz = 76
            while text_w(big, fb) > w - 60 and sz > 36: sz -= 4; fb = F(sz, 700)
            d.text((pad + w / 2, pad + 160), big, font=fb, fill=INK + (255,), anchor="mm")
        d.rounded_rectangle([pad + w / 2 - 22, pad + 212, pad + w / 2 + 22, pad + 216], 2, fill=LIME + (255,)); return im, pad
    def comp_step(num, text):
        w, h = 470, 210; im, pad = shadowed(w, h, r=24, blur=20, sh_alpha=28); d = ImageDraw.Draw(im)
        d.text((pad + 36, pad + 40), num, font=F(26, 700), fill=GREEN + (255,))
        f = F(38, 620); lines = wrap(text, f, w - 72)[:3]; y0 = pad + h - 40 - 46 * len(lines)
        for i, l in enumerate(lines): d.text((pad + 36, y0 + i * 46), l, font=f, fill=INK + (255,))
        return im, pad
    def comp_stat(big, label, w=780):
        h = 150; im, pad = shadowed(w, h, r=22, blur=18, sh_alpha=26, dy=8); d = ImageDraw.Draw(im)
        d.text((pad + 34, pad + h / 2 + 4), big, font=F(104, 720), fill=GREEN + (255,), anchor="lm")
        bw = text_w(big, F(104, 720)); fl = F(32, 560)
        d.text((pad + 34 + bw + 26, pad + h / 2 + 2), fit(label, fl, w - bw - 90), font=fl, fill=INK + (255,), anchor="lm")
        return im, pad

    FACE = tuple(PLAN.get("face", META.get("face", [960, 520])))
    def is_stage(sc):   # "palco" da referência 1: janela + apresentador em PiP + navegação de capítulos
        return sc["kind"] == "full" and bool(sc.get("stage", PLAN.get("full_style") == "stage"))
    ANCHOR = (FACE[0], max(300, FACE[1] - 90))
    SPLIT_CARD = (180, 165, 600, 750); RX = 900; RW = 800
    def build(sc):
        if sc["kind"] in ("broll", "keyword", "chapter", "stinger", "stars", "phone", "text", "ui", "spot", "sub", "tone"): return []
        els = []; t0 = sc["t_in"]; lead = 0.5 if sc["kind"] == "split" else 0.3
        def T(src_t): return max(mt(src_t), t0 + lead)
        if sc["kind"] == "chip":
            x = 64; y = 50
            for st, text in sc["items"]:
                im, pad = comp_pill(text, size=24, h=54)
                els.append(El(im, x - pad, y - pad, max(mt(st), t0), dy=-10, dur=0.38)); x += im.width - 2 * pad + 12
            if sc["pos"] == "tr":
                shift = W - 64 - (x - 12 - 64) - 64
                for e in els: e.x += shift
            return els
        th = t0 + (0.45 if sc["kind"] == "split" else 0.15)
        stage = is_stage(sc)
        if stage:   # palco: rótulo vira eyebrow centrado acima do título; contador vai para a pílula da janela
            if sc["label"]:
                lb = comp_label(sc["label"]); els.append(El(lb, (W - lb.width) // 2, 196, th, dy=14, dur=0.35))
        else:
            if sc["label"]: els.append(El(comp_label(sc["label"]), 64, 46, th, dy=0, dur=0.3))
            cn = comp_counter(sc["num"], N_MAIN); els.append(El(cn, W - 64 - cn.width, 46, th, dy=0, dur=0.3))
        if sc["kind"] == "split":
            ti = comp_title(sc["title"], RW, size=56); ty = 200 if ti.height < 90 else 168
            els.append(El(ti, RX, ty, t0 + 0.32)); y = ty + ti.height + 34
            for i, r in enumerate(sc.get("rows", [])):
                kind, st, text, extra = r
                im, pad = comp_row(kind, text, value=(extra if kind.startswith("kv") else None), idx=i + 1, w=RW)
                els.append(El(im, RX - pad, y - pad, T(st)))
                if kind == "num" and extra:
                    tg = comp_tag(extra[1]); els.append(El(tg, RX + RW - tg.width - 28, y + 28, T(extra[0]), dy=0, dur=0.35))
                y += im.height - 2 * pad + 18
            if "stat" in sc:
                st, big, lab = sc["stat"]; im, pad = comp_stat(big, lab, w=RW); els.append(El(im, RX - pad, y - pad, T(st))); y += 168
            if "chips" in sc:
                cx, cy = RX, y
                for st, text, acc in sc["chips"]:
                    im, pad = comp_pill(text, accent=acc); cw = im.width - 2 * pad
                    if cx + cw > RX + RW: cx = RX; cy += 84
                    els.append(El(im, cx - pad, cy - pad, T(st))); cx += cw + 16
                y = cy + 92
            if "footer" in sc:
                st, text = sc["footer"]; im, pad = comp_pill(text, size=24, h=54)
                els.append(El(im, RX - pad, min(y + 6, 860) - pad, T(st)))
            return els
        ti = comp_title(sc["title"], 1500, size=(76 if stage else 64), align="center")
        els.append(El(ti, (W - 1500) // 2, 240 if stage else 262, t0 + 0.15, dy=(36 if stage else 22), ease=("back" if stage else "out")))
        if stage and sc.get("subtitle"):   # subtítulo cinza sob o título (referência 1)
            sf = F(30, 500); sw_ = int(text_w(sc["subtitle"], sf)) + 8
            si = Image.new("RGBA", (sw_, 44), (0, 0, 0, 0)); ImageDraw.Draw(si).text((4, 4), sc["subtitle"], font=sf, fill=MUTED + (255,))
            els.append(El(si, (W - sw_) // 2, 240 + ti.height + 4, t0 + 0.3, dy=14, dur=0.4))
        if "vs" in sc:
            ims = [comp_vs_card(s, b) for _, s, b in sc["vs"]]; gap = 150
            tw = sum(i.width - 2 * p for i, p in ims) + gap * (len(ims) - 1); x = (W - tw) // 2; y = 440
            for (st, _, _), (im, pad) in zip(sc["vs"], ims):
                els.append(El(im, x - pad, y - pad, T(st))); x += im.width - 2 * pad + gap
            if len(ims) == 2:
                vsim = Image.new("RGBA", (120, 80)); ImageDraw.Draw(vsim).text((60, 40), "vs", font=F(40, 500), fill=MUTED + (255,), anchor="mm")
                els.append(El(vsim, W // 2 - 60, y + 95, T(sc["vs"][1][0]), dy=0))
        if "checklist" in sc:
            items = sc["checklist"]; n = len(items); gx = 24
            cw = min(380, (1800 - gx * (n - 1)) // max(n, 1)); tw = n * cw + (n - 1) * gx; x0 = (W - tw) // 2
            for i, (text, st) in enumerate(items):
                dim, pad = comp_check(text, False, cw); act, _ = comp_check(text, True, cw)
                els.append(El(dim, x0 + i * (cw + gx) - pad, 500 - pad, t0 + 0.35 + i * 0.07,
                              alt=(act if st else None), t_alt=(T(st) if st else None)))
        if "chips" in sc:
            ims = [comp_pill(t, accent=a, size=34, h=78) for _, t, a in sc["chips"]]; gap = 20
            tw = sum(i.width - 2 * p for i, p in ims) + gap * (len(ims) - 1); x = (W - tw) // 2
            for (st, _, _), (im, pad) in zip(sc["chips"], ims):
                els.append(El(im, x - pad, 500 - pad, T(st))); x += im.width - 2 * pad + gap
        if "steps" in sc:
            ims = [comp_step(n_, t) for _, n_, t in sc["steps"]]; gap = 28
            tw = sum(i.width - 2 * p for i, p in ims) + gap * (len(ims) - 1); x = (W - tw) // 2
            for (st, _, _), (im, pad) in zip(sc["steps"], ims):
                els.append(El(im, x - pad, 450 - pad, T(st))); x += im.width - 2 * pad + gap
        if "rows" in sc:   # linhas também funcionam em tela cheia (centralizadas)
            y = 420
            for i, r in enumerate(sc["rows"]):
                kind, st, text, extra = r
                im, pad = comp_row(kind, text, value=(extra if kind.startswith("kv") else None), idx=i + 1, w=1000)
                els.append(El(im, (W - 1000) // 2 - pad, y - pad, T(st))); y += im.height - 2 * pad + 18
        if "stat" in sc and sc["kind"] == "full":
            st, big, lab = sc["stat"]; im, pad = comp_stat(big, lab, w=1000); els.append(El(im, (W - 1000) // 2 - pad, 470 - pad, T(st)))
        if "footer" in sc:
            st, text = sc["footer"]; im, pad = comp_pill(text, size=26, h=58)
            els.append(El(im, (W - (im.width - 2 * pad)) // 2 - pad, (790 if "vs" in sc else 700) - pad, T(st)))
        return els

    cx_, cy_, cw_, ch_ = SPLIT_CARD
    def rr_mask(w, h, r):
        m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], int(r * 2), fill=255)
        return np.asarray(m.resize((w, h), Image.BILINEAR), dtype=np.float32)[..., None] / 255.0
    CARD_MASK = rr_mask(cw_, ch_, 30)
    sh_im, sh_pad = shadowed(cw_, ch_, r=30, fill=(0, 0, 0), blur=30, sh_alpha=60, dy=16); sh_np = to_np(sh_im); sh_np[..., :3] = 0

    def end_card():
        im = Image.fromarray(BG.copy()).convert("RGBA"); d = ImageDraw.Draw(im)
        if VICE:   # card final no estilo do tema: Anton em degradê + subtítulo em script neon
            arr, pd_ = neon_text(END.get("title", "").upper(), FT(DISPLAY, 200), "grad", stroke=8, glow=GRAD[2], glow_r=(14, 40))
            ti = Image.fromarray(rgba8(arr)); im.alpha_composite(ti, ((W - ti.width) // 2, H // 2 - 40 - ti.height // 2))
            if END.get("subtitle"):   # Inter (o script deixa siglas como "GTA" ilegíveis)
                arr2, _ = neon_text(END["subtitle"], F(46, 650), (255, 240, 250), glow=GRAD[3], glow_r=(6, 18), shadow=120)
                si = Image.fromarray(rgba8(arr2)); im.alpha_composite(si, ((W - si.width) // 2, H // 2 + 130 - si.height // 2))
            return np.asarray(im.convert("RGB"), dtype=np.uint8)
        d.text((W / 2, H / 2 - 30), END.get("title", ""), font=F(88, 680), fill=INK + (255,), anchor="mm")
        d.rounded_rectangle([W / 2 - 26, H / 2 + 40, W / 2 + 26, H / 2 + 45], 2, fill=LIME + (255,))
        if END.get("subtitle"): d.text((W / 2, H / 2 + 98), END["subtitle"], font=F(32, 500), fill=MUTED + (255,), anchor="mm")
        return np.asarray(im.convert("RGB"), dtype=np.uint8)
    ENDIMG = None   # gerado no 1º uso (depende das fontes do tema, definidas mais abaixo)

    # legendas: "caption_y" (centro vertical, padrão 1004 = rodapé), "caption_size" (44) e "caption_box" (pílula escura atrás do
    # texto, ex.: "#010A13CC"; útil em gameplay, onde o rodapé fica em cima da HUD). Com caixa, a legenda fica sempre no estilo claro.
    CH = caption_chunks(); CAP_SIZE = int(PLAN.get("caption_size", 44)); CAP_Y = int(PLAN.get("caption_y", 1004))
    fcap = F(CAP_SIZE, 600); CAP_BOX = PLAN.get("caption_box")
    def render_chunk(c):
        words = [w["w"] for w in c["words"]]; text = " ".join(words)
        px = 34 if CAP_BOX else 20
        tw = int(text_w(text, fcap)) + 2 * px; th = CAP_SIZE + (34 if CAP_BOX else 40)
        bounds = [px + text_w(" ".join(words[:i + 1]), fcap) + 6 for i in range(len(words))]
        def mk(col, alpha):
            im = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); ImageDraw.Draw(im).text((px, th / 2), text, font=fcap, fill=tuple(col) + (alpha,), anchor="lm")
            return np.asarray(im, dtype=np.uint8)
        sh = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((px, th / 2 + 2), text, font=fcap, fill=(0, 0, 0, 150), anchor="lm")
        sh = sh.filter(ImageFilter.GaussianBlur(5))
        if CAP_BOX:
            hb = CAP_BOX.lstrip("#"); bc = hex2rgb(hb[:6]); ba = int(hb[6:8], 16) if len(hb) >= 8 else 200
            ss = 3; bx = Image.new("RGBA", (tw * ss, th * ss), (0, 0, 0, 0))
            ImageDraw.Draw(bx).rounded_rectangle([0, 0, tw * ss - 1, th * ss - 1], th * ss // 2, fill=bc + (ba,),
                                                 outline=(CARD_OUT + (200,)) if CARD_OUT else None, width=(2 * ss if CARD_OUT else 0))
            bx = bx.resize((tw, th), Image.LANCZOS); bx.alpha_composite(sh); sh = bx
        return dict(light_on=mk((255, 255, 255), 255), light_dim=mk((255, 255, 255), 125), dark_on=mk(INK, 255), dark_dim=mk(INK, 80),
                    shadow=np.asarray(sh, dtype=np.uint8), bounds=bounds, w=tw, h=th)
    for c in CH: c["r"] = None
    def draw_caption(fr, t, darkness):
        for c in CH:
            if c["s"] <= t < c["e"]:
                if c["r"] is None: c["r"] = render_chunk(c)
                r = c["r"]; a_in = ease_out((t - c["s"]) / 0.14); a = a_in * min(1, (c["e"] - t) / 0.1)
                x = (W - r["w"]) // 2; y = CAP_Y - r["h"] // 2 + int((1 - a_in) * 8)
                k = sum(1 for w_ in c["words"] if t >= w_["s"] - 0.02); xr = int(r["bounds"][k - 1]) if k > 0 else 0
                if CAP_BOX: darkness = 0.0
                for style, wgt in (("light", 1 - darkness), ("dark", darkness)):
                    if wgt <= 0.01: continue
                    if style == "light": blend(fr, r["shadow"], x, y, a * wgt)
                    blend(fr, r[style + "_dim"], x, y, a * wgt)
                    if xr > 0: blend(fr, r[style + "_on"][:, :xr], x, y, a * wgt)
                return

    BASES = [1.0, 1.035, 1.012, 1.045, 1.0, 1.025]   # variação suave entre tomadas (feedback: cortes dinâmicos demais)
    # "tomadas": trechos separados só por microcortes (vício de vogal, pausa < 0,6 s) mantêm o MESMO enquadramento,
    # senão o pulo de zoom aparece no meio da frase. Nova tomada só depois de um corte real ou de uma pausa de capítulo.
    SHOT_OF = []; SHOT_START = []; _sh = -1; _prev_b = None
    for _i, ((_a, _b, _g), _o) in enumerate(zip(TL, OFFS)):
        if _g or _prev_b is None or (_a - _prev_b) >= float(PLAN.get("shot_gap", 0.6)) or SHOT_OF and TL[_i - 1][2]:
            _sh += 1; SHOT_START.append(_o)
        SHOT_OF.append(_sh); _prev_b = _b if not _g else _prev_b
    SHOT_END = SHOT_START[1:] + [VID_DUR]
    KEY_OUT = [(mt(a), mt(b)) for a, b in KEY]
    ZS = float(PLAN.get("zoom_strength", 1.0))
    # "punch-in" rápido nos momentos de impacto (palavra bold, stinger ou cena com "kick": true)
    KICKS = [s["t_in"] for s in SCENES if (s["kind"] == "keyword" and s.get("style") == "bold") or s["kind"] == "stinger" or s.get("kick")]
    def smooth(p): p = min(1, max(0, p)); return p * p * (3 - 2 * p)
    def zoom_at(t):
        if CAM is not None: return cam_scale(t)   # plano de câmera (punch/slow/reset) substitui o zoom automático
        i = SHOT_OF[seg_index(t)]; s0 = SHOT_START[i]; dur = max(SHOT_END[i] - s0, 1e-3); sm = smooth((t - s0) / dur)
        z = BASES[i % len(BASES)] - 1
        z += 0.03 * sm if i % 2 == 0 else 0.03 * (1 - sm)
        if i > 0: z += 0.02 * (1 - ease_out((t - s0) / 0.5))
        for ka, kb in KEY_OUT:
            if ka - 0.1 <= t <= kb + 1.4: z += 0.045 * min(ease_io((t - ka) / 0.7), 1 - ease_io((t - (kb + 0.4)) / 0.9))
        for kt in KICKS:
            if kt - 0.1 <= t <= kt + 1.4: z += float(PLAN.get("kick", 0.045)) * ease_out((t - kt + 0.1) / 0.22) * (1 - ease_io((t - kt) / 1.4))
        return 1 + z * ZS
    def punch(fr, z):
        """Zoom ancorado na linha dos olhos: os olhos sobem gradualmente até o terço superior (H/3) conforme a escala
        cresce. O recorte é limitado à imagem (nunca mostra borda) e usa interpolação cúbica, sem trepidação."""
        if abs(z - 1.0) < 1e-4: return fr.copy()
        ex, ey = (EYES if CAM is not None else ANCHOR)
        k = min(1.0, max(0.0, (z - 1.0) / 0.15)) if CAM is not None else 0.0
        if PLAN.get("cam_anchor_fixed"): k = 0.0   # gameplay: a ação fica onde está (não sobe para o terço superior)
        tx, ty = ex, ey + (H / 3 - ey) * k                      # destino dos olhos na tela
        tx = min(max(tx, W - z * (W - ex)), z * ex)            # recorte dentro da imagem (sem borda)
        ty = min(max(ty, H - z * (H - ey)), z * ey)
        M = np.float32([[z, 0, tx - z * ex], [0, z, ty - z * ey]])
        return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_CUBIC if CAM is not None else cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REPLICATE)
    def ease_back(p, s=1.6):   # overshoot leve (passa ~6% do ponto e assenta)
        p = min(1, max(0, p)) - 1; return 1 + p * p * ((s + 1) * p + s)
    MBLUR = bool(PLAN.get("motion_blur", True))
    def _mblur(img, dxp, dyp):
        """Motion blur direcional proporcional ao deslocamento do quadro (obturador ~180°)."""
        L = int(round(max(abs(dxp), abs(dyp)) * 0.9))
        if L < 3: return img
        L = min(L, 90)
        return cv2.blur(img, (L, 1) if abs(dxp) >= abs(dyp) else (1, L))
    def draw_els(fr, els, t, a_scene):
        for e in els:
            p = (t - e.t) / e.dur
            if p <= 0: continue
            k = ease_back(p) if e.ease == "back" else ease_out(p)
            yy = e.y + int(round((1 - k) * e.dy)); xx = e.x + int(round((1 - k) * e.dx))
            img = e.img
            if MBLUR and p < 1 and (e.dx or e.dy):   # quanto o elemento anda neste quadro -> rastro de movimento
                p2 = max(0.0, p - 1.0 / (FPS * e.dur)); k2 = ease_back(p2) if e.ease == "back" else ease_out(p2)
                img = _mblur(img, (k - k2) * e.dx, (k - k2) * e.dy)
            alpha = (min(1.0, p * 2.2) if e.ease == "back" else min(1.0, k)) * a_scene
            if e.alt is not None and e.t_alt is not None and t >= e.t_alt:
                q = ease_out((t - e.t_alt) / 0.3); blend(fr, img, xx, yy, alpha * (1 - q)); blend(fr, e.alt, xx, yy, alpha * q)
            else: blend(fr, img, xx, yy, alpha)
    def progress_bar(fr, sc, t, a):
        x1 = int(W * min(1, max(0, (t - sc["t_in"]) / (sc["t_out"] - sc["t_in"]))))
        if x1 > 0 and a > 0:
            reg = fr[H - 5:H, :x1].astype(np.float32); fr[H - 5:H, :x1] = (reg + (np.array(LIME, np.float32) - reg) * a).astype(np.uint8)

    # ---------- B-roll, tipografia cinematográfica e cartões de capítulo
    SERIF_I = os.path.join(A, "InstrumentSerif-Italic.ttf"); SERIF_R = os.path.join(A, "InstrumentSerif-Regular.ttf")
    MONO = os.path.join(A, "JetBrainsMono.ttf")
    _ff2 = {}
    def FT(path, size, wght=None):
        k = (path, size, wght)
        if k not in _ff2:
            f = ImageFont.truetype(path, size)
            if wght:
                try: f.set_variation_by_axes([wght])
                except Exception: pass
            _ff2[k] = f
        return _ff2[k]
    FONTS = PLAN.get("fonts", {})
    DISPLAY = resolve(FONTS.get("display", "Anton-Regular.ttf")) if VICE or FONTS.get("display") else None
    SCRIPT = resolve(FONTS.get("script", "MrDafoe-Regular.ttf")) if VICE or FONTS.get("script") else None

    def grad_fill(h, w, cols=None):
        cols = np.array(cols or GRAD, np.float32); n = len(cols)
        y = np.linspace(0, n - 1, h, dtype=np.float32); i = np.minimum(y.astype(int), n - 2); f = (y - i)[:, None]
        row = cols[i] * (1 - f) + cols[i + 1] * f
        return np.broadcast_to(row[:, None, :], (h, w, 3))
    def neon_text(text, font, fill="grad", stroke=0, glow=None, glow_r=(10, 30), pad=70, shadow=170, cols=None):
        """Texto com preenchimento em degradê (ou cor), contorno escuro e brilho neon. Retorna RGBA (np) e pad."""
        bb = font.getbbox(text); tw, th = bb[2] - bb[0], bb[3] - bb[1]
        Wd, Hd = tw + 2 * pad + 2 * stroke, th + 2 * pad + 2 * stroke
        ox, oy = pad + stroke - bb[0], pad + stroke - bb[1]
        m = Image.new("L", (Wd, Hd), 0); ImageDraw.Draw(m).text((ox, oy), text, font=font, fill=255)
        core = np.asarray(m, np.float32) / 255
        if stroke:
            ms = Image.new("L", (Wd, Hd), 0); ImageDraw.Draw(ms).text((ox, oy), text, font=font, fill=255, stroke_width=stroke, stroke_fill=255)
            st_ = np.asarray(ms, np.float32) / 255
        else: st_ = core
        out = np.zeros((Hd, Wd, 4), np.float32)
        sh = cv2.GaussianBlur(np.roll(st_, 6, 0), (0, 0), 9) * (shadow / 255)
        out[..., 3] = sh
        if glow is not None:
            gc = np.array(glow, np.float32)
            for r_, k_ in ((glow_r[0], 0.85), (glow_r[1], 0.55)):
                g = cv2.GaussianBlur(core, (0, 0), r_) * k_
                a0 = out[..., 3:4]; na = a0 + g[..., None] * (1 - a0)
                out[..., :3] = (out[..., :3] * a0 + gc * g[..., None] * (1 - a0)) / np.maximum(na, 1e-4); out[..., 3:4] = na
        if stroke:
            a0 = out[..., 3:4]; s_ = st_[..., None]; na = s_ + a0 * (1 - s_)
            out[..., :3] = (np.array((14, 6, 24), np.float32) * s_ + out[..., :3] * a0 * (1 - s_)) / np.maximum(na, 1e-4); out[..., 3:4] = na
        if isinstance(fill, str) and fill == "grad":
            fc = np.zeros((Hd, Wd, 3), np.float32); y0, y1 = oy + bb[1], oy + bb[3]
            fc[max(0, y0):y1] = grad_fill(y1 - max(0, y0), Wd, cols); fc[:max(0, y0)] = fc[max(0, y0)]; fc[y1:] = fc[y1 - 1]
        else: fc = np.broadcast_to(np.array(fill, np.float32), (Hd, Wd, 3))
        c_ = core[..., None]; a0 = out[..., 3:4]; na = c_ + a0 * (1 - c_)
        out[..., :3] = (fc * c_ + out[..., :3] * a0 * (1 - c_)) / np.maximum(na, 1e-4); out[..., 3:4] = na
        return out, pad + stroke
    def rgba8(arr):   # float RGBA (cor 0-255, alfa 0-1) -> uint8
        o = np.zeros(arr.shape, np.uint8); o[..., :3] = np.clip(arr[..., :3], 0, 255); o[..., 3] = np.clip(arr[..., 3] * 255, 0, 255); return o
    g_ = PLAN.get("broll_grade") or PLAN.get("grade", {})
    BROLL_VF = (f"eq=contrast={g_.get('contrast', 1.05)}:saturation={min(1.0, g_.get('saturation', 1.0))}"
                f":gamma={g_.get('gamma', 0.98)}:brightness={g_.get('brightness', 0.0)},"
                f"colorbalance=rs={g_.get('rs', -0.01)}:bs={g_.get('bs', 0.01)}:rh={g_.get('rh', -0.015)}:bh={g_.get('bh', 0.02)},"
                f"vignette=angle={g_.get('vignette', 0.28)}")
    def clip_cmd(path, start, speed=1.0, frames=None):
        vf = (f"setpts=PTS/{speed}," if speed != 1 else "") + \
             f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{BROLL_VF},format=rgb24"
        cmd = [FF, "-v", "error", "-stream_loop", "-1", "-ss", f"{max(0.0, start):.3f}", "-i", resolve(path), "-an", "-vf", vf]
        if frames: cmd += ["-frames:v", str(frames)]
        return cmd + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    class ClipReader:
        def __init__(self, sc):
            self.sc = sc; self.p = None; self.last = None
        def frame(self, t, sequential):
            sc = self.sc; sp = float(sc.get("speed", 1.0))
            ct = float(sc.get("clip_start", 0.0)) + max(0.0, t - (sc["t_in"] - sc["xf"])) * sp
            if not sequential:
                out = subprocess.run(clip_cmd(sc["clip"], ct, 1.0, 1), capture_output=True).stdout
                return np.frombuffer(out[:FB], np.uint8).reshape(H, W, 3) if len(out) >= FB else self.last
            if self.p is None:
                self.p = subprocess.Popen(clip_cmd(sc["clip"], ct, sp), stdout=subprocess.PIPE, bufsize=FB * 2)
            buf = self.p.stdout.read(FB)
            if len(buf) == FB: self.last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            return self.last
        def close(self):
            if self.p: self.p.stdout.close(); self.p.kill(); self.p = None
    def kenburns(img, sc, t):
        p = min(1, max(0, (t - sc["t_in"]) / max(0.1, sc["t_out"] - sc["t_in"]))); mv = sc.get("move", "in"); amt = float(sc.get("amount", 0.08))
        z, dx = 1.0, 0.0
        if mv == "in": z = 1 + amt * smooth(p)
        elif mv == "out": z = 1 + amt * (1 - smooth(p))
        elif mv in ("left", "right"): z = 1 + amt; dx = (1 if mv == "left" else -1) * (0.5 - smooth(p)) * W * amt * 0.9
        if z == 1 and dx == 0: return img
        M = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H / 2]])
        return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    def roman(n): return ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"][n] if n < 13 else str(n)
    def soft_shadow_text(size_wh, draw_fn, shadow=150, blur=10, pad=40, scrim=0):
        if scrim: pad = max(pad, 110)
        w, h = size_wh; im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        if scrim:   # sombra difusa larga atrás do texto (legibilidade sobre fundos claros)
            sc_ = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(sc_).rounded_rectangle([pad - 20, pad - 10, pad + w + 20, pad + h + 10], 40, fill=(0, 0, 0, scrim))
            im.alpha_composite(sc_.filter(ImageFilter.GaussianBlur(55)))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); draw_fn(ImageDraw.Draw(sh), pad, pad + 3, (0, 0, 0, shadow))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur))); draw_fn(ImageDraw.Draw(im), pad, pad, None)
        return im, pad
    def kw_render(sc):
        st = sc.get("style", "serif"); text = sc.get("text", ""); sub = sc.get("sub", "")
        if VICE and st == "bold":   # Anton caixa-alta em degradê de pôr do sol, contorno escuro e brilho rosa
            f = FT(DISPLAY, int(sc.get("size", 190)))
            arr, pad = neon_text(text.upper(), f, "grad", stroke=7, glow=GRAD[2], glow_r=(12, 34))
            if sub:
                fs = F(34, 700); im = Image.fromarray(rgba8(arr)); w2 = max(im.width, int(fs.getlength(sub.upper())) + 2 * pad)
                im2 = Image.new("RGBA", (w2, im.height + 60), (0, 0, 0, 0)); im2.alpha_composite(im, ((w2 - im.width) // 2, 0))
                d2 = ImageDraw.Draw(im2); d2.text((w2 / 2, im.height - pad + 30), sub.upper(), font=fs, fill=(255, 255, 255, 235), anchor="mm")
                return to_np(im2), pad, {}
            return rgba8(arr), pad, {}
        if VICE and st == "serif":  # letreiro neon em script (rosa), estilo Vice City
            f = FT(SCRIPT, int(sc.get("size", 150)))
            arr, pad = neon_text(text, f, (255, 236, 248), stroke=0, glow=sc.get("glow", GRAD[2]), glow_r=(8, 26), shadow=120)
            if sub:
                fs = F(30, 600); im = Image.fromarray(rgba8(arr)); w2 = max(im.width, int(fs.getlength(sub)) + 2 * pad)
                im2 = Image.new("RGBA", (w2, im.height + 40), (0, 0, 0, 0)); im2.alpha_composite(im, (0, 0))
                ImageDraw.Draw(im2).text((pad + 8, im.height - pad + 20), sub, font=fs, fill=(255, 255, 255, 220), anchor="lm")
                return to_np(im2), pad, {}
            return rgba8(arr), pad, {}
        if st == "marker":   # referência 1: "um [segredinho] meu" — caixa de marca-texto passa por trás da palavra
            fsz = int(sc.get("size", 96)); f = F(fsz, 800); raw = text
            parts = re.split(r"(\[[^\]]+\])", raw); x = 0; boxes = []; pieces = []
            for pt in parts:
                if not pt: continue
                hot = pt.startswith("["); tx = pt.strip("[]"); w_ = text_w(tx, f)
                pieces.append((x, tx, hot));
                if hot: boxes.append((x - fsz * 0.12, x + w_ + fsz * 0.12))
                x += w_
            pad = 60; Wt, Ht = int(x + 2 * pad), int(fsz * 1.5 + 2 * pad)
            im = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0)); d = ImageDraw.Draw(im); by = pad + fsz * 0.75
            sh = Image.new("RGBA", (Wt, Ht), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
            for x0, tx, hot in pieces:
                if not hot: ds.text((pad + x0, by + 4), tx, font=f, fill=(0, 0, 0, 170), anchor="lm")
            im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
            for x0, tx, hot in pieces:
                d.text((pad + x0, by), tx, font=f, fill=((14, 14, 18, 255) if hot else (255, 255, 255, 255)), anchor="lm")
            mk = hex2rgb(PAL.get("marker", "#FFE14D"))
            return to_np(im), pad, dict(boxes=[(pad + b0, pad + fsz * 0.12, pad + b1, pad + fsz * 1.38) for b0, b1 in boxes], col=mk)
        if st == "mono":
            fsz = int(sc.get("size", 38)); f = FT(MONO, fsz, 500); tw = int(f.getlength(text)); px, py = 28, 18; bw, bh = tw + 2 * px, fsz + 2 * py
            im = Image.new("RGBA", (bw + 8, bh + 8), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rectangle([4, 4, 4 + bw, 4 + bh], fill=((24, 8, 36, 170) if VICE else (10, 10, 10, 110)),
                        outline=(tuple(GRAD[2]) + (235,)) if VICE else (255, 255, 255, 215), width=3 if VICE else 2)
            tx_ = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(tx_).text((4 + px, 4 + bh / 2 + 1), text, font=f, fill=(255, 255, 255, 255), anchor="lm")
            return to_np(im), 0, dict(chars=len(text), px=4 + px, f=f, text=text, txt=to_np(tx_))
        if st == "bold":
            f = F(int(sc.get("size", 170)), 900); tw = int(f.getlength(text)); th = int(sc.get("size", 170))
            def dr(d, x, y, col): d.text((x, y + th * 0.8), text, font=f, fill=col or (255, 255, 255, 255), anchor="ls")
            im, pad = soft_shadow_text((tw, int(th * 1.05)), dr, shadow=170, blur=14, scrim=int(sc.get("scrim", 95)))
            return to_np(im), pad, {}
        size = int(sc.get("size", 124)); f = FT(SERIF_I, size); tw = int(f.getlength(text))
        fs = F(30, 500); sw_ = int(fs.getlength(sub)) if sub else 0
        w, h = max(tw, sw_) + 10, int(size * 1.05) + (52 if sub else 0)
        def dr(d, x, y, col):
            d.text((x, y + size * 0.82), text, font=f, fill=col or (255, 255, 255, 255), anchor="ls")
            if sub: d.text((x + 6, y + size * 0.82 + 46), sub, font=fs, fill=col or (255, 255, 255, 200), anchor="ls")
        im, pad = soft_shadow_text((w, h), dr, shadow=170, blur=12, scrim=int(sc.get("scrim", 80)))
        return to_np(im), pad, {}
    def kw_pos(sc, img, pad):
        pos = sc.get("pos") or ("b" if sc.get("style") in ("mono", "marker") else "bl"); h, w = img.shape[:2]; m = 110
        xy = {"bl": (m - pad, H - 150 - h + pad), "br": (W - m - w + pad, H - 150 - h + pad), "tl": (m - pad, 90 - pad),
              "tr": (W - m - w + pad, 90 - pad), "c": ((W - w) // 2, (H - h) // 2), "l": (m - pad, (H - h) // 2),
              "r": (W - m - w + pad, (H - h) // 2), "b": ((W - w) // 2, H - 170 - h + pad), "t": ((W - w) // 2, 110 - pad)}
        return xy.get(pos, xy["bl"])
    def draw_keyword(fr, sc, t):
        if sc.get("kin") is not None: sc["kin"].draw(fr, t); return
        if "kw" not in sc:
            img, pad, info_ = kw_render(sc); x, y = kw_pos(sc, img, pad)
            sc["kw"] = (img, x, y, info_, cv2.GaussianBlur(img, (0, 0), 9) if sc.get("style", "serif") == "serif" else None)
        img, x, y, info_, blur = sc["kw"]
        a_in = ease_out((t - sc["t_in"]) / 0.55); a_out = 1 - ease_io((t - (sc["t_out"] - 0.35)) / 0.35); a = min(a_in, a_out)
        if a <= 0: return
        st = sc.get("style", "serif")
        if st == "marker":   # caixa entra varrendo da esquerda (0,28 s), depois o texto por cima
            a_txt = min(1.0, (t - sc["t_in"]) / 0.2) * a_out
            for (b0, b1y0, b1, b1y1) in info_["boxes"]:
                q = ease_out((t - sc["t_in"] - 0.12) / 0.28)
                if q <= 0: continue
                xb0, xb1 = int(x + b0), int(x + b0 + (b1 - b0) * q); yb0, yb1 = int(y + b1y0), int(y + b1y1)
                xb0, xb1 = max(0, xb0), min(W, xb1); yb0, yb1 = max(0, yb0), min(H, yb1)
                if xb1 > xb0 and yb1 > yb0:
                    reg = fr[yb0:yb1, xb0:xb1].astype(np.float32)
                    fr[yb0:yb1, xb0:xb1] = (reg + (np.float32(info_["col"]) - reg) * a_out).astype(np.uint8)
            blend(fr, img, x, y + int((1 - ease_out((t - sc["t_in"]) / 0.3)) * 14), a_txt)
            return
        if st == "mono":   # máquina de escrever dentro da caixa
            n = info_["chars"]; k = int(min(n, max(0, (t - sc["t_in"]) / 0.028)))
            cut = int(info_["px"] + info_["f"].getlength(info_["text"][:k])) if k < n else img.shape[1]
            ab = a_out * min(1, (t - sc["t_in"]) / 0.15 + 0.01)
            blend(fr, img, x, y, ab)
            if cut > 0: blend(fr, info_["txt"][:, :cut], x, y, ab)
            return
        if st == "bold":
            s = 1.06 - 0.06 * ease_out((t - sc["t_in"]) / 0.4)
            im2 = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR) if s > 1.001 else img
            blend(fr, im2, x - (im2.shape[1] - img.shape[1]) // 2, y - (im2.shape[0] - img.shape[0]) // 2, a); return
        dy = int((1 - a_in) * 18); q = ease_out((t - sc["t_in"]) / 0.7)
        if q < 1: blend(fr, blur, x, y + dy, a * (1 - q))
        blend(fr, img, x, y + dy, a * q)

    import expensive as XP
    KEYS_KIN = ("text", "anim", "size", "weight", "tracking", "font", "color", "hl", "hl_t", "fill", "shadow", "glow", "pos", "xy", "drift", "stair", "line_scale", "leading", "out", "speed", "sync", "bold", "behind", "strike", "scrim")
    def kin_make(spec, t0, t1):
        sp = {k: v for k, v in spec.items() if k in KEYS_KIN and v is not None}; an = sp.get("anim", "type")
        wt = kin_times(sp["text"], t0, t1) if sp.get("sync", an in ("type", "swap")) else None
        if sp.get("font"): sp["font"] = resolve(sp["font"])
        if sp.get("hl_t") is not None: sp["hl_t"] = mt(sp["hl_t"])
        if spec.get("strike") is not None: sp["strike_T"] = mt(spec["strike"]); sp["strike_color"] = spec.get("strike_color", "#E8B04B")
        return XP.Kinetic(sp, A, t0, t1, wt)
    for sc in SCENES:
        if sc["kind"] == "keyword" and sc.get("style") == "kinetic": sc["kin"] = kin_make(dict(sc, pos=sc.get("kpos", sc["src_pos"])), sc["t_in"], sc["t_out"])
        if sc["kind"] == "text":
            bgc = XP.bg_rgb(sc.get("bg", "black"), PAL.get("text_bg", "#0E0E12")); light = sum(bgc) > 420; sc["bgc"] = bgc; sc["kins"] = []
            ls = sc.get("lines") or ([dict(sc, t=None, pos="c")] if sc.get("text") else [])
            for i, ln in enumerate(ls):
                t0 = sc["t_in"] if ln.get("t") is None else max(sc["t_in"], mt(ln["t"])); nx = [mt(q["t"]) for q in ls[i + 1:] if q.get("t") is not None]
                t1 = sc["t_out"] if sc.get("stack") or not nx else nx[0]
                sp = {"color": "#000000" if light else "#FFFFFF", "shadow": "none", "drift": 0.0 if light else -0.018, "pos": "c"}
                if not any(bgc) and sc.get("glow", True) and ln.get("glow", True): sp["glow"] = "#FFFFFF"
                sp.update({k: v for k, v in ln.items() if v is not None and not (k == "glow" and not isinstance(v, str))}); sc["kins"].append(kin_make(sp, t0, t1))
            if sc.get("overlap"):
                o_ = sc["overlap"]; sc["ovl"] = XP.title_overlap(o_["title"], o_.get("script", ""), A, gold=o_.get("gold", "#F5A80E"), serif=resolve(o_.get("serif", "InstrumentSerif-Regular.ttf")), script_font=resolve(o_.get("font", "MrDafoe-Regular.ttf")), size=int(o_.get("size", 190)), script_k=float(o_.get("script_k", .92)), script_y=float(o_.get("script_y", 1.32)))
        if sc["kind"] == "sub":
            from subscribe_pro import SubscribePro
            sc["subo"] = SubscribePro(dict(sc, photo=resolve(sc["photo"])), A, sc["t_in"], sc["t_out"])
        if sc["kind"] == "ui":
            q = dict(sc); q["msgs"] = [dict(m, T=mt(m["t"])) for m in sc.get("msgs", [])]; q["lines"] = [dict(m, T=mt(m["t"])) for m in sc.get("lines", [])]
            q["click_T"] = mt(sc["click"]) if sc.get("click") is not None else sc["t_in"] + 0.55 * (sc["t_out"] - sc["t_in"]); sc["uio"] = XP.UI(q, A, sc["t_in"], sc["t_out"])
    for sc in SCENES: sc["els"] = build(sc)   # depois das fontes do tema (neon_text/DISPLAY)
    for sc in SCENES:
        if is_stage(sc):
            for e in sc["els"][2:]:   # conteúdo (cards, linhas, passos) entra de baixo com overshoot + motion blur
                e.dy = max(e.dy, 56); e.ease = "back"; e.dur = max(e.dur, 0.5)
    _ch = 0
    for sc in SCENES:
        if sc["kind"] == "chapter": _ch += 1; sc.setdefault("num", sc.get("numeral", roman(_ch)))
        if sc["kind"] == "chapter" and sc.get("style") == "object":   # ritual: close do objeto -> plano aberto com o título serifado
            tt_ = sc["t_in"] + float(sc.get("title_at", 0.5 * (sc["t_out"] - sc["t_in"])))
            sc["rdA"] = ClipReader(dict(sc, clip=sc.get("clip_a", sc.get("clip")), clip_start=sc.get("clip_a_start", sc.get("clip_start", 0)), xf=0.0)); sc["rdB"] = ClipReader(dict(sc, t_in=tt_, xf=0.0))
            sc["kinT"] = XP.Kinetic({"text": sc.get("title", "").upper(), "anim": "cut", "font": resolve(sc.get("font", "InstrumentSerif-Regular.ttf")), "size": sc.get("size", 250), "color": sc.get("color", "#F2A30F"), "shadow": "hard", "drift": 0.012, "bold": sc.get("bold", 0.012)}, A, tt_, sc["t_out"])
        if sc["kind"] == "broll":
            sc["xf"] = 0.0 if (sc.get("cut") or sc.get("card")) else float(sc.get("xf", 0.22))
            if sc.get("fx") in XP.TRANSITIONS: sc["xf"] = max(sc["xf"], 0.22)   # o clipe já está sendo lido quando a transição começa
            sc["reader"] = ClipReader(sc)
            if sc.get("card"):   # vídeos em cards arredondados sobre cor sólida; "clips" extras ficam ao lado
                cd = sc["card"] = {} if sc["card"] is True else dict(sc["card"]); ex = cd.get("clips", []); d_ar = 1.5 if not ex else .78
                cd["cards"] = [{"ar": c.get("ar", d_ar), "cx": c.get("cx", .5)} for c in [cd] + ex]
                sc["card_rd"] = [ClipReader(dict(sc, clip=c["clip"], clip_start=c.get("clip_start", 0), speed=c.get("speed", 1), xf=0.0)) for c in ex]
    def chapter_layer(sc, t, base):
        if "bgimg" not in sc:
            if sc.get("clip"):
                out = subprocess.run(clip_cmd(sc["clip"], float(sc.get("clip_start", 0.0)), 1.0, 1), capture_output=True).stdout
                bg = np.frombuffer(out[:FB], np.uint8).reshape(H, W, 3) if len(out) >= FB else base
            else: bg = base
            bg = cv2.GaussianBlur(bg, (0, 0), 22).astype(np.float32) * 0.42
            yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
            bg *= (1 - 0.45 * np.clip(((xx - 960) / 1150) ** 2 + ((yy - 540) / 700) ** 2, 0, 1))[..., None]
            sc["bgimg"] = bg.astype(np.uint8)
            if VICE:   # cartão de missão: rótulo mono rosa, título Anton em degradê, subtítulo em script neon
                sc["bgimg"] = (sc["bgimg"].astype(np.float32) * 0.62 + BG.astype(np.float32) * 0.55).clip(0, 255).astype(np.uint8)
                arr, tp = neon_text(sc.get("title", "").upper(), FT(DISPLAY, int(sc.get("size", 170))), "grad", stroke=8, glow=GRAD[2], glow_r=(14, 40))
                sc["timg"] = (rgba8(arr), tp)
                if sc.get("sub"):
                    arr2, sp_ = neon_text(sc["sub"], FT(SCRIPT, 96), (255, 236, 248), glow=GRAD[3], glow_r=(8, 24), shadow=110)
                    sc["nimg"] = (rgba8(arr2), sp_)
                else: sc["nimg"] = (np.zeros((4, 4, 4), np.uint8), 0)
                if sc.get("label"):
                    fl = FT(MONO, 30, 600); lab = sc["label"]
                    def drl(d, x, y, col): d.text((x, y + 30), lab, font=fl, fill=col or (tuple(GRAD[2]) + (255,)), anchor="ls")
                    sc["limg"] = soft_shadow_text((int(fl.getlength(lab)) + 10, 40), drl, 140, 6)
        if VICE:
            layer = sc["bgimg"].copy(); timg, tp = sc["timg"]; nimg, npd = sc["nimg"]
            q = ease_out((t - sc["t_in"] - 0.2) / 0.7); s_ = 1.12 - 0.12 * q
            ti = cv2.resize(timg, None, fx=s_, fy=s_, interpolation=cv2.INTER_LINEAR) if s_ > 1.001 else timg
            cx0 = (W - ti.shape[1]) // 2; cy0 = 560 - ti.shape[0] // 2
            blend(layer, ti, cx0, cy0, q)
            if "limg" in sc:
                li, lp = sc["limg"]; li = to_np(li) if not isinstance(li, np.ndarray) else li; sc["limg"] = (li, lp)
                blend(layer, li, (W - li.shape[1]) // 2, cy0 + tp - 64 - lp, ease_out((t - sc["t_in"] - 0.05) / 0.5))
            qn = ease_out((t - sc["t_in"] - 0.75) / 0.6)
            sub_y = cy0 + ti.shape[0] - tp - 8 - npd
            if PLAN.get("chapter_ornament"):   # filete ornamental (estilo hextech) que se abre do centro sob o título
                if "orn" not in sc:
                    ow, oh = 1100, 44; col = CARD_OUT or tuple(GRAD[2]); gem = LIME
                    o = Image.new("RGBA", (ow * 3, oh * 3), (0, 0, 0, 0)); d_ = ImageDraw.Draw(o); cy = oh * 3 // 2
                    xs = np.linspace(-1, 1, ow * 3)
                    al = (np.clip(1 - np.abs(xs), 0, 1) ** 0.6 * 255).astype(np.uint8)
                    line = np.zeros((oh * 3, ow * 3, 4), np.uint8); line[cy - 3:cy + 3, :, :3] = col; line[cy - 3:cy + 3, :, 3] = al
                    o = Image.alpha_composite(o, Image.fromarray(line)); d_ = ImageDraw.Draw(o); c = ow * 3 // 2
                    for dxk, s_k in ((0, 30), (-150 * 3, 14), (150 * 3, 14)):
                        d_.polygon([(c + dxk, cy - s_k * 1.3), (c + dxk + s_k, cy), (c + dxk, cy + s_k * 1.3), (c + dxk - s_k, cy)],
                                   fill=(tuple(gem) + (255,)) if dxk == 0 else (tuple(col) + (255,)), outline=tuple(col) + (255,))
                    sc["orn"] = np.asarray(o.resize((ow, oh), Image.LANCZOS), dtype=np.uint8)
                orn = sc["orn"]; qo = ease_out((t - sc["t_in"] - 0.45) / 0.6)
                if qo > 0.01:
                    hw = max(2, int(orn.shape[1] / 2 * qo)); cxo = orn.shape[1] // 2
                    oy = cy0 + ti.shape[0] - tp + 18
                    blend(layer, orn[:, cxo - hw:cxo + hw], W // 2 - hw, oy, qo)
                sub_y = cy0 + ti.shape[0] - tp + 58 - npd
            if nimg.shape[0] > 4: blend(layer, nimg, (W - nimg.shape[1]) // 2 + (0 if PLAN.get("chapter_ornament") else 120), sub_y + int((1 - qn) * 16), qn)
            return layer
        if "timg" not in sc:
            ft = FT(SERIF_I, int(sc.get("size", 132))); fn = FT(SERIF_R, 104)
            title = sc.get("title", "")
            def dr(d, x, y, col): d.text((x, y + 110), title, font=ft, fill=col or (255, 255, 255, 255), anchor="ls")
            sc["timg"] = soft_shadow_text((int(ft.getlength(title)) + 10, 150), dr, 170, 14)
            num = sc["num"]
            def drn(d, x, y, col): d.text((x, y + 95), num, font=fn, fill=col or (255, 255, 255, 170), anchor="ls")
            sc["nimg"] = soft_shadow_text((int(fn.getlength(num)) + 10, 130), drn, 120, 12)
            if sc.get("label"):
                fl = FT(MONO, 22, 500); lab = sc["label"]
                def drl(d, x, y, col): d.text((x, y + 22), lab, font=fl, fill=col or (255, 255, 255, 190), anchor="ls")
                sc["limg"] = soft_shadow_text((int(fl.getlength(lab)) + 10, 30), drl, 100, 6)
        layer = sc["bgimg"].copy()
        timg, tp = sc["timg"]; nimg, npd = sc["nimg"]
        q = ease_out((t - sc["t_in"] - 0.25) / 0.9); dy = int((1 - q) * 22)
        tw_ = to_np(timg) if not isinstance(timg, np.ndarray) else timg
        if not isinstance(timg, np.ndarray): sc["timg"] = (tw_, tp)
        nw_ = to_np(nimg) if not isinstance(nimg, np.ndarray) else nimg
        if not isinstance(nimg, np.ndarray): sc["nimg"] = (nw_, npd)
        x0 = 140; ybase = 700
        if "limg" in sc:
            li, lp = sc["limg"]; li = to_np(li) if not isinstance(li, np.ndarray) else li; sc["limg"] = (li, lp)
            blend(layer, li, x0 + 6 - lp, ybase - 70 - lp + dy, q * 0.9)
        blend(layer, tw_, x0 - tp, ybase - tp + dy, q)
        qn = ease_out((t - sc["t_in"] - 0.55) / 0.8)
        blend(layer, nw_, W - 150 - nw_.shape[1] + npd, ybase + 10 - npd, qn * 0.85)
        return layer

    # ---------- look global (luz de pôr do sol + grão) e elementos de retenção
    LOOK = PLAN.get("look", {})
    yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32)
    INV_SUN = None
    if LOOK.get("sunset", 0) > 0:   # luz vazando do canto superior direito (laranja) e inferior esquerdo (violeta), em "screen"
        g1 = np.exp(-(((xx_ - W * 1.02) / 820) ** 2 + ((yy_ + 60) / 560) ** 2))[..., None] * np.array(GRAD[1], np.float32)
        g2 = np.exp(-(((xx_ + 80) / 640) ** 2 + ((yy_ - H * 1.05) / 480) ** 2))[..., None] * np.array(GRAD[3], np.float32)
        INV_SUN = (255 - np.clip((g1 + g2 * 0.85) * float(LOOK["sunset"]), 0, 255)).astype(np.uint16)
    FILM = (float(LOOK.get("halation", 0)), float(LOOK.get("bloom", 0))) if LOOK.get("halation", 0) or LOOK.get("bloom", 0) else None
    FILM_ALL = LOOK.get("film_on", "broll") == "all"   # padrão: só no B-roll (no rosto perto de parede branca a aura incomoda)
    _br = sorted([s_ for s_ in SCENES if s_["kind"] == "broll" and not s_.get("card")], key=lambda s_: s_["t_in"])
    for s1_, s2_ in zip(_br, _br[1:]):   # B-roll emendado em B-roll
        if abs(s2_["t_in"] - s1_["t_out"]) < .15 and s1_.get("xf", .22) > 0 and s2_.get("xf", .22) > 0 and not s1_.get("cut") and not s2_.get("cut") and not s2_.get("fx"): s1_["xfo"] = max(s1_["xf"], s2_["xf"])
    GRAIN = None; VIGM = None
    if LOOK.get("vig"):
        from grade_lut import vig_mask, VIG as VIG0
        VIGM = cv2.merge([vig_mask(W, H, dict(VIG0, **LOOK["vig"]))] * 3)
    SCRIM = np.clip((np.arange(H, dtype=np.float32) / H - .46) / .54, 0, 1)[:, None, None]; SCRIM = SCRIM * SCRIM * (3 - 2 * SCRIM); SCRIM = np.repeat(np.repeat(SCRIM, W, 1), 3, 2)
    if LOOK.get("grain", 0) > 0:
        _rg = np.random.default_rng(1)
        GRAIN = [_rg.normal(0, float(LOOK["grain"]) * 255, (H, W, 1)).astype(np.int16) for _ in range(4)]
    del yy_, xx_
    def screen_sun(fr):
        return fr if INV_SUN is None else (255 - ((255 - fr.astype(np.uint16)) * INV_SUN) // 255).astype(np.uint8)

    PIP_S = int(PLAN.get("pip_size", 400))
    _pm = rr_mask(PIP_S, PIP_S, 34)
    def _pip_frame():
        im = Image.new("RGBA", (PIP_S + 60, PIP_S + 60), (0, 0, 0, 0))
        sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).rounded_rectangle([30, 40, 30 + PIP_S, 40 + PIP_S], 34, fill=150)
        im = Image.composite(Image.new("RGBA", im.size, (0, 0, 0, 255)), im, sh.filter(ImageFilter.GaussianBlur(16)))
        ring = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(ring).rounded_rectangle([27, 27, 33 + PIP_S, 33 + PIP_S], 37,
                                                                                               outline=(255, 255, 255, 255), width=6)
        ra = np.asarray(ring)[..., 3:4].astype(np.float32) / 255
        col = grad_fill(im.height, im.width, [GRAD[0], GRAD[2], GRAD[3]]) if VICE else np.broadcast_to(np.array(LIME, np.float32), (im.height, im.width, 3))
        base_ = np.asarray(im).astype(np.float32); a0 = base_[..., 3:4] / 255
        out = np.zeros_like(base_); na = ra + a0 * (1 - ra)
        out[..., :3] = (col * ra + base_[..., :3] * a0 * (1 - ra)) / np.maximum(na, 1e-4); out[..., 3:4] = na * 255
        return out.astype(np.uint8)
    PIP_FRAME = _pip_frame()
    def draw_pip(fr, ar, a, pos):
        # recorte LARGO do frame SEM zoom: cabeça inteira + fones + ombros (feedback: rosto cortado/zoom exagerado)
        s = int(PLAN.get("pip_crop", 800)); fx, fy = PLAN.get("pip_center", FACE)   # pip_center: rosto na facecam da gameplay
        x0 = int(min(max(fx - s / 2, 0), W - s)); y0 = int(min(max(fy - s * 0.46, 0), H - s))
        crop = cv2.resize(ar[y0:y0 + s, x0:x0 + s], (PIP_S, PIP_S), interpolation=cv2.INTER_AREA)
        px = 58 if pos == "bl" else W - 58 - PIP_S; py = H - 64 - PIP_S + int((1 - a) * 40)
        blend(fr, PIP_FRAME, px - 30, py - 30, a)
        reg = fr[py:py + PIP_S, px:px + PIP_S].astype(np.float32)
        fr[py:py + PIP_S, px:px + PIP_S] = (reg + (crop.astype(np.float32) - reg) * _pm * a).astype(np.uint8)

    # ---------- PALCO (referência 1): fundo neutro + janela arredondada + navegação de capítulos + PiP sobreposto
    SX0, SY0, SX1, SY1 = 177, 63, 1866, 1017          # janela (proporções da referência)
    SPW, SPH = 384, 346; SPX, SPY = 18, H - 21 - SPH   # PiP do apresentador, sobrepondo o canto da janela
    def _stage_static():
        yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32) / np.float32([H, W])[:, None, None]
        if DARK and PLAN.get("stage_outer", "light") == "dark":
            outer = BG.astype(np.float32) * 0.8 if PAL.get("stage_win") else (18 + 0 * yy_)[..., None] * np.ones(3, np.float32)
        else: outer = (np.float32([236, 238, 243]) * (1 - yy_[..., None]) + np.float32([247, 247, 249]) * yy_[..., None])
        if DARK and PAL.get("stage_win"):   # janela com as cores do tema: palette.stage_win [topo, base] + stage_glow
            c0, c1 = [np.float32(hex2rgb(c)) for c in PAL["stage_win"]]
            win = c0 * (1 - yy_[..., None]) + c1 * yy_[..., None]
            gl = np.float32(hex2rgb(PAL.get("stage_glow", "#0AC8B9")))
            win += np.exp(-(((xx_ - 0.55) / 0.40) ** 2 + ((yy_ - 1.05) / 0.28) ** 2))[..., None] * gl * 0.28
            win += np.exp(-(((xx_ - 0.0) / 0.30) ** 2 + ((yy_ - 0.0) / 0.35) ** 2))[..., None] * gl * 0.08
        elif DARK:   # janela azul-marinho com brilho violeta embaixo
            win = np.float32([10, 14, 66]) * (1 - yy_[..., None]) + np.float32([26, 14, 88]) * yy_[..., None]
            win += np.exp(-(((xx_ - 0.55) / 0.35) ** 2 + ((yy_ - 1.0) / 0.25) ** 2))[..., None] * np.float32([60, 30, 120])
        else:      # janela clara com "mesh" pastel (pêssego, rosa, azul)
            win = np.ones((H, W, 3), np.float32) * np.float32([247, 244, 238])
            for (cx, cy, col, r) in ((0.05, 0.05, (250, 222, 170), 0.45), (0.98, 0.0, (250, 214, 222), 0.4), (0.95, 1.0, (190, 214, 244), 0.5)):
                g = np.exp(-(((xx_ - cx) / r) ** 2 + ((yy_ - cy) / r) ** 2))[..., None]
                win = win * (1 - g * 0.85) + np.float32(col) * g * 0.85
        m = np.zeros((H, W), np.float32); m[SY0:SY1, SX0:SX1] = rr_mask(SX1 - SX0, SY1 - SY0, 40)[..., 0]
        sh = cv2.GaussianBlur(np.roll(m, 18, 0), (0, 0), 28) * 0.28
        img = outer * (1 - sh[..., None]) + 0
        img = img * (1 - m[..., None]) + win * m[..., None]
        edge = np.clip(m - cv2.erode(m, np.ones((3, 3), np.uint8)), 0, 1)[..., None]   # fio de luz na borda
        if CARD_OUT is not None:   # borda na cor do contorno do tema (ex.: dourado hextech), um pouco mais grossa
            edge = np.clip(m - cv2.erode(m, np.ones((5, 5), np.uint8)), 0, 1)[..., None]
            img = img * (1 - edge * 0.9) + np.float32(CARD_OUT) * edge * 0.9
        else:
            img = img * (1 - edge * 0.5) + 255 * edge * 0.5 * (0.15 if not DARK else 0.25)
        pm_ = rr_mask(SPW, SPH, 26)
        shp = np.zeros((H, W), np.float32); shp[SPY:SPY + SPH, SPX:SPX + SPW] = pm_[..., 0]
        return np.clip(img, 0, 255).astype(np.uint8), pm_, cv2.GaussianBlur(np.roll(shp, 14, 0), (0, 0), 22)[..., None] * 0.45
    STAGE_IMG = STAGE_PM = STAGE_PSH = None
    CHS = [(mt(float(c[0])), str(c[1])) for c in PLAN.get("chapters", [])]
    _nav_cache = {}
    def _nav_label(i, name, on):
        k = (i, on)
        if k not in _nav_cache:
            name = re.sub(r"^Miss[aã]o \d+:\s*", "", name)
            f = F(20, 640 if on else 520); txt = (name[:24] + "…") if len(name) > 25 else name
            w_ = int(text_w(txt, f)) + 46; im = Image.new("RGBA", (w_, 34), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            col = (INK if on else MUTED) + (255,)
            d.ellipse([2, 5, 26, 29], outline=col, width=2, fill=((tuple(LIME) + (255,)) if on else None))
            d.text((14, 17), str(i + 1), font=F(14, 700), fill=((20, 20, 20, 255) if on else col), anchor="mm")
            d.text((36, 17), txt, font=f, fill=col, anchor="lm"); _nav_cache[k] = to_np(im)
        return _nav_cache[k]
    def draw_stage_nav(fr, t, a):
        if len(CHS) < 2: return
        cur = max([i for i, (ct, _) in enumerate(CHS) if ct <= t + 1e-3] or [0])
        lo = max(0, min(cur - 1, len(CHS) - 5)); show = list(range(lo, min(len(CHS), lo + 5)))
        imgs = [_nav_label(i, CHS[i][1], i == cur) for i in show]; gap = 34; bw = 200
        tw = sum(max(bw, im.shape[1]) for im in imgs) + gap * (len(imgs) - 1); x = (W - tw) // 2; y = SY0 + 30
        for i, im in zip(show, imgs):
            cw = max(bw, im.shape[1]); blend(fr, im, x, y, a)
            t0c = CHS[i][0]; t1c = CHS[i + 1][0] if i + 1 < len(CHS) else VID_DUR
            prog = 1.0 if i < cur else (0.0 if i > cur else min(1, max(0, (t - t0c) / max(1, t1c - t0c))))
            by = y + 40; base_c = np.float32(LINE); hi_c = np.float32(LIME)
            reg = fr[by:by + 4, x:x + cw].astype(np.float32); fr[by:by + 4, x:x + cw] = (reg + (base_c - reg) * a * 0.8).astype(np.uint8)
            px_ = int(cw * prog)
            if px_ > 0:
                reg = fr[by:by + 4, x:x + px_].astype(np.float32); fr[by:by + 4, x:x + px_] = (reg + (hi_c - reg) * a).astype(np.uint8)
            x += cw + gap
    def draw_stage_counter(fr, sc, a):
        s_ = f"{sc['num']:02d} / {N_MAIN:02d}"; f = F(20, 640); w_ = int(text_w(s_, f)) + 44
        im = ss_draw(w_, 40, lambda dd, ss: dd.rounded_rectangle([0, 0, w_ * ss - 1, 40 * ss - 1], 20 * ss,
                     fill=((14, 18, 60, 235) if DARK else (20, 22, 40, 230))))
        ImageDraw.Draw(im).text((w_ / 2, 21), s_, font=f, fill=(240, 242, 255, 255), anchor="mm")
        blend(fr, to_np(im), SX1 - 36 - w_, SY1 - 36 - 40, a)
    def draw_stage_pip(fr, ar, a):
        fx, fy = PLAN.get("pip_center") or (EYES if "EYES" in globals() else FACE)
        cw = int(PLAN.get("pip_crop", 800)) * 1.05; ch = cw * SPH / SPW
        x0 = int(min(max(fx - cw / 2, 0), W - cw)); y0 = int(min(max(fy - ch * 0.58, 0), H - ch))   # folga acima da cabeça
        crop = cv2.resize(ar[y0:y0 + int(ch), x0:x0 + int(cw)], (SPW, SPH), interpolation=cv2.INTER_AREA)
        dxp = int((1 - ease_out(a)) * -120)   # entra deslizando da esquerda (com rastro)
        if a < 1 and MBLUR: crop = _mblur(crop, 18 * (1 - a), 0)
        x = SPX + dxp
        sh = np.roll(STAGE_PSH, dxp, 1); fr[:] = (fr.astype(np.float32) * (1 - sh * a)).astype(np.uint8)
        xa, xb = max(0, x), min(W, x + SPW)
        if xb <= xa: return
        reg = fr[SPY:SPY + SPH, xa:xb].astype(np.float32); m = STAGE_PM[:, xa - x:xb - x] * a
        fr[SPY:SPY + SPH, xa:xb] = (reg + (crop[:, xa - x:xb - x].astype(np.float32) - reg) * m).astype(np.uint8)
    def whip(fr_a, fr_b, p, direction=1):
        """Whip pan: A sai, B entra de lado, com borrão direcional forte no meio do movimento."""
        e = ease_io(p); off = int(round(e * W)) * direction
        out = np.empty_like(fr_a)
        if direction > 0:
            out[:, :W - off] = fr_a[:, off:]; out[:, W - off:] = fr_b[:, :off]
        else:
            o = -off; out[:, o:] = fr_a[:, :W - o]; out[:, :o] = fr_b[:, W - o:]
        L = int(160 * np.sin(np.pi * p))
        return cv2.blur(out, (L, 1)) if L >= 3 else out

    def star_img(on, s=66):
        def dr(dd, ss):
            R, r = s * ss * 0.48, s * ss * 0.2; c = s * ss / 2
            pts = [(c + (R if k % 2 == 0 else r) * np.sin(k * np.pi / 5), c - (R if k % 2 == 0 else r) * np.cos(k * np.pi / 5)) for k in range(10)]
            if on: dd.polygon(pts, fill=(255, 255, 255, 255), outline=(10, 6, 16, 255), width=4 * ss)
            else: dd.polygon(pts, fill=(20, 12, 30, 150), outline=(255, 255, 255, 120), width=3 * ss)
        return to_np(ss_draw(s, s, dr))
    STAR_ON, STAR_OFF = star_img(True), star_img(False)
    def draw_stars(fr, sc, t, a):
        n = int(sc.get("n", 5)); ev_ = sorted((mt(ts), k) for ts, k in sc.get("lit", []))
        cur, prev, tc = 0, 0, -9
        for ts, k in ev_:
            if t >= ts: prev, cur, tc = cur, k, ts
        blink = t - tc < 1.5 and int((t - tc) * 7) % 2 == 1
        lo, hi = min(prev, cur), max(prev, cur)
        x0 = W - 64 - n * 72; y0 = 54
        for i in range(n):
            on = i < cur
            if lo <= i < hi and blink: on = not on
            blend(fr, STAR_ON if on else STAR_OFF, x0 + i * 72, y0, a)
        if sc.get("label"):
            if "lab_img" not in sc:
                fl = FT(MONO, 22, 600); lab = sc["label"]
                def drl(d, x, y, col): d.text((x, y + 22), lab, font=fl, fill=col or (255, 255, 255, 230), anchor="ls")
                li, lp = soft_shadow_text((int(fl.getlength(lab)) + 10, 30), drl, 160, 5); sc["lab_img"] = (to_np(li), lp)
            li, lp = sc["lab_img"]; blend(fr, li, W - 64 - li.shape[1] + lp, y0 + 74 - lp, a)

    def stinger_img(sc):
        st = sc.get("style", "wasted")
        cols = [(255, 96, 96), (214, 24, 40), (120, 8, 20)] if st == "wasted" else [GRAD[0], GRAD[1], GRAD[2]]
        arr, pad = neon_text(sc.get("text", "WASTED").upper(), FT(DISPLAY or FONT, int(sc.get("size", 230))), "grad", stroke=9,
                             glow=(cols[1] if st == "wasted" else GRAD[1]), glow_r=(14, 46), cols=cols)
        im = Image.fromarray(rgba8(arr))
        if sc.get("sub"):
            fs = F(44, 800); w2 = max(im.width, int(fs.getlength(sc["sub"].upper())) + 80)
            im2 = Image.new("RGBA", (w2, im.height + 70), (0, 0, 0, 0)); im2.alpha_composite(im, ((w2 - im.width) // 2, 0))
            ImageDraw.Draw(im2).text((w2 / 2, im.height - pad + 40), sc["sub"].upper(), font=fs, fill=(255, 255, 255, 240), anchor="mm",
                                     stroke_width=3, stroke_fill=(10, 6, 16, 255))
            im = im2
        return to_np(im)
    def draw_stinger(fr, sc, t):
        a = min(ease_io((t - sc["t_in"]) / 0.12), 1 - ease_io((t - (sc["t_out"] - 0.3)) / 0.3))
        if a <= 0: return fr
        if "st_img" not in sc: sc["st_img"] = stinger_img(sc)
        f32 = fr.astype(np.float32)
        if sc.get("style", "wasted") == "wasted":
            g = f32.mean(2, keepdims=True); eff = np.clip(g * np.array([1.05, 0.9, 0.9], np.float32) * 0.82, 0, 255)
        else: eff = f32 * 0.5
        fr = (f32 * (1 - a) + eff * a).astype(np.uint8)
        img = sc["st_img"]; s_ = 1.22 - 0.22 * ease_out((t - sc["t_in"]) / 0.32)
        im2 = cv2.resize(img, None, fx=s_, fy=s_, interpolation=cv2.INTER_LINEAR) if s_ > 1.001 else img
        blend(fr, im2, (W - im2.shape[1]) // 2, int(H * 0.47) - im2.shape[0] // 2, a)
        return fr

    def phone_assets(sc):
        pw, ph = 420, 700
        def body(dd, ss):
            dd.rounded_rectangle([0, 0, pw * ss - 1, ph * ss - 1], 56 * ss, fill=(14, 10, 22, 250), outline=(70, 56, 96, 255), width=5 * ss)
            dd.rounded_rectangle([16 * ss, 16 * ss, (pw - 16) * ss, (ph - 16) * ss], 44 * ss, fill=(26, 18, 40, 255))
            dd.rounded_rectangle([(pw / 2 - 56) * ss, 26 * ss, (pw / 2 + 56) * ss, 50 * ss], 12 * ss, fill=(6, 4, 10, 255))
        im = ss_draw(pw, ph, body); d = ImageDraw.Draw(im)
        d.text((44, 92), sc.get("app", "Feed"), font=F(30, 800), fill=tuple(GRAD[2]) + (255,), anchor="lm")
        d.text((pw - 44, 92), sc.get("clock", "14:00"), font=F(24, 600), fill=(220, 210, 235, 255), anchor="rm")
        d.line([(36, 124), (pw - 36, 124)], fill=(90, 70, 120, 255), width=2)
        bubbles = []
        for it in sc.get("msgs", []):
            fr_, tx = it.get("from", ""), it["text"]; f = F(27, 560); lines = wrap(tx, f, pw - 120)[:4]
            bh = 54 + 36 * len(lines); b = Image.new("RGBA", (pw - 64, bh), (0, 0, 0, 0)); bd = ImageDraw.Draw(b)
            bd.rounded_rectangle([0, 0, pw - 65, bh - 1], 22, fill=(44, 30, 66, 255))
            bd.text((22, 30), fr_, font=F(22, 800), fill=tuple(GRAD[1]) + (255,), anchor="lm")
            for i, l in enumerate(lines): bd.text((22, 66 + 36 * i), l, font=f, fill=(250, 246, 255, 255), anchor="lm")
            bubbles.append((mt(it["t"]), to_np(b)))
        return to_np(im), bubbles
    def draw_phone(fr, sc, t):
        if "ph" not in sc: sc["ph"] = phone_assets(sc)
        body_, bubbles = sc["ph"]
        e = ease_out((t - sc["t_in"]) / 0.5) * (1 - ease_io((t - (sc["t_out"] - 0.45)) / 0.45))
        if e <= 0: return
        px = W - 96 - body_.shape[1]; py = 150 + int((1 - e) * 760)
        blend(fr, body_, px, py, min(1, e * 1.4))
        y = py + 146; shown = [(tb, b) for tb, b in bubbles if t >= max(tb, sc["t_in"] + 0.4)]
        for tb, b in shown[-4:]:
            q = ease_out((t - max(tb, sc["t_in"] + 0.4)) / 0.35)
            blend(fr, b, px + 32, y + int((1 - q) * 30), q * min(1, e * 1.4)); y += b.shape[0] + 14

    rd = subprocess.Popen([FF, "-v", "error", "-i", os.path.join(S, "aroll.mp4"), "-vf", "scale=in_color_matrix=bt709:in_range=tv",
                           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, bufsize=W * H * 3 * 2)
    BEHIND = [s for s in SCENES if s["kind"] == "keyword" and s.get("behind")]; MAT = os.path.join(S, "aroll_matte.mp4"); rdm = None; mat_last = None
    if BEHIND and os.path.exists(MAT): rdm = subprocess.Popen([FF, "-v", "error", "-i", MAT, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, bufsize=960 * 540 * 4)
    targets = None
    if MODE == "preview":
        targets = sorted(float(v) for v in args.times.split(",")); os.makedirs(os.path.join(S, "preview"), exist_ok=True)
    else:
        wr = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", os.path.join(S, "mix.wav"), "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                               "-c:v", "libx264", "-preset", "medium", "-crf", "19" if LOOK.get("grain") else "17", *(["-maxrate", "20M", "-bufsize", "40M"] if LOOK.get("grain") else []), "-x264-params", "aq-mode=3" + (":deblock=-1,-1" if LOOK.get("grain") else ""), "-profile:v", "high",
                               "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                               "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", args.out], stdin=subprocess.PIPE)
    nF = int(round(TOTAL * FPS)); last = None; FB = W * H * 3
    # micro-dissolvência: nos microcortes (vício de vogal, pausa curta) a cabeça "pula" no meio da frase; uma dissolvência
    # de 3 quadros (0,1 s) esconde o pulo sem parecer transição. Cortes reais ficam secos (ou "cut_dissolve" quadros).
    MICRO_DIS = int(PLAN.get("micro_dissolve", 3)); CUT_DIS = int(PLAN.get("cut_dissolve", 0))
    cur_seg = -1; prev_last = None; dis_n = 0; dis_t0 = 0.0
    BIRD = None; EB_ = PLAN.get("easter_bird") or {}
    if EB_.get("file"):   # passarinho no canto superior direito, nos piados que sobreviveram aos cortes
        from bird_overlay import BirdOverlay
        bird_ch = [(mt(c["t0"]), mt(c["t0"]) + (c["t1"] - c["t0"])) for c in load_json(os.path.join(S, EB_["file"]))["chirps"]
                   if any(not g and a <= c["t0"] < b for a, b, g in TL)]
        BIRD = BirdOverlay(bird_ch); print(f"easter egg: {len(bird_ch)} piados em {len(BIRD.windows())} aparições")
    NEWS = None
    if PLAN.get("news_pops"):   # pop de notícia (lower third): {t, dur, tag, title, sub}
        from news_pop import NewsPop
        NEWS = NewsPop([dict(n, T=mt(n["t"])) for n in PLAN["news_pops"]], A)
    for fi in range(nF):
        t = fi / FPS
        in_gap = t < VID_DUR and TL[seg_index(t)][2] > 0
        if t < VID_DUR and not in_gap and seg_index(t) != cur_seg:
            si = seg_index(t); pi = si - 1; prev_last = None; dis_n = 0
            if cur_seg >= 0 and pi >= 0 and not TL[pi][2] and last is not None:
                removed = TL[si][0] - TL[pi][1]
                dis_n = MICRO_DIS if removed < 0.6 else CUT_DIS
                if dis_n > 0: prev_last = last.copy(); dis_t0 = OFFS[si]
            cur_seg = si
        buf = rd.stdout.read(FB) if (last is None or (t < VID_DUR and not in_gap)) else b""
        if len(buf) == FB:
            last = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            if rdm is not None:
                bm_ = rdm.stdout.read(960 * 540)
                if len(bm_) == 960 * 540: mat_last = np.frombuffer(bm_, np.uint8).reshape(540, 960)
        if prev_last is not None and dis_n > 0:
            k_ = int(round((t - dis_t0) * FPS))
            if 0 <= k_ < dis_n:
                q_ = ease_io((k_ + 1) / (dis_n + 1))
                last = (prev_last.astype(np.float32) * (1 - q_) + last.astype(np.float32) * q_).astype(np.uint8)
            else: prev_last = None
        is_target = targets is None or any(abs(t - tt) < 0.5 / FPS for tt in targets)
        if targets is not None and not is_target and t > targets[-1] + 0.1: break
        # B-roll: lê quadros sequencialmente mesmo nos frames que não serão salvos (render)
        brs = []
        for sc in SCENES:
            if sc["kind"] != "broll": continue
            if sc["t_in"] - sc["xf"] <= t < sc["t_out"] + sc.get("xfo", sc["xf"]):
                if targets is None or is_target:
                    img_ = sc["reader"].frame(t, targets is None)
                    if sc.get("card") and img_ is not None: img_ = [img_] + [r_.frame(t, targets is None) for r_ in sc["card_rd"]]
                    brs.append((sc, img_))
            elif t >= sc["t_out"] + sc.get("xfo", sc["xf"]):
                sc["reader"].close()
                for r_ in sc.get("card_rd", []): r_.close()
        if not is_target: continue
        base = screen_sun(punch(last, zoom_at(min(t, VID_DUR - 1e-3))))
        if VIGM is not None: base = cv2.multiply(base, VIGM, dtype=cv2.CV_8U)   # vinheta fixa no quadro: leva o olho para o centro
        if FILM and FILM_ALL: base = XP.film_look(base, *FILM)
        for sc in SCENES:   # "tone": o rosto perde a cor (ou escurece) e depois recupera
            if sc["kind"] != "tone" or not (sc["t_in"] <= t < sc["t_out"] + float(sc.get("fo", 1.2))): continue
            k_ = smooth((t - sc["t_in"]) / float(sc.get("fi", 1.2))) * (1 - smooth((t - sc["t_out"]) / float(sc.get("fo", 1.2))))
            if sc.get("bw"): base = XP.to_gray(base, k_ * float(sc["bw"]))
            if sc.get("dim"): base = cv2.convertScaleAbs(base, alpha=1 - k_ * float(sc["dim"]))
            if sc.get("vig") and VIGM is not None: base = cv2.multiply(base, 1 - (1 - VIGM) * (k_ * float(sc["vig"])), dtype=cv2.CV_8U)   # a luz fecha mais
        for sc in BEHIND:   # texto atrás da pessoa: desenha sobre o A-roll e recompõe a pessoa pela máscara
            if mat_last is None or not (sc["t_in"] <= t < sc["t_out"]): continue
            tx_ = base.copy(); sc["kin"].draw(tx_, t); z_ = zoom_at(min(t, VID_DUR - 1e-3)); m3 = cv2.resize(mat_last, (W, H), interpolation=cv2.INTER_LINEAR); m3 = punch(cv2.merge([m3] * 3), z_)[..., 0].astype(np.float32) / 255
            base = cv2.blendLinear(base, tx_, 1 - m3, m3)
        ar = base
        for sc, img in brs:
            if img is None: continue
            if sc.get("card"):
                if sc["t_in"] <= t < sc["t_out"]: base = XP.draw_cards(XP.bg_rgb(sc["card"].get("bg", "white"), PAL.get("text_bg", "#0E0E12")), img, sc["card"], t, sc["t_in"], sc["t_out"], W, H)
                continue
            img = kenburns(img, sc, t)
            if sc.get("bw"): img = XP.to_gray(img, 1 - smooth((t - sc["t_in"] - 0.35 * float(sc["bw"])) / max(0.1, 0.65 * float(sc["bw"]))))   # nasce em P&B e ganha cor
            if FILM: img = XP.film_look(img, *FILM)
            xf = sc["xf"]; tr_ = XP.TRANSITIONS.get(sc.get("fx"))
            if tr_ and (t - (sc["t_in"] - tr_[2])) / tr_[1] < 0: continue   # a transição ainda não começou
            a = 1.0 if xf == 0 else ease_io((t - (sc["t_in"] - xf)) / (2 * xf)) if "xfo" in sc else min(ease_io((t - (sc["t_in"] - xf)) / (2 * xf)), 1 - ease_io((t - (sc["t_out"] - xf)) / (2 * xf)))   # emendado no próximo B-roll: segura cheio, o rosto não vaza entre os dois
            if tr_ and t < sc["t_in"] - tr_[2] + tr_[1]:
                pv_ = next((s2 for s2 in SCENES if s2["kind"] == "text" and abs(s2["t_out"] - sc["t_in"]) < 0.3 and t >= s2["t_out"]), None)
                if pv_ is not None:   # sai direto da tela de texto, sem vazar o rosto
                    base = np.empty((H, W, 3), np.uint8); base[:] = pv_["bgc"]
                    for kn in pv_["kins"]: kn.draw(base, pv_["t_out"] - 0.01)
                    if "ovl" in pv_: XP.stamp_layer(base, pv_["ovl"], 1.0 + float(pv_["overlap"].get("drift", -0.019)) * (pv_["t_out"] - pv_["t_in"]))
                base = tr_[0](base, img, (t - (sc["t_in"] - tr_[2])) / tr_[1])
            elif tr_ and t < sc["t_out"] - xf: base = img.copy()
            elif sc.get("fx") == "whip" and sc["t_in"] - 0.15 <= t < sc["t_in"] + 0.15:   # whip pan na entrada
                base = whip(base, img, (t - sc["t_in"] + 0.15) / 0.3)
            elif sc.get("fx") == "whip" and sc.get("whip_out", True) and sc["t_out"] - 0.15 <= t < sc["t_out"] + 0.15:
                base = whip(img, base, (t - sc["t_out"] + 0.15) / 0.3)
            else:
                base = img.copy() if a >= 0.999 else (base.astype(np.float32) * (1 - a) + img.astype(np.float32) * a).astype(np.uint8)
            if sc.get("letterbox"):   # barras de cinema 2.39:1
                bh_ = int(138 * min(ease_io((t - sc["t_in"] + xf) / 0.35), 1 - ease_io((t - sc["t_out"]) / 0.3)))
                if bh_ > 0: base[:bh_] = 0; base[H - bh_:] = 0
            if sc.get("pip"):   # o rosto do criador continua num cartão no canto (retenção: a voz tem dono)
                pa = min(ease_out((t - sc["t_in"] - 0.1) / 0.35), 1 - ease_io((t - (sc["t_out"] - 0.2)) / 0.25))
                if pa > 0: draw_pip(base, screen_sun(last), pa, sc["pip"] if sc["pip"] in ("bl", "br") else "br")
            fx_ = sc.get("fx")
            if fx_ and sc["t_in"] - 0.03 <= t < sc["t_in"] + 0.28:
                k_ = max(0.0, 1 - (t - sc["t_in"] + 0.03) / 0.31)
                if fx_ == "flash":
                    b32 = base.astype(np.float32); base = (b32 + (np.array((255, 236, 246), np.float32) - b32) * k_ * 0.85).astype(np.uint8)
                elif fx_ == "glitch":
                    o_ = int(18 * k_) + 2; g_img = base.copy(); g_img[..., 0] = np.roll(base[..., 0], o_, 1); g_img[..., 2] = np.roll(base[..., 2], -o_, 1)
                    rs_ = np.random.default_rng(fi)
                    for _ in range(5):
                        y_ = int(rs_.integers(0, H - 60)); h_ = int(rs_.integers(10, 60)); g_img[y_:y_ + h_] = np.roll(g_img[y_:y_ + h_], int(rs_.integers(-60, 60)), 1)
                    base = g_img
        fr = base; darkness = 0.0
        for sc in SCENES:
            if not (sc["t_in"] - 0.01 <= t < sc["t_out"] + 0.6): continue
            if sc["kind"] in ("broll", "keyword", "stars", "phone", "text", "ui", "spot", "sub", "tone"): continue
            if sc["kind"] == "stinger":
                if t < sc["t_out"]: fr = draw_stinger(fr, sc, t)
                continue
            if sc["kind"] == "chapter" and sc.get("style") == "object":   # corte seco na entrada e na saída
                if t >= sc["t_out"]: sc["rdA"].close(); sc["rdB"].close(); continue
                if t < sc["t_in"]: continue
                open_ = t >= sc["kinT"].t0; im_ = (sc["rdB"] if open_ else sc["rdA"]).frame(t, targets is None)
                if open_: sc["rdA"].close()
                if im_ is not None: fr = XP.film_look(im_, *FILM) if FILM else im_.copy(); sc["kinT"].draw(fr, t); darkness = 0.0
                continue
            if sc["kind"] == "chapter":
                a = min(ease_io((t - sc["t_in"]) / 0.4), 1 - ease_io((t - sc["t_out"]) / 0.4))
                if a <= 0: continue
                layer = chapter_layer(sc, t, base)
                fr = layer if a >= 1 else (fr.astype(np.float32) * (1 - a) + layer.astype(np.float32) * a).astype(np.uint8)
                darkness = 0.0
                continue
            if sc["kind"] == "chip":
                a = 1.0 if t < sc["t_out"] else max(0.0, 1 - (t - sc["t_out"]) / 0.3)
                if a > 0: draw_els(fr, sc["els"], t, a)
                continue
            if sc["kind"] == "full":
                a = min(ease_io((t - sc["t_in"]) / 0.32), 1 - ease_io((t - sc["t_out"]) / 0.32))
                if a <= 0: continue
                if is_stage(sc):   # palco da referência 1
                    if STAGE_IMG is None: STAGE_IMG, STAGE_PM, STAGE_PSH = _stage_static()
                    layer = STAGE_IMG.copy(); draw_stage_nav(layer, t, ease_out((t - sc["t_in"] - 0.1) / 0.4))
                    draw_els(layer, sc["els"], t, 1.0); draw_stage_counter(layer, sc, ease_out((t - sc["t_in"] - 0.2) / 0.4))
                    draw_stage_pip(layer, screen_sun(last), min(1.0, max(0.0, (t - sc["t_in"] - 0.1) / 0.45)))
                    enter = sc.get("enter", PLAN.get("stage_enter", "whip"))
                    if enter == "whip" and t < sc["t_in"] + 0.3: fr = whip(base, layer, (t - sc["t_in"]) / 0.3)
                    elif enter == "whip" and sc["t_out"] <= t < sc["t_out"] + 0.3: fr = whip(layer, base, (t - sc["t_out"]) / 0.3)
                    elif enter == "whip" and t >= sc["t_out"] + 0.3: continue
                    else: fr = layer if a >= 1 else (base.astype(np.float32) * (1 - a) + layer.astype(np.float32) * a).astype(np.uint8)
                    darkness = 1.0 if not DARK else 0.0
                    continue
                layer = BG.copy(); draw_els(layer, sc["els"], t, 1.0); progress_bar(layer, sc, t, 1.0)
                fr = layer if a >= 1 else (base.astype(np.float32) * (1 - a) + layer.astype(np.float32) * a).astype(np.uint8)
                darkness = min(1, max(0, (a - 0.35) / 0.4))
            elif sc["kind"] == "split":
                e = ease_io((t - sc["t_in"]) / 0.55) * (1 - ease_io((t - sc["t_out"]) / 0.55))
                if e <= 0: continue
                dx, dy_ = int(round(cx_ * e)), int(round(cy_ * e)); dw, dh = int(round(W + (cw_ - W) * e)), int(round(H + (ch_ - H) * e))
                if e >= 0.999: dx, dy_, dw, dh = cx_, cy_, cw_, ch_
                sw = min(W, int(round(H * dw / dh))); scx = 960 + (FACE[0] - 960) * e
                sx = int(min(max(scx - sw / 2, 0), W - sw))
                vid = cv2.resize(base[:, sx:sx + sw], (dw, dh), interpolation=cv2.INTER_AREA)
                layer = BG.copy(); blend(layer, sh_np, cx_ - sh_pad, cy_ - sh_pad, e ** 2)
                m = CARD_MASK if CARD_MASK.shape[:2] == (dh, dw) else (rr_mask(dw, dh, 30 * e) if e > 0.02 else np.ones((dh, dw, 1), np.float32))
                reg = layer[dy_:dy_ + dh, dx:dx + dw].astype(np.float32)
                layer[dy_:dy_ + dh, dx:dx + dw] = (reg + (vid.astype(np.float32) - reg) * m).astype(np.uint8)
                if CARD_OUT is not None and e > 0.05:   # contorno do card de vídeo na cor do tema
                    m2 = m[..., 0] if m.ndim == 3 else m
                    ring = np.clip(m2 - cv2.erode(m2.astype(np.float32), np.ones((5, 5), np.uint8)), 0, 1)[..., None] * min(1.0, e * 1.5)
                    reg = layer[dy_:dy_ + dh, dx:dx + dw].astype(np.float32)
                    layer[dy_:dy_ + dh, dx:dx + dw] = (reg * (1 - ring) + np.float32(CARD_OUT) * ring).astype(np.uint8)
                a_el = 1 - ease_io((t - (sc["t_out"] - 0.25)) / 0.25)
                draw_els(layer, sc["els"], t, a_el); progress_bar(layer, sc, t, a_el)
                fr = layer; darkness = min(1, max(0, (e - 0.55) / 0.35))
        for sc in SCENES:
            if not (sc["t_in"] <= t < sc["t_out"]): continue
            if sc["kind"] == "text":
                fr = np.empty((H, W, 3), np.uint8); fr[:] = sc["bgc"]; darkness = 1.0 if sum(sc["bgc"]) > 420 else 0.0
                if "ovl" in sc: XP.stamp_layer(fr, sc["ovl"], 1.0 + float(sc["overlap"].get("drift", -0.019)) * (t - sc["t_in"]))
                for kn in sc["kins"]: kn.draw(fr, t)
            elif sc["kind"] == "ui":
                if sc.get("bg"): fr = np.empty((H, W, 3), np.uint8); fr[:] = XP.bg_rgb(sc["bg"], PAL.get("text_bg", "#0E0E12"))
                else: fr = (cv2.GaussianBlur(fr, (0, 0), 14).astype(np.float32) * 0.5).astype(np.uint8)   # sobre a imagem: fundo desfocado e escuro
                sc["uio"].draw(fr, t)
            elif sc["kind"] == "spot": fr = XP.spot(fr, sc, t, sc["t_in"], sc["t_out"])
        covered = any((s["kind"] in ("chapter", "full", "split", "stinger") and s["t_in"] - 0.05 <= t < s["t_out"] + 0.3)
                      or (s["kind"] in ("text", "ui") and s["t_in"] <= t < s["t_out"]) for s in SCENES)
        for sc in SCENES:   # "scrim": o rodapé escurece de leve enquanto o texto está na tela (legível sobre roupa clara)
            if sc["kind"] == "keyword" and sc.get("scrim") and not covered and sc["t_in"] - .6 <= t < sc["t_out"] + .7:
                fr = cv2.multiply(fr, 1 - SCRIM * (smooth((t - sc["t_in"] + .6) / 1.1) * (1 - smooth((t - sc["t_out"] + .3) / 1.0)) * float(sc["scrim"])), dtype=cv2.CV_8U)
        for sc in SCENES:
            if sc["kind"] == "keyword" and sc["t_in"] <= t < sc["t_out"] and not covered and not sc.get("behind"): draw_keyword(fr, sc, t)
        if fr is base or fr is ar: fr = fr.copy()
        for sc in SCENES:
            if sc["kind"] == "stars" and sc["t_in"] <= t < sc["t_out"] + 0.3 and not covered:
                draw_stars(fr, sc, t, min(ease_out((t - sc["t_in"]) / 0.3), 1 - ease_io((t - sc["t_out"]) / 0.3)))
            if sc["kind"] == "phone" and sc["t_in"] <= t < sc["t_out"] and not covered: draw_phone(fr, sc, t)
        for sc in SCENES:
            if sc["kind"] == "sub" and sc["t_in"] <= t < sc["t_out"]: sc["subo"].draw(fr, t)
        if END_CARD and t >= VID_DUR - 0.35:
            if ENDIMG is None: ENDIMG = end_card()
            a = ease_io((t - (VID_DUR - 0.35)) / 0.35)
            fr = (fr.astype(np.float32) * (1 - a) + ENDIMG.astype(np.float32) * a).astype(np.uint8); darkness = max(darkness, a)
        if t < VID_DUR: draw_caption(fr, t, darkness)
        if NEWS is not None and t < VID_DUR: NEWS.draw(fr, t)
        if BIRD is not None and t < VID_DUR: BIRD.draw(fr, t)
        if PLAN.get("fade_out") and t > TOTAL - float(PLAN["fade_out"]): fr = cv2.convertScaleAbs(fr, alpha=1 - smooth((t - (TOTAL - float(PLAN["fade_out"]))) / max(.1, float(PLAN["fade_out"]) - .25)))
        if PLAN.get("fade_in") and t < float(PLAN["fade_in"]): fr = cv2.convertScaleAbs(fr, alpha=smooth(t / float(PLAN["fade_in"])))
        if GRAIN is not None: fr = np.clip(fr.astype(np.int16) + GRAIN[fi % 4], 0, 255).astype(np.uint8)
        if targets is not None:
            cv2.imwrite(os.path.join(S, "preview", f"pv_{t:07.2f}.jpg"), cv2.cvtColor(fr, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
        else:
            wr.stdin.write(np.ascontiguousarray(fr).tobytes())
        if fi % 600 == 0: print(f"frame {fi}/{nF}", flush=True)
    rd.stdout.close(); rd.kill()
    if targets is None: wr.stdin.close(); wr.wait()
    print("done")
