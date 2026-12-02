r"""Motor de sound design: escolhe e prepara SFX pelo contexto (biblioteca medida por sfx_index.py).

Usado por pipeline.py (horizontal), reel_mix.py (vertical) e sfx_plan.py. Também serve de busca:
  & $PY sfx_design.py "chuva noite" --role ambience [--dur 8] [--n 6]
  & $PY sfx_design.py "carro passagem" --role foley
Ideias centrais:
- nível por LOUDNESS em relação à voz (LU), não por pico: um whoosh e um grave com o mesmo número soam iguais;
- ambiente em loop pela janela mais estável, com recorte de 1,5–4 kHz (a faixa da fala) e ducking pela voz;
- variação: o mesmo arquivo não volta enquanto houver irmão equivalente; arquivo com vários golpes usa um golpe de cada vez;
- veto: brilhante, com fala, estourado, origem incerta, meme/jogo e vozes só entram se forem pedidos pelo nome.
"""
import argparse, json, os, re, subprocess, sys, unicodedata
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
C = cfg(); FF = C["ffmpeg"]; A = C["assets"]; LIB = os.path.join(A, "sfx_library.json"); SR = 48000
VETO = ("brilhante", "fala/canto", "parece música", "estourado", "origem incerta", "muito baixo", "ambiente agudo", "ambiente irregular", "compilação")
RISK = re.compile(r"epidemic|\bES_|dragon ball|anime|waaahooo|shiivastuff|finessem|y2mate|spongebob|minecr|pokemon|creeper|nether|eshop|apple pay|villager|naruto|lightsaber|sharingan|mog sound|hes bac|cant stop|lonely|vine boom|enen-no|jaegar|getmp3|ezmp3|onlymp3|MP3_160K|youtube", re.I)
def norm(s): return unicodedata.normalize("NFKD", str(s).lower()).encode("ascii", "ignore").decode()
_L = None
def library():
    global _L
    if _L is None:
        _L = [i for i in json.load(open(LIB, encoding="utf-8"))["items"] if os.path.exists(i["path"])] if os.path.exists(LIB) else []
        from sfx_index import tags_of
        for i in _L:
            i["ntags"] = {norm(t) for t in tags_of(i["rel"], i["role"], [], i["dur"])}; i["walla"] = bool(i["ntags"] & {"multidao", "conversa", "restaurante", "mercado", "plateia", "cafeteria", "metro"})   # burburinho: fala é esperada
            if i["role"] == "ambience" and i["stat"] > 9: i["role"] = "foley"                         # trovoada longa não é cama
            if i["role"] in ("ui", "game") and i["centroid"] > 3500: i["flags"].append("brilhante")
            if RISK.search(i["rel"]) and not any(f.startswith("origem") for f in i["flags"]): i["flags"].append("origem incerta (obra de terceiros)")
            if re.search(r"shimmer|shine|glitter", i["rel"], re.I) and "brilhante" not in i["flags"]: i["flags"].append("brilhante")   # o usuário reprovou "brilho"
    return _L
def allowed(i, risky=False, bright=False):
    for f in i["flags"]:
        if bright and f.startswith(("brilhante", "ambiente agudo")): continue
        if i["role"] == "ambience" and f.startswith(("ambiente irregular", "ambiente agudo")): continue   # penalizado na nota, tratado por janela/passa-baixa
        if f.startswith("fala/canto") and i["role"] == "ambience" and i["walla"]: continue                  # entra abafado (lp) para não virar palavra
        if f.startswith("compilação"): continue                                                            # usa recorte
        if f.startswith("origem incerta") and risky: continue
        if f.startswith(VETO): return False
    return True
def search(tags="", role=None, dur=None, energy=None, n=5, avoid=(), risky=False, bright=False, name=None, need=1):
    """Melhores sons para um contexto. energy 0..1 = suave..pesado (só para whoosh/hit). avoid = caminhos já usados (penalizados)."""
    want = {norm(t) for t in (tags.split() if isinstance(tags, str) else tags)}; roles = {role} if isinstance(role, str) else set(role or ()); out = []
    for i in library():
        if roles and i["role"] not in roles: continue
        if not roles and i["role"] in ("meme", "game"): continue
        if "dup" in i or not allowed(i, risky, bright): continue
        if name and norm(name) not in norm(i["rel"]): continue
        have = {norm(t) for t in i["tags"]}; hit = len(want & have)
        if want and hit < min(need, len(want)): continue
        s = 3.0 * hit / max(1, len(want)) + .6 * hit / max(1, len(have)) + 1.5 * len(want & i["ntags"]) / max(1, len(want))   # o nome vale mais que o palpite da rede
        if i["role"] == "ambience":
            s -= .08 * i["stat"] + (.6 if i["walla"] else 2.2) * i["speech"] + .02 * max(0, i["mid"] - 35) + (.5 if not i["loop"] else 0) + (.4 if any(f.startswith("ambiente agudo") for f in i["flags"]) else 0)
        elif dur:
            useful = (i["events"][0][1] - i["events"][0][0]) if i["events"] else i["off"] - i["on"]; s -= .7 * abs(np.log2(max(.08, useful) / dur))
        if energy is not None: s -= 1.4 * abs(min(1, i["low"] / 75) - energy)
        if i["role"] == "riser": s += .6 * i["rise"]
        s -= 1.6 * sum(p == i["path"] for p in avoid) + .004 * max(0, i["centroid"] - 2200) / 10
        out.append((round(float(s), 2), i))
    out.sort(key=lambda x: (-x[0], x[1]["rel"])); return out[:n]

# ------------------------------------------------------------------ áudio
def load(p, af=None, start=0.0, t=None):
    cmd = [FF, "-nostdin", "-v", "error", "-ss", f"{start:.3f}"] + (["-t", f"{t:.3f}"] if t else []) + ["-i", p, "-vn", "-ac", "2", "-ar", str(SR)] + (["-af", af] if af else []) + ["-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
def kw(x):
    n = len(x); X = np.fft.rfft(x, axis=0); f = np.fft.rfftfreq(n, 1 / SR)[:, None]; g = (f ** 2 / (f ** 2 + 60 ** 2)) * (1 + .58 * (f ** 2 / (f ** 2 + 1700 ** 2))); return np.fft.irfft(X * g, n, axis=0)
def momentary(x, win=.4):
    """Maior loudness momentânea (aprox. LUFS) — o que o ouvido julga num golpe."""
    if len(x) < 64: return -90.0
    y = (kw(x) ** 2).sum(1); m = min(len(y), int(win * SR)); cs = np.cumsum(np.r_[0.0, y]); return float(10 * np.log10(((cs[m:] - cs[:-m]) / int(win * SR)).max() + 1e-12) - .69)
def steady(x):
    if len(x) < SR: return momentary(x)
    y = (kw(x) ** 2).sum(1); m = int(.4 * SR); b = y[: len(y) // m * m].reshape(-1, m).mean(1); return float(10 * np.log10(np.median(b) + 1e-12) - .69)
def fades(y, fi, fo):
    a, b = min(len(y), int(fi * SR)), min(len(y), int(fo * SR))
    if a: y[:a] *= (np.sin(np.linspace(0, np.pi / 2, a)) ** 1)[:, None].astype(np.float32)
    if b: y[-b:] *= np.cos(np.linspace(0, np.pi / 2, b))[:, None].astype(np.float32)
    return y
def chain(ev):
    af = []
    if ev.get("reverse"): af.append("areverse")
    if ev.get("speed"): af += [f"asetrate={SR}*{float(ev['speed']):.4f}", f"aresample={SR}"]   # muda tom e duração juntos (0,8 = mais grave)
    af.append(f"highpass=f={ev.get('hp', 30)}")
    if ev.get("lp"): af += [f"lowpass=f={ev['lp']}", f"lowpass=f={ev['lp']}"]
    if ev.get("carve"): af.append(f"equalizer=f=2400:t=q:w=0.8:g={-abs(float(ev['carve']))}")
    if ev.get("room"): af.append({"small": "aecho=0.9:0.5:22|37:0.18|0.12", "big": "aecho=0.85:0.55:60|110|190:0.28|0.2|0.14"}[ev["room"]])
    return ",".join(af)
def keep(path, folder):
    """Copia o som usado para a pasta do vídeo (a biblioteca pode mudar de lugar depois)."""
    import shutil
    os.makedirs(folder, exist_ok=True); q = os.path.join(folder, os.path.basename(path))
    if not os.path.exists(q) and os.path.exists(path): shutil.copy2(path, q)
    return path if os.path.exists(path) else q
def item_of(path):
    b_ = os.path.basename(path).lower()
    if not os.path.exists(path): return next((i for i in library() if os.path.basename(i["path"]).lower() == b_), None)
    n_ = os.path.normcase(path); return next((i for i in library() if os.path.normcase(i["path"]) == n_), None)
def shot(ev, path, level):
    """Um SFX pronto: recorta o evento, normaliza o loudness momentâneo para `level` (LUFS) e devolve (áudio, amostra do alinhamento).
    ev: take (índice do golpe), st/dur, align onset|peak|end, lp, hp, carve, room, reverse, speed, pan, fi, fo."""
    it = item_of(path); st, en = ev.get("st"), None
    if st is None:
        if it and it["events"] and (len(it["events"]) > 1 and ev.get("take") is not None): e = it["events"][int(ev["take"]) % len(it["events"])]; st, en = max(0, e[0] - .015), e[1] + .12
        elif it: st, en = max(0, it["on"] - .015), it["off"] + .25
        else: st = 0.0
    d = ev.get("dur") or ((en - st) if en else None); y = load(path, chain(ev), st, d)
    if len(y) < 200: return None
    mx = float(ev.get("max", 6.0)); e_ = np.sqrt(np.convolve((y ** 2).mean(1), np.ones(480) / 480, "same")); al = ev.get("align", "onset"); pk = int(e_[: int(8 * SR)].argmax()) if al == "peak" else 0
    if len(y) > mx * SR: y = y[: int(max(mx * SR, pk + .9 * SR))]
    y = fades(y, float(ev.get("fi", .004)), float(ev.get("fo", min(.35, len(y) / SR * .4)))); y *= 10 ** ((level - momentary(y)) / 20); pkv = np.abs(y).max()
    if pkv > .85: y *= .85 / pkv
    if ev.get("pan"): p = float(ev["pan"]); th = (p + 1) * np.pi / 4; m = y.mean(1); y = np.stack([m * np.cos(th), m * np.sin(th)], 1) * 1.2 * .7 + y * .3
    on = int(np.argmax(e_ > .04 * e_.max())); return y.astype(np.float32), (pk if al == "peak" else len(y) if al == "end" else on)
def bed(ev, path, seconds, level):
    """Cama de ambiente: melhor janela, loop com crossfade equal-power, loudness estável em `level`, entrada e saída suaves."""
    it = item_of(path); w = ev.get("win") or (it and it["loop"]) or [0, 20]; lp = ev.get("lp") or (1700 if it and it["speech"] > .2 else 0) or (6500 if it and any(f.startswith("ambiente agudo") for f in it["flags"]) else None)
    y = load(path, chain(dict(ev, lp=lp, carve=ev.get("carve", 5), hp=ev.get("hp", 70))), w[0], w[1]); N = int(seconds * SR); xf = min(int(1.5 * SR), len(y) // 3)
    if len(y) < SR: return None
    out = np.zeros((N + xf, 2), np.float32); pos = 0; a = np.sin(np.linspace(0, np.pi / 2, xf))[:, None].astype(np.float32)
    while pos < N:
        s = y.copy(); s[-xf:] *= a[::-1]
        if pos: s[:xf] *= a
        L = min(len(s), len(out) - pos); out[pos:pos + L] += s[:L]; pos += len(y) - xf
    out = out[:N]; out *= 10 ** ((level - steady(out)) / 20); pkv = np.abs(out).max(); lim = 10 ** ((level + 16) / 20)   # segura picos isolados da cama (buzina, grito)
    if pkv > lim: e_ = np.maximum(np.abs(out).max(1), lim); out *= (lim / np.convolve(e_, np.ones(960) / 960, "same"))[:, None].clip(0, 1)
    return fades(out, float(ev.get("fi", .5)), float(ev.get("fo", .6)))
def voice_gate(v, hold=.35):
    """0..1: presença de voz suavizada (para abaixar camas e trilhas na fala)."""
    h = 960; n = len(v) // h + 1; p = np.pad(v, (0, n * h - len(v))).reshape(n, h); e = np.sqrt((p ** 2).mean(1)); th = max(1e-4, np.percentile(e, 95) * .09); on = (e > th).astype(np.float32); g = np.zeros(n, np.float32); cur = 0.0; rel = h / SR / hold
    for i in range(n): cur = min(1, cur + h / SR / .06) if on[i] else max(0, cur - rel); g[i] = cur
    return np.interp(np.arange(len(v)), np.arange(n) * h + h / 2, g).astype(np.float32)
def voice_level(x):
    """Loudness típica da fala no mix (mediana dos blocos falados): referência de todos os níveis."""
    y = (kw(x[: 180 * SR]) ** 2).sum(1); m = int(.4 * SR); b = 10 * np.log10(y[: len(y) // m * m].reshape(-1, m).mean(1) + 1e-12) - .69
    return float(np.median(b[b > np.percentile(b, 95) - 10])) if len(b) > 3 else -14.0
# transições do catálogo padrão -> família na biblioteca: (papel, energia 0..1, duração, LU base, tags)
FAMILY = {"sfx_whoosh_fast.mp3": ("whoosh", .55, .7, -13, ""), "sfx_whoosh_slow.mp3": ("whoosh", .35, 1.4, -15, ""), "sfx_whoosh_cine.mp3": ("whoosh", .7, 1.2, -13, ""), "sfx_whoosh_motion.mp3": ("whoosh", .45, .9, -13, ""), "sfx_quick_whoosh.mp3": ("whoosh", .35, .5, -14, ""), "sfx_simple_whoosh.mp3": ("whoosh", .3, .7, -15, ""),
          "sfx_whoosh_swipe.mp3": ("whoosh", .25, .5, -15, ""), "sfx_zoom_swoosh1.mp3": ("whoosh", .2, .6, -18, ""), "sfx_zoom_swoosh2.mp3": ("whoosh", .2, .6, -18, ""), "sfx_reveal.mp3": ("whoosh", .12, 1.0, -17, ""), "sfx_hit.mp3": ("hit", .85, .9, -9, ""), "sfx_impact_soft.mp3": ("hit", .7, .6, -12, ""), "sfx_cine_boom.mp3": ("hit", 1.0, 1.6, -9, "estrondo grave"), "sfx_sub_boom.mp3": ("hit", 1.0, 1.2, -9, "grave")}
def variant(name, gdb, recent, used):
    """Irmão da biblioteca para uma transição padrão, variando; None = fica o padrão aprovado (UI, digitação, riser-hit, SFX do projeto)."""
    fam = FAMILY.get(os.path.basename(name))
    if not fam: return None
    role, en, du, lu, tags = fam; pool = [i for _, i in search(tags, role, du, en, 12) if len(i["events"]) == 1 and i["dur"] < 9 and i["attack_ms"] < (900 if role == "whoosh" else 320)][:7]
    if not pool: return None
    pool.sort(key=lambda i: (recent.index(i["path"]) if i["path"] in recent else -1, used.get(i["path"], 0))); it = pool[0]
    recent.append(it["path"]); used[it["path"]] = used.get(it["path"], 0) + 1
    return it, lu + float(np.clip((gdb + 16) * .5, -4, 4))
# níveis em LU em relação à voz (momentâneo)
LEVELS = {"whoosh": -13, "transition": -14, "hit": -8, "riser": -13, "glitch": -14, "ui": -15, "foley": -12, "texture": -18, "magic": -14, "ambience": -23, "meme": -9, "game": -11}
def level_of(role, lu=None): return float(lu) if lu is not None else LEVELS.get(role, -13)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tags", nargs="?", default=""); ap.add_argument("--role"); ap.add_argument("--dur", type=float); ap.add_argument("--energy", type=float); ap.add_argument("--n", type=int, default=8); ap.add_argument("--name"); ap.add_argument("--risky", action="store_true"); ap.add_argument("--bright", action="store_true"); a = ap.parse_args()
    for s, i in search(a.tags, a.role, a.dur, a.energy, a.n, (), a.risky, a.bright, a.name):
        print(f"{s:5.2f} {i['role']:9s} {i['dur']:6.1f}s grave {i['low']:4.0f}% brilho {i['centroid']:5d}Hz golpes {len(i['events']):2d} fala {i['speech']:.2f} | {i['rel']} | {' '.join(i['tags'])[:70]} {i['flags'] or ''}")
