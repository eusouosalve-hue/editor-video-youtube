"""Detecta canto de passarinho no áudio bruto (easter egg) pela assinatura no espectrograma.

uso: python detect_birds.py --work W [--audio arquivo] [--min-score 1.0]
Canto = traço fino e agudo (2,4–10 kHz), de 30–600 ms, com frequência contínua e muito acima do fundo daquela banda.
Voz e sibilantes ("s", "x") são largos; ventilador e chiado são constantes. Os dois são rejeitados.
Saída: W/birds.json (eventos agrupados, com envelope 0–1 a 50 fps para animar o bico) e W/birds_sheet.jpg (espectrograma de
cada candidato, para CONFERIR A OLHO: o script não ouve, então todo evento precisa de validação visual).
"""
import argparse, json, os, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--audio", default=""); ap.add_argument("--min-score", type=float, default=1.0)
ap.add_argument("--fmin", type=float, default=2400); ap.add_argument("--fmax", type=float, default=10000); a = ap.parse_args()
SR, NF, HOP = 22050, 1024, 220; FF = cfg()["ffmpeg"]; P = lambda *x: os.path.join(a.work, *x)
src = a.audio or json.load(open(P("meta.json"), encoding="utf-8"))["src"]
x = np.frombuffer(subprocess.run([FF, "-nostdin", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
win = np.hanning(NF).astype(np.float32); n = (len(x) - NF) // HOP; freqs = np.fft.rfftfreq(NF, 1 / SR); ia, ib = np.searchsorted(freqs, [a.fmin, a.fmax])
S = np.empty((n, ib - ia), np.float32)
for s in range(0, n, 2000):   # em blocos, para não estourar memória
    e = min(n, s + 2000); fr = np.stack([x[i * HOP:i * HOP + NF] * win for i in range(s, e)])
    S[s:e] = 20 * np.log10(np.abs(np.fft.rfft(fr, axis=1))[:, ia:ib] + 1e-7)
fps = SR / HOP; W_ = S - np.median(S, axis=0, keepdims=True)                    # branqueia: tira zumbido/ventilador por frequência
pk = W_.argmax(1); pv = W_.max(1); med = np.median(W_, axis=1)
# concentração: energia a ±2 bins do pico sobre a energia da banda (sibilante é largo e dá valor baixo)
lin = 10 ** (np.clip(W_, -40, 60) / 10); tot = lin.sum(1); conc = np.array([lin[i, max(0, pk[i] - 2):pk[i] + 3].sum() / tot[i] for i in range(n)])
tonal = (pv - med > 17) & (conc > .24)
ev, i = [], 0; df = freqs[1]
while i < n:
    if not tonal[i]: i += 1; continue
    j = i; path = [pk[i]]; miss = 0
    while j + 1 < n and miss <= 2:
        j += 1
        if tonal[j] and abs(int(pk[j]) - int(path[-1])) * df < 750: path.append(pk[j]); miss = 0
        else: miss += 1
    k = j - miss; dur = (k - i + 1) / fps
    if .03 <= dur <= .7 and len(path) >= 3:
        strength = float(np.mean(pv[i:k + 1] - med[i:k + 1])); conc_m = float(conc[i:k + 1].mean())
        ev.append({"t0": i * HOP / SR, "t1": (k + 1) * HOP / SR, "f": float(freqs[ia + int(np.median(path))]), "fm": float((max(path) - min(path)) * df), "s": strength, "c": conc_m})
    i = k + 1
# agrupa notas próximas em "cantos": passarinho repete notas; nota isolada e fraca costuma ser ruído de boca
groups = []
for e in ev:
    if groups and e["t0"] - groups[-1][-1]["t1"] < .9: groups[-1].append(e)
    else: groups.append([e])
out = []
for g in groups:
    t0, t1 = g[0]["t0"], g[-1]["t1"]; f = np.array([e["f"] for e in g]); s = float(np.mean([e["s"] for e in g])); c = float(np.mean([e["c"] for e in g]))
    score = (len(g) ** .5) * (s / 22) * (c / .35) * (1.15 if np.median(f) > 3200 else .8)
    if score < a.min_score: continue
    fa, fb = int(t0 * fps), int(t1 * fps) + 1; band = np.clip(pv[fa:fb] - med[fa:fb] - 12, 0, 22) / 22
    env = cv2.resize(band.reshape(-1, 1).astype(np.float32), (1, max(2, int((t1 - t0) * 50)))).ravel()
    out.append({"t0": round(t0, 3), "t1": round(t1, 3), "notes": len(g), "f_med": int(np.median(f)), "strength": round(s, 1), "conc": round(c, 2), "score": round(score, 2), "env": [round(float(v), 2) for v in env]})
json.dump(out, open(P("birds.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(len(ev), "notas tonais |", len(out), "candidatos")
for k, o in enumerate(out): print(f"#{k:02d} {o['t0']:7.2f}-{o['t1']:7.2f}  notas {o['notes']:2d}  {o['f_med']:5d} Hz  força {o['strength']:4.1f}  conc {o['conc']:.2f}  score {o['score']:.2f}")
# folha de espectrogramas (2,5 s em volta de cada candidato)
tiles = []
for k, o in enumerate(out[:48]):
    c = int((o["t0"] + o["t1"]) / 2 * fps); h = int(1.25 * fps); s0 = max(0, c - h); im = S[s0:c + h].T[::-1]
    im = np.clip((im - np.percentile(im, 30)) / 42, 0, 1); im = cv2.applyColorMap((cv2.resize(im, (300, 170)) * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    cv2.putText(im, f"#{k} {o['t0']:.1f}s n{o['notes']} s{o['score']}", (4, 15), cv2.FONT_HERSHEY_SIMPLEX, .42, (255, 255, 255), 1, cv2.LINE_AA); tiles.append(im)
if tiles:
    while len(tiles) % 6: tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(P("birds_sheet.jpg"), np.vstack([np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]))
