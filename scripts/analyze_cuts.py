"""Calcula os trechos a manter (corta silêncios e respiros longos) a partir do envelope de energia
(passa-alta, ignora ronco grave) + lacunas entre palavras do Whisper. Escreve <work>/keep_raw.json.

uso: python analyze_cuts.py --work "<pasta>" [--pad-a 0.20] [--pad-b 0.14] [--min-cut 0.45] [--min-seg 0.9]
Padrões = ritmo natural aprovado pelo usuário (2026-11-18: "cortes muito dinâmicos" com os antigos 0.15/0.11/0.26):
só corta pausas que sobram >= 0.45 s depois das margens, mantém ~0.34 s de respiro em cada corte e nunca deixa um
trecho de fala menor que --min-seg entre dois cortes (isso é o que dá o efeito "picotado").
Ritmo mais rápido só se o usuário pedir: --pad-a 0.12 --pad-b 0.09 --min-cut 0.26 --min-seg 0.5.
"""
import argparse, json, os, sys, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import save_json, load_json

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--pad-a", type=float, default=0.20)
ap.add_argument("--pad-b", type=float, default=0.14)
ap.add_argument("--min-cut", type=float, default=0.45)
ap.add_argument("--min-seg", type=float, default=0.9, help="menor trecho de fala entre dois cortes")
ap.add_argument("--fixed-pause", dest="variable_pause", action="store_false",
                help="volta à sobra fixa (pad-a + pad-b) em todas as emendas")
a = ap.parse_args()

with wave.open(os.path.join(a.work, "audio16k.wav")) as wf:
    x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / 16000)
X[f < 180] = 0; X[f > 6000] *= 0.5
xh = np.fft.irfft(X, n=len(x)).astype(np.float32)
n = len(xh) // 160
p = np.mean(xh[:n * 160].reshape(n, 160) ** 2, axis=1)
dbs = 10 * np.log10(np.convolve(p, np.ones(8) / 8, mode="same") + 1e-12)
floor, sp = np.percentile(dbs, 10), np.percentile(dbs, 70)
THR = floor + 0.30 * (sp - floor)
q = dbs < THR
runs = []; i = 0
while i < n:
    if q[i]:
        j = i
        while j < n and q[j]: j += 1
        runs.append((i / 100, j / 100)); i = j
    else:
        i += 1
segs = load_json(os.path.join(a.work, "transcript.json"))
words = [w for s in segs for w in s["words"]]
# pausa que SOBRA em cada emenda varia como na fala natural (pausa constante = ritmo robótico):
# fim de frase (.?!) respira mais que vírgula, que respira mais que o meio da frase; pausas originais longas
# deixam um pouco mais de respiro. A sobra fica 60% depois da fala (cauda) e 40% antes da próxima frase.
import math
def retained(r0, r1):
    prev = [w for w in words if w["e"] <= r0 + 0.15]
    p = prev[-1]["w"].strip()[-1:] if prev else ""
    base = a.pad_a + a.pad_b
    if p in ".?!": base += 0.16
    elif p in ",;:": base += 0.06
    else: base -= 0.06
    g = max(r1 - r0, 0.9)
    return min(base + 0.10 * math.log(g / 0.9), base + 0.25)
cuts = []
for r0, r1 in runs:
    R = retained(r0, r1) if a.variable_pause else a.pad_a + a.pad_b
    ca = 0.0 if r0 < 0.05 else r0 + R * 0.6
    cb = r1 - R * 0.4
    if cb - ca >= a.min_cut: cuts.append((round(ca, 3), round(cb, 3)))
# lacunas longas entre palavras contendo só respiração / murmúrio
for w1, w2 in zip(words, words[1:]):
    g0, g1 = w1["e"], w2["s"]
    if g1 - g0 < 0.9: continue
    seg = dbs[int(g0 * 100):int(g1 * 100)]
    if len(seg) == 0: continue
    lvl = 10 * np.log10(np.mean(10 ** (seg / 10)))
    ca, cb = g0 + a.pad_a, g1 - a.pad_b
    covered = any(c0 <= ca + 0.05 and c1 >= cb - 0.05 for c0, c1 in cuts)
    if not covered and lvl < floor + 0.80 * (sp - floor) and seg.max() < sp + 3:
        cuts.append((round(ca, 3), round(cb, 3)))
cuts.sort(); merged = []
for c in cuts:
    if merged and c[0] <= merged[-1][1] + 0.05: merged[-1] = (merged[-1][0], max(merged[-1][1], c[1]))
    else: merged.append(c)
end_t = round(words[-1]["e"] + 0.7, 3) if words else n / 100
cuts = [c for c in merged if c[0] < end_t]
# sem "picote": se um corte deixaria um trecho de fala curto demais entre ele e o vizinho, desiste do menor dos dois
changed = True
while changed and len(cuts) > 1:
    changed = False
    for i in range(len(cuts) - 1):
        if cuts[i + 1][0] - cuts[i][1] < a.min_seg:
            j = i if (cuts[i][1] - cuts[i][0]) < (cuts[i + 1][1] - cuts[i + 1][0]) else i + 1
            if j == 0 and cuts[0][0] == 0.0: j = 1   # o corte do silêncio inicial sempre fica
            cuts.pop(j); changed = True; break
keep = []; t = 0.0
for ca, cb in cuts:
    if ca > t + 0.05: keep.append((round(t, 3), ca))
    t = cb
if t < end_t: keep.append((round(t, 3), end_t))
save_json(os.path.join(a.work, "keep_raw.json"), keep)
dur = sum(b - a_ for a_, b in keep)
print(f"cortes {len(cuts)} | segmentos {len(keep)} | duração final {dur:.1f}s (original {n/100:.1f}s, removido {n/100-dur:.1f}s)")
