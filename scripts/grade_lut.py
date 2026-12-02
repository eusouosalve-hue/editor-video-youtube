r"""Correção de cor GLOBAL (sem máscara): gera um LUT 3D suave + vinheta no centro. É o padrão para talking head.

O usuário reprovou o recorte do fundo (relight.py): borda "demarcada" fica estranha. Aqui nada é recortado: uma curva de filme segura o
fundo claro, a pele perde o vermelho e ganha calor, e a vinheta (feita no render, depois da câmera) leva o olho para o centro.
uso: & $PY grade_lut.py --work $W --test 10,84,250            -> $W\check\grade.jpg (antes | depois)
     & $PY grade_lut.py --work $W                             -> $W\look.cube (33³); o plano usa "grade": {"lut": "look.cube", "vignette": 0.001}
plan.json:
  "look_lut": {...}  (padrões em DEF)      "look": {"vig": {...}}  (padrões em VIG)
"""
import argparse, json, os, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
DEF = {"exp": .80, "mid": .055, "contrast": 1.20, "pivot": .34, "shoulder": .90, "knee": .62, "sat": 1.06, "skin_red": .007, "warm": .008, "shadow_teal": .010, "cool": .018, "black": .004}
VIG = {"cx": .5, "cy": .45, "rx": .68, "ry": .86, "start": .06, "strength": .86, "gamma": 1.15}
def look(rgb, p):
    """rgb float 0..1 (..., 3) -> tratado 0..1. Só funções suaves da cor: nada depende da posição."""
    x = np.clip(rgb, 0, 1) * p["exp"]; L = (x @ np.float32((.2126, .7152, .0722)))[..., None]
    def curve(v):
        k, pv = p["contrast"], p["pivot"]; y = v + (k - 1) * 1.6 * (v - pv) * np.clip(1 - ((v - pv) / max(pv, 1 - pv)) ** 2, 0, 1)
        y = y + p["mid"] * 4 * np.clip(v, 0, 1) * np.clip(.75 - v, 0, 1) / .5625   # meios-tons (pele) ganham luz
        kn, sh = p["knee"], p["shoulder"]; y = np.where(y > kn, kn + (sh - kn) * (1 - np.exp(-(y - kn) / (sh - kn))), y); return np.maximum(y, 0) * (1 - p["black"]) + p["black"]
    # a curva age na luminância (mantém o matiz) com 35% por canal, como filme
    yl = curve(L); a = x * (yl / np.maximum(L, 1e-3)); b = curve(x); y = np.clip(.65 * a + .35 * b, 0, 1)
    m = (y @ np.float32((.2126, .7152, .0722)))[..., None]; y = m + (y - m) * p["sat"] * np.clip(m / max(1e-4, p.get("black_sat", 1e-4)), 0, 1)     # "black_sat" .16: preto profundo sem croma (cabelo não azula)
    # pele: menos vermelho, mais dourado (peso pelo croma quente, transição suave)
    wr = np.clip((y[..., 0:1] - y[..., 2:3]) / .25, 0, 1) ** 1.2 * np.clip(m / .25, 0, 1)
    y = y + wr * np.float32((-.35, .55, -.15)) * p["skin_red"]
    sd = np.clip(1 - m / .45, 0, 1) ** 1.5; y = y + sd * np.float32((-1, .25, .9)) * p["shadow_teal"] + (1 - sd) * np.float32((1, .15, -1)) * p["warm"]
    if p.get("green"): y = y + np.clip(1 - m / .75, 0, 1) * np.float32((.35, -1, .65)) * p["green"]        # tira o verde de tela/parede nas sombras e meios-tons
    if p.get("gold"): y = y + np.clip(1 - np.abs(m - .55) / .40, 0, 1) * np.float32((1, .30, -.90)) * p["gold"]        # meios-tons quentes (pele pálida de luz de tela)
    nt = np.clip(1 - (y.max(-1, keepdims=True) - y.min(-1, keepdims=True)) / .10, 0, 1) * np.clip((m - .30) / .25, 0, 1); y = y + nt * np.float32((-.8, 0, 1)) * p["cool"]   # neutros claros levemente frios: separam da pele
    return np.clip(y, 0, 1)
def vig_mask(w, h, v):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); r = np.sqrt(((xx / w - v["cx"]) / v["rx"]) ** 2 + ((yy / h - v["cy"]) / v["ry"]) ** 2)
    t = np.clip((r - v["start"]) / (1.18 - v["start"]), 0, 1); t = t * t * (3 - 2 * t); return (1 - v["strength"] * t ** v["gamma"]).astype(np.float32)
def write_cube(path, p, n=33):
    g = np.linspace(0, 1, n, dtype=np.float32); B, G, R = np.meshgrid(g, g, g, indexing="ij"); o = look(np.stack([R, G, B], -1).reshape(-1, 3), p)
    with open(path, "w", encoding="ascii") as f:
        f.write(f"LUT_3D_SIZE {n}\n"); f.writelines("%.6f %.6f %.6f\n" % tuple(c) for c in o)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--test", default=""); ap.add_argument("--set", default="{}"); ap.add_argument("--vig", default="{}"); ap.add_argument("--out", default="grade.jpg"); a = ap.parse_args()
    C = cfg(); W = a.work; pl = json.load(open(os.path.join(W, "plan.json"), encoding="utf-8")) if os.path.exists(os.path.join(W, "plan.json")) else {}
    p = dict(DEF, **pl.get("look_lut", {})); p.update(json.loads(a.set)); v = dict(VIG, **(pl.get("look", {}).get("vig") or {})); v.update(json.loads(a.vig))
    if a.test:
        src = json.load(open(os.path.join(W, "meta.json"), encoding="utf-8"))["src_used"]; rows = []; os.makedirs(os.path.join(W, "check"), exist_ok=True)
        for t in a.test.split(","):
            r = subprocess.run([C["ffmpeg"], "-nostdin", "-v", "error", "-ss", t, "-i", src, "-frames:v", "1", "-vf", "scale=1920:1080:in_color_matrix=bt709,format=rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
            im = np.frombuffer(r, np.uint8).reshape(1080, 1920, 3); o = (look(im.astype(np.float32) / 255, p) * vig_mask(1920, 1080, v)[..., None] * 255).astype(np.uint8)
            rows.append(np.hstack([cv2.resize(q, (960, 540), interpolation=cv2.INTER_AREA) for q in (im, o)]))
        cv2.imwrite(os.path.join(W, "check", a.out), cv2.cvtColor(np.vstack(rows), cv2.COLOR_RGB2BGR), [1, 90]); print("ok", a.out)
    else:
        write_cube(os.path.join(W, "look.cube"), p); print("look.cube", p)
