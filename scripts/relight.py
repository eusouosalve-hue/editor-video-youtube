r"""EXPERIMENTAL, só a pedido: o usuário reprovou o fundo recortado (2026-12-01). O padrão é grade_lut.py (global + vinheta).

Correção de cor com máscara da pessoa ("relight"): escurece o fundo claro, modela a luz no rosto e gera a máscara do fundo.

Serve para talking head gravado contra parede/cortina clara: o fundo vira um palco escuro e desfocado, a pele fica quente e o rosto
ganha volume. Rode depois do prepare.py (o áudio não muda) e antes do aroll.
uso: & $PY relight.py --work $W --test 40,250,400                     -> $W\check\relight.jpg (antes | depois | máscara)
     & $PY relight.py --work $W --part 0/2  (e 1/2, em paralelo)       -> pedaços; depois:
     & $PY relight.py --work $W --join 2                               -> source_graded.mp4 + matte_bg.mp4; meta.json aponta para o tratado
     & $PY relight.py --work $W --masks matte_old.mp4 --part 0/2       -> 2ª passada sem a rede: corrige mão rápida/microfone pela cor (copie
                                                                         antes matte_bg.mp4 para matte_old.mp4; também aceita --test)
A máscara (rembg, 5/s) só protege a pessoa de forma suave; a borda fina vem do próprio pixel (claro e neutro = fundo; pele nunca é
fundo), então cabelo e mãos rápidas não ganham halo. matte_bg.mp4 (branco = fundo) permite texto ATRÁS da pessoa ("behind": true).
Ajustes em plan.json -> "relight": {"bg": 0.20, "bg_tint": [0.92, 0.99, 1.05], "lift": 1.02, "warm": 0.025, "shape": 0.10, "glow": 0.42,
"sat": 0.94, "contrast": 1.08, "shoulder": 0.90, "shirt": 0.42, "fall": 0.62}
"""
import argparse, json, os, subprocess, sys, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--test", default=""); ap.add_argument("--mask-fps", type=float, default=5); ap.add_argument("--set", default="{}")
ap.add_argument("--masks", default="", help="matte_bg.mp4 de uma passada anterior: refaz o tratamento sem a rede, com a correção por cor"); ap.add_argument("--out-tag", default="")
ap.add_argument("--part", default="", help="i/n: processa só um pedaço"); ap.add_argument("--join", type=int, default=0); a = ap.parse_args()
C = cfg(); FF = C["ffmpeg"]; W = a.work; meta = json.load(open(os.path.join(W, "meta.json"), encoding="utf-8")); SRC = meta.get("src_before_relight") or meta["src_used"]; FPS = float(meta["fps"]); w, h = 1920, 1080
def packets(p): return subprocess.run([C["ffprobe"], "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip().strip(",")
if a.join:
    for nm, out in (("graded", "source_graded.mp4"), ("matte", "matte_bg.mp4")):
        lst = os.path.join(W, f"_{nm}.txt"); open(lst, "w").write("".join(f"file 'part_{nm}_{i}.mp4'\n" for i in range(a.join))); out = os.path.join(W, out)
        subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst] + (["-i", SRC, "-map", "0:v", "-map", "1:a"] if nm == "graded" else []) + ["-c", "copy", out], check=True, cwd=W); print(out, packets(out), "de", packets(SRC))
    meta["src_before_relight"] = SRC; meta["src_used"] = os.path.join(W, "source_graded.mp4"); json.dump(meta, open(os.path.join(W, "meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); sys.exit()
pl = json.load(open(os.path.join(W, "plan.json"), encoding="utf-8")) if os.path.exists(os.path.join(W, "plan.json")) else {}
P = {"bg": .20, "bg_tint": [.92, .99, 1.05], "lift": 1.02, "warm": .025, "shape": .10, "glow": .42, "sat": .94, "contrast": 1.08, "shoulder": .90, "shirt": .42, "fall": .62, "rb0": 5, "face_y": meta["face"][1] + 120, "face_x": meta["face"][0]}; P.update(pl.get("relight", {})); P.update(json.loads(a.set))
if not a.masks:
    from rembg import new_session, remove
    from PIL import Image
    S = new_session("u2net_human_seg")
def person(fr): return np.asarray(remove(Image.fromarray(cv2.resize(fr, (480, 270), interpolation=cv2.INTER_AREA)), session=S, only_mask=True), np.float32) / 255
def curve():
    """Filme: pé suave, meio quase reto, ombro que segura as altas luzes (a pele não estoura)."""
    x = np.linspace(0, 1, 256); k = P["contrast"]; y = x + (k - 1) * 1.6 * (x - .42) * np.clip(1 - ((x - .42) / .58) ** 2, 0, 1); y = y - .030 * np.exp(-((x - .10) / .10) ** 2)
    sh = .70; y = np.where(y > sh, sh + (1 - np.exp(-(y - sh) / (P["shoulder"] - sh))) * (P["shoulder"] - sh), y); return (np.clip(np.maximum.accumulate(y), 0, 1) * 255).astype(np.uint8)
LUT = curve(); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); hw, hh = w // 2, h // 2; HY = np.repeat(np.arange(hh, dtype=np.float32)[:, None] * 2, hw, 1)
GL = np.exp(-(((xx - P["face_x"]) / 560) ** 2 + ((yy - P["face_y"] * .95) / 470) ** 2)); VG = 1 - .55 * np.clip(((xx - w / 2) / 1250) ** 2 + ((yy - h * .47) / 800) ** 2, 0, 1)   # luz atrás da cabeça e vinheta
BGK = cv2.resize((P["bg"] * (1 + P["glow"] * 3.2 * GL) * VG).astype(np.float32), (480, 270)) * 1.2; TINT = P["bg_tint"]
SH = 1 + P["shape"] * np.clip((P["face_x"] - xx) / 420, -1, 1); FALL = np.clip(np.sqrt(((xx - P["face_x"]) / 640) ** 2 + ((yy - P["face_y"]) / 560) ** 2) - .42, 0, 1)
GAIN = ((P["lift"] * SH * (1 - P["fall"] * FALL))[..., None] * np.float32((1 + P["warm"], 1.0, 1 - P["warm"] * 1.3))).astype(np.float32)                    # volume, calor e queda de luz: mapa fixo
SATM = (P["sat"] * np.eye(3, dtype=np.float32) + (1 - P["sat"]) * np.tile(np.float32((.299, .587, .114)), (3, 1))).astype(np.float32); K5, K7, K9 = (np.ones((k, k), np.uint8) for k in (5, 7, 9))
def grade(fr, pm):
    """fr RGB uint8 1080p; pm = máscara da pessoa (0..1) 480x270. Devolve (tratado, máscara do fundo 960x540)."""
    f2 = cv2.resize(fr, (hw, hh), interpolation=cv2.INTER_AREA); r_, g_, b_ = cv2.split(f2); mx = cv2.max(cv2.max(r_, g_), b_).astype(np.float32); mn = cv2.min(cv2.min(r_, g_), b_).astype(np.float32)
    sat = (mx - mn) / (mx + 1); luma = cv2.cvtColor(f2, cv2.COLOR_RGB2GRAY).astype(np.float32); up = lambda m: cv2.resize(m, (hw, hh), interpolation=cv2.INTER_LINEAR); cl = lambda x: np.clip(x, 0, 1)
    core = cl((up(cv2.GaussianBlur(cv2.erode(pm, K5), (0, 0), 1.6)) - .25) / .55); near = up(cv2.GaussianBlur(cv2.dilate(pm, K7), (0, 0), 2.2)); soft = cl((up(cv2.GaussianBlur(pm, (0, 0), 1.4)) - .30) / .40)
    rb = r_.astype(np.float32) - b_.astype(np.float32); warm = cl((rb - P["rb0"]) / 6); c = (1 - warm) * cl((luma - 100) / 25)                                # cortina: neutra/fria e clara (chroma, não saturação)
    rows = np.where(pm.max(1) > .5)[0]; top = (rows[0] if len(rows) else 0) * h / 270; core = core * (1 - cl((top + 165 - HY) / 60) * c)                  # cabelo: cortina vista entre os fios
    wide = up(cv2.dilate(pm, np.ones((41, 41), np.uint8))); op = lambda x, k: cv2.morphologyEx(x.astype(np.float32), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))); py = np.maximum(op(cl((cv2.blur(rb, (5, 5)) - P["rb0"] - 7) / 8) * cl((luma - 30) / 20), 11), op(cl((105 - luma) / 25) * cl((HY - 520) / 60), 19)) * cl(wide * 2)   # pele ou microfone perto da pessoa nunca é fundo
    bg = (1 - core) * np.maximum(c, (1 - soft) * .9); bg = bg * (1 - up(FILL[0])) if FILL[0] is not None else bg; bg = np.maximum(bg, cl((.10 - near) / .08)) * (1 - py); bg = cv2.GaussianBlur(bg.astype(np.float32), (0, 0), .8)
    # fundo: desfocado, escuro, frio, com uma luz atrás da cabeça (o lugar da pessoa é preenchido antes do desfoque)
    sm = cv2.resize(luma, (480, 270), interpolation=cv2.INTER_AREA); wt = np.clip(1 - cv2.dilate(pm, K9), .002, 1).astype(np.float32); bl = cv2.GaussianBlur(sm * wt, (0, 0), 4.5) / cv2.GaussianBlur(wt, (0, 0), 4.5)
    far = cv2.GaussianBlur(sm * wt, (0, 0), 24) / cv2.GaussianBlur(wt, (0, 0), 24); kf = cl((cv2.GaussianBlur(wt, (0, 0), 7) - .25) / .6); bl = (far * (1 - kf) + bl * kf).astype(np.float32); bl = np.maximum(bl, cv2.GaussianBlur(bl, (0, 0), 14) * .95)   # some com a fresta da cortina
    bk = cv2.resize((255 * cl((bl / 255) ** 1.25 * BGK)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) + DITH[int(luma[7, 11] * 7 + luma[200, 40] * 13 + np.random.randint(0, 97)) % len(DITH)]; back = cv2.merge([cv2.convertScaleAbs(bk, alpha=float(TINT[c])) for c in range(3)])
    # pessoa: volume e calor; curva de filme; camiseta branca recua; saturação
    white = cv2.GaussianBlur((cl((luma - 140) / 80) * cl((.15 - sat) / .08) * cl((HY - 600) / 120)).astype(np.float32), (0, 0), 5); wk = cv2.resize(1 - P["shirt"] * white, (w, h), interpolation=cv2.INTER_LINEAR)
    s = cv2.LUT(cv2.multiply(fr, GAIN, dtype=cv2.CV_8U), LUT); s = cv2.multiply(s, cv2.merge([wk] * 3), dtype=cv2.CV_8U); s = cv2.transform(s, SATM)
    B = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR); wrap = cv2.resize(cv2.GaussianBlur(cv2.resize(bg, (480, 270), interpolation=cv2.INTER_AREA), (0, 0), 2.4), (w, h), interpolation=cv2.INTER_LINEAR) * .20   # luz que abraça a borda
    B = np.clip(B + wrap * (1 - B), 0, 1).astype(np.float32); return cv2.blendLinear(s, back, 1 - B, B), cv2.convertScaleAbs(bg, alpha=255)
FILL = [None]
_rg = np.random.default_rng(3); DITH = [_rg.normal(0, 1.25, (h, w)).astype(np.float32) for _ in range(5)]   # pontilhado fino: sem faixas (banding) no fundo escuro
class OldMasks:
    """Máscara da passada anterior + correção: o que some e volta (rastro da mão) e é da cor da cortina deixa de ser pessoa."""
    def __init__(self, f0, f1):
        n = f1 - f0; R = 24; self.f0, self.R = f0, R; st = max(0, f0 - R); r = subprocess.run([FF, "-nostdin", "-v", "error", "-i", a.masks, "-vf", f"trim=start_frame={st}:end_frame={f1 + R},setpts=PTS-STARTPTS,scale=120:68,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
        self.S = 255 - np.frombuffer(r, np.uint8).reshape(-1, 68, 120); self.st = st; self.cs = np.concatenate([np.zeros((1, 68, 120), np.float32), np.cumsum(self.S.astype(np.float32) / 255, 0, dtype=np.float32)]) if len(self.S) < 9000 else None
        z = subprocess.run([FF, "-nostdin", "-v", "error", "-i", a.masks, "-vf", "fps=0.5,scale=120:68,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout; z = 1 - np.frombuffer(z, np.uint8).reshape(-1, 68, 120).astype(np.float32) / 255; tor = (np.percentile(z, 12, axis=0) > .85).astype(np.float32)
        self.tor = (cv2.erode(cv2.resize(tor, (480, 270), interpolation=cv2.INTER_LINEAR), np.ones((7, 7), np.uint8)) > .5).astype(np.float32)   # onde SEMPRE há tronco (só ali um furo é preenchido)
        self.p = subprocess.Popen([FF, "-nostdin", "-v", "error", "-i", a.masks, "-vf", f"trim=start_frame={f0}:end_frame={f1},setpts=PTS-STARTPTS,scale=480:270,format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, bufsize=480 * 270 * 8); self.k = f0
    def get(self, fr):
        m = 1 - np.frombuffer(self.p.stdout.read(480 * 270), np.uint8).reshape(270, 480).astype(np.float32) / 255; i = self.k - self.st; lo, hi = max(0, i - self.R), min(len(self.S), i + self.R + 1); stab = (self.cs[hi] - self.cs[lo]) / (hi - lo); self.k += 1
        stab = cv2.resize(stab, (480, 270), interpolation=cv2.INTER_LINEAR); f = cv2.resize(fr, (480, 270), interpolation=cv2.INTER_AREA).astype(np.float32); rb = f[..., 0] - f[..., 2]; l = f.mean(2); cur = np.clip((P["rb0"] + 5 - rb) / 5, 0, 1) * np.clip((l - 110) / 25, 0, 1); skin = np.clip((rb - P["rb0"] - 9) / 8, 0, 1) * np.clip((l - 30) / 20, 0, 1)
        m = m * (1 - cur * np.clip((.90 - stab) / .20, 0, 1)); near = cv2.dilate(m, np.ones((61, 61), np.uint8)); m = np.maximum(m, cv2.morphologyEx(skin.astype(np.float32), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)) * np.clip(near * 1.5, 0, 1))
        b = (cv2.copyMakeBorder((m > .5).astype(np.uint8), 1, 0, 1, 1, cv2.BORDER_CONSTANT, value=0)); cv2.floodFill(b, None, (0, 0), 2); hole = (b[1:, 1:-1] == 0).astype(np.float32); hole[:150] = 0; hole *= self.tor; FILL[0] = cv2.dilate(hole, np.ones((7, 7), np.uint8)) if hole.any() else None   # furo fechado no tronco (camiseta branca) é pessoa
        return np.maximum(m, cv2.dilate(hole, np.ones((5, 5), np.uint8)))
def main():
    if a.test and a.masks:
        out = []
        for t in a.test.split(","):
            k = int(float(t) * FPS); om = OldMasks(k, k + 1); r = subprocess.run([FF, "-nostdin", "-v", "error", "-i", SRC, "-vf", f"trim=start_frame={k}:end_frame={k + 1},scale={w}:{h},format=rgb24", "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True).stdout; fr = np.frombuffer(r, np.uint8).reshape(h, w, 3); o, m = grade(fr, om.get(fr)); out.append(np.hstack([cv2.resize(x, (800, 450), interpolation=cv2.INTER_AREA) for x in (fr, o, cv2.cvtColor(m, cv2.COLOR_GRAY2RGB))])); cv2.imwrite(os.path.join(W, "check", f"rf_{t}.jpg"), cv2.cvtColor(o, cv2.COLOR_RGB2BGR))
        cv2.imwrite(os.path.join(W, "check", "relight.jpg"), cv2.cvtColor(np.vstack(out), cv2.COLOR_RGB2BGR), [1, 90]); return
    if a.test:
        out = []; os.makedirs(os.path.join(W, "check"), exist_ok=True)
        for t in a.test.split(","):
            r = subprocess.run([FF, "-nostdin", "-v", "error", "-ss", t, "-i", SRC, "-frames:v", "1", "-vf", f"scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout; fr = np.frombuffer(r, np.uint8).reshape(h, w, 3); pm = person(fr); t0 = time.time(); o, m = grade(fr, pm); print(t, f"{time.time() - t0:.2f}s")
            cv2.imwrite(os.path.join(W, "check", f"rl_{t}.jpg"), cv2.cvtColor(o, cv2.COLOR_RGB2BGR)); out.append(np.hstack([cv2.resize(x, (800, 450), interpolation=cv2.INTER_AREA) for x in (fr, o, cv2.cvtColor(m, cv2.COLOR_GRAY2RGB))]))
        cv2.imwrite(os.path.join(W, "check", "relight.jpg"), cv2.cvtColor(np.vstack(out), cv2.COLOR_RGB2BGR), [1, 90]); return
    NF = int(packets(SRC)); pi, pn = map(int, (a.part or "0/1").split("/")); F0, F1 = NF * pi // pn, NF * (pi + 1) // pn; cv2.setNumThreads(max(2, 12 // pn)); FB = w * h * 3
    rd = subprocess.Popen([FF, "-nostdin", "-v", "error", "-i", SRC, "-an", "-vf", f"trim=start_frame={F0}:end_frame={F1},setpts=PTS-STARTPTS,scale={w}:{h},format=rgb24", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, bufsize=FB)
    wr = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-x264-params", "aq-mode=3:aq-strength=1.15", "-threads", "4", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", os.path.join(W, f"part_graded_{pi}.mp4")], stdin=subprocess.PIPE)
    wm = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{hw}x{hh}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-threads", "2", "-pix_fmt", "yuv420p", os.path.join(W, f"part_matte_{pi}.mp4")], stdin=subprocess.PIPE)
    step = max(1, int(round(FPS / a.mask_fps))); buf = []; pa = None; n = 0; t0 = time.time()
    def flush(pb):   # interpola a máscara entre duas amostras
        nonlocal n
        for i, fr in enumerate(buf):
            k = i / step; o, m = grade(fr, pa if pb is None else pa * (1 - k) + pb * k); wr.stdin.write(o.tobytes()); wm.stdin.write(m.tobytes()); n += 1
            if n % 300 == 0: print(f"{n}/{F1 - F0} {time.time() - t0:.0f}s", flush=True)
    if a.masks:
        om = OldMasks(F0, F1)
        while True:
            b = rd.stdout.read(FB)
            if len(b) < FB: break
            fr = np.frombuffer(b, np.uint8).reshape(h, w, 3); o, m = grade(fr, om.get(fr)); wr.stdin.write(o.tobytes()); wm.stdin.write(m.tobytes()); n += 1
            if n % 300 == 0: print(f"{n}/{F1 - F0} {time.time() - t0:.0f}s", flush=True)
    while not a.masks:
        b = rd.stdout.read(FB)
        if len(b) < FB: break
        fr = np.frombuffer(b, np.uint8).reshape(h, w, 3)
        if pa is None: pa = person(fr)
        elif len(buf) == step: pb = person(fr); flush(pb); buf = []; pa = pb
        buf.append(fr)
    if buf: flush(None)
    for p_ in (wr, wm): p_.stdin.close(); p_.wait()
    print("pronto", n, "quadros", F0, F1)
main()
