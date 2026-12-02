"""Encurta vogais de hesitação arrastadas ("eeee...", "éééé...", "ããã") sem remover a palavra.
Mantém ~0,22 s da vogal (soa natural) e corta o resto, só quando o trecho é uma vogal ESTÁVEL
(baixa variação espectral). Aplica os cortes em <work>/keep_raw.json (rode depois de analyze_cuts.py).

uso: python fix_fillers.py --work W [--words "e,é,ã,ah,hum,tipo"] [--min-dur 0.42] [--keep 0.22] [--dry]
"""
import argparse, json, os, sys, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_json, save_json

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True); ap.add_argument("--words", default="e,é,ã,eh,ah,hum,hã,éé,ééé")
ap.add_argument("--min-dur", type=float, default=0.42); ap.add_argument("--keep", type=float, default=0.22)
ap.add_argument("--stability", type=float, default=0.85); ap.add_argument("--dry", action="store_true")
ap.add_argument("--min-run", type=float, default=0.50, help="duração mínima da vogal sustentada (s)")
ap.add_argument("--global-only", action="store_true", default=True)
a = ap.parse_args()
targets = {w.strip().lower() for w in a.words.split(",")}

with wave.open(os.path.join(a.work, "audio16k.wav")) as wf:
    x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
SR = 16000; HOP = 160; WIN = 512
n = (len(x) - WIN) // HOP
frames = np.lib.stride_tricks.sliding_window_view(x, WIN)[::HOP][:n] * np.hanning(WIN)
spec = np.abs(np.fft.rfft(frames, axis=1))[:, 6:160]          # ~190 Hz a 5 kHz
energy = 10 * np.log10((spec ** 2).mean(1) + 1e-12)
floor, sp = np.percentile(energy, 15), np.percentile(energy, 75)
VOICED = floor + 0.5 * (sp - floor)
unit = spec / (np.linalg.norm(spec, axis=1, keepdims=True) + 1e-9)
LAG = 8   # 80 ms: fala normal muda muito nesse intervalo; vogal sustentada quase não muda
sim = np.r_[np.ones(LAG), (unit[LAG:] * unit[:-LAG]).sum(1)]
print(f"referência: similaridade mediana da fala = {np.median(sim[energy > VOICED]):.2f}")

tr = load_json(os.path.join(a.work, "transcript.json"))
ws = [w for s in tr for w in s["words"]]
cuts = []
# varredura global: vogais sustentadas (sonoras + espectro estável) longas demais para uma sílaba normal
stable = (energy > VOICED) & (sim >= a.stability)
i = 0; N = len(stable)
while i < N:
    if not stable[i]: i += 1; continue
    j = i; gap = 0
    while j < N and (stable[j] or gap < 3):
        gap = 0 if stable[j] else gap + 1; j += 1
    j -= gap
    run0, run1 = (i - LAG) / 100, j / 100          # o espectro já estava estável LAG frames antes
    if run1 - run0 >= a.min_run:
        near = min(ws, key=lambda w: min(abs(w["s"] - run0), abs(w["e"] - run1))) if ws else {"w": "?"}
        k = ws.index(near)
        ctx = " ".join(x["w"].strip() for x in ws[max(0, k - 3):k + 4])
        c0, c1 = run0 + a.keep, run1 - 0.03
        print(f"{run0:7.2f} vogal sustentada {run1 - run0:.2f}s -> corta {c1 - c0:.2f}s | ...{ctx}...")
        cuts.append((round(c0, 3), round(c1, 3)))
    i = j + 1
for i, w in enumerate([] if a.global_only else ws):
    tok = w["w"].strip().lower().strip(",.?!…")
    if tok not in targets or w["e"] - w["s"] < a.min_dur: continue
    nxt = ws[i + 1]["s"] if i + 1 < len(ws) else w["e"] + 0.5
    f0 = int(max(0, w["s"] - 0.05) * 100); f1 = int(min(nxt - 0.03, w["e"] + 0.1) * 100)
    if f1 - f0 < 20: print(f"{w['s']:7.2f} curto demais"); continue
    v = energy[f0:f1] > VOICED
    # região sonora que começa no início da palavra
    k = next((j for j in range(len(v)) if v[j]), None)
    if k is None: continue
    j = k
    while j < len(v) and v[j]: j += 1
    vs, ve = (f0 + k) / 100, (f0 + j) / 100
    vs = max(vs, w["s"])
    c0, c1 = vs + a.keep, min(ve - 0.03, nxt - 0.04)
    if c1 - c0 < 0.12: print(f"{w['s']:7.2f} '{tok}' vogal só {ve - vs:.2f}s (sem arrasto)"); continue
    stab = float(np.median(sim[int(c0 * 100):int(c1 * 100)]))
    ok = stab >= a.stability
    print(f"{w['s']:7.2f} '{w['w'].strip()}' vogal {ve - vs:.2f}s -> corta {c1 - c0:.2f}s  estab={stab:.2f} {'OK' if ok else 'pulado (não é vogal estável)'}")
    if ok: cuts.append((round(c0, 3), round(c1, 3)))

if a.dry or not cuts:
    print(f"{len(cuts)} cortes {'(simulação)' if a.dry else ''}"); sys.exit()
keep = load_json(os.path.join(a.work, "keep_raw.json"))
out = []
for s0, s1 in keep:
    segs = [(s0, s1)]
    for c0, c1 in cuts:
        nxt_segs = []
        for p0, p1 in segs:
            if c1 <= p0 or c0 >= p1: nxt_segs.append((p0, p1)); continue
            if c0 - p0 > 0.07: nxt_segs.append((p0, c0))
            if p1 - c1 > 0.07: nxt_segs.append((c1, p1))
        segs = nxt_segs
    out += segs
save_json(os.path.join(a.work, "keep_raw.json"), [[round(p, 3), round(q, 3)] for p, q in out])
print(f"{len(cuts)} vogais encurtadas | removido {sum(c1 - c0 for c0, c1 in cuts):.1f}s | {len(out)} segmentos")
