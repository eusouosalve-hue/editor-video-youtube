r"""Raio-x de um vídeo de referência/treino: ritmo, fundos, paradas, deriva, som e folhas de contato.

uso: & $PY analyze_reference.py --src "<vídeo>" --work <pasta> [--end 275] [--from 0]
Gera <pasta>/proxy.mp4 (540p), a48.wav, audio16k.wav, relatorio.md e folhas sheets/*.jpg (visão geral a cada 2 s e a 4 qps).
--end corta o fim (tela final, créditos) das estatísticas. Para ver uma animação quadro a quadro:
  analyze_reference.py --work <pasta> --strip 59.35 --frames 24 [--crop w:h:x:y em 960x540]
A medida diz O QUE acontece; o porquê sai de olhar as folhas e ler a transcrição (transcribe.py --lang xx).
"""
import argparse, json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
ap = argparse.ArgumentParser(); ap.add_argument("--src"); ap.add_argument("--work", required=True); ap.add_argument("--end", type=float, default=0); ap.add_argument("--from", dest="ini", type=float, default=0)
ap.add_argument("--strip", type=float); ap.add_argument("--frames", type=int, default=24); ap.add_argument("--crop", default="960:540:0:0"); a = ap.parse_args()
FF = cfg()["ffmpeg"]; W = a.work; os.makedirs(os.path.join(W, "sheets"), exist_ok=True); os.chdir(W)
def ff(*c): subprocess.run([FF, "-nostdin", "-v", "error", "-y", *c], check=True)
FONT = r"fontfile='C\:/Windows/Fonts/arial.ttf'"
if a.strip is not None:
    out = f"sheets/strip_{a.strip:07.2f}.png"; w, h = map(int, a.crop.split(":")[:2]); th = int(240 * h / w) // 2 * 2
    ff("-ss", f"{a.strip}", "-i", "proxy.mp4", "-vf", f"crop={a.crop},scale=240:{th},drawtext={FONT}:text='%{{n}}':x=2:y=2:fontsize=12:fontcolor=red,tile=8x{-(-a.frames // 8)}", "-frames:v", "1", out); print(out); sys.exit()
if a.src and not os.path.exists("proxy.mp4"):
    ff("-i", a.src, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", "a48.wav"); ff("-i", "a48.wav", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "audio16k.wav")
    ff("-threads", "4", "-i", a.src, "-an", "-vf", "scale=960:540:flags=area,fps=30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", "15", "-threads", "2", "proxy.mp4")
import cv2, wave
c = cv2.VideoCapture("proxy.mp4"); fps = c.get(5) or 30; R = []; prev = ph = None
while True:
    ok, f = c.read()
    if not ok: break
    s = cv2.resize(f, (240, 136), interpolation=cv2.INTER_AREA); g = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(np.float32); hsv = cv2.cvtColor(s, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [12, 6, 6], [0, 180, 0, 256, 0, 256]); h /= h.sum(); b = np.concatenate([s[:6].reshape(-1, 3), s[-6:].reshape(-1, 3), s[:, :6].reshape(-1, 3), s[:, -6:].reshape(-1, 3)])
    R.append([0 if prev is None else np.abs(g - prev).mean(), 0 if ph is None else cv2.compareHist(ph, h, cv2.HISTCMP_BHATTACHARYYA), g.mean(), hsv[..., 1].mean(), *b.mean(0), b.std(0).mean()]); prev, ph = g, h
F = np.array(R, np.float32); n = len(F); END = min(n, int((a.end or n / fps) * fps)); INI = int(a.ini * fps); d, hd = F[:, 0], F[:, 1]; cuts = []
for i in range(2, n - 2):
    nb = np.median(np.r_[d[max(0, i - 5):i], d[i + 1:i + 6]])
    if hd[i] > .38 and d[i] > 12 and d[i] > 2.2 * nb and d[i] == d[i - 1:i + 2].max() and (not cuts or i - cuts[-1] > 3): cuts.append(i)
cuts = np.array(cuts) / fps; np.save("cuts.npy", cuts); t = cuts[(cuts > INI / fps) & (cuts < END / fps)]; L = np.diff(np.r_[INI / fps, t, END / fps])
def bg(r):
    lo, hi = min(r[4:7]), max(r[4:7])
    if r[7] >= 13: return "imagem"
    return "branco" if lo > 225 else "preto" if hi < 24 else "cor sólida"
B = [bg(r) for r in F[INI:END]]; st = d[INI:END] < .25; runs = []; k = 0
for i, v in enumerate(list(st) + [False]):
    if v: k += 1
    else:
        if k >= fps / 2: runs.append((round((INI + i - k) / fps, 2), round(k / fps, 2)))
        k = 0
with wave.open("a48.wav") as w: sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).astype(np.float32) / 32768
m = x.mean(1); hh = sr // 20; db = np.array([20 * np.log10(np.sqrt((m[i * hh:(i + 1) * hh] ** 2).mean()) + 1e-6) for i in range(len(m) // hh)]); sil = []; s0 = None
for i, v in enumerate(list(db < -45) + [False]):
    if v and s0 is None: s0 = i
    if not v and s0 is not None:
        if i - s0 >= 4: sil.append((round(s0 / 20, 2), round((i - s0) / 20, 2)))
        s0 = None
r = subprocess.run([FF, "-nostdin", "-hide_banner", "-nostats", "-i", "a48.wav", "-af", "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True, errors="ignore").stderr
loud = [l.strip() for l in r.splitlines() if l.strip().startswith(("I:", "LRA:", "Peak:"))]
P = np.percentile(L, [25, 50, 75]); tot = max(1, len(B)); lines = [f"# Raio-x: {os.path.basename(a.src or W)}", "", f"- Duração analisada: {(END - INI) / fps:.0f} s, {len(t)} cortes secos ({len(t) / ((END - INI) / fps / 60):.0f}/min)",
    f"- Planos: p25 {P[0]:.2f} s, mediana {P[1]:.2f} s, p75 {P[2]:.2f} s, maior {L.max():.1f} s. <0,5 s: {(L < .5).sum()} | 0,5–1: {((L >= .5) & (L < 1)).sum()} | 1–2: {((L >= 1) & (L < 2)).sum()} | 2–4: {((L >= 2) & (L < 4)).sum()} | >4: {(L >= 4).sum()}",
    "- Fundos: " + ", ".join(f"{k} {100 * B.count(k) / tot:.0f}%" for k in ("imagem", "branco", "preto", "cor sólida")), f"- Quadros quase parados: {100 * st.mean():.0f}% | paradas ≥ 0,5 s: {len(runs)}", f"- Som: {' | '.join(loud)}", f"- Silêncios (< -45 dB, ≥ 0,2 s) [início, duração]: {sil}", f"- Paradas do quadro [início, duração]: {runs}", "", "Cortes: " + " ".join(f"{v:.2f}" for v in cuts)]
open("relatorio.md", "w", encoding="utf-8").write("\n".join(lines) + "\n"); print("\n".join(lines[:8]))
D = n / fps
for i in range(max(1, int(np.ceil((D - 2) / 100)))): ff("-ss", str(i * 100), "-t", "100", "-i", "proxy.mp4", "-vf", f"fps=1/2,scale=320:180,drawtext={FONT}:text='%{{eif\\:(t+{i * 100})\\:d}}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.7,tile=6x9", "-frames:v", "1", f"sheets/geral_{i}.jpg")
for i in range(max(1, int(np.ceil((D - 1) / 20)))): ff("-ss", str(i * 20), "-t", "20", "-i", "proxy.mp4", "-vf", f"fps=4,scale=240:135,drawtext={FONT}:text='%{{pts\\:flt\\:{i * 20}}}':x=2:y=2:fontsize=13:fontcolor=red:box=1:boxcolor=white@0.6,tile=8x10", "-frames:v", "1", f"sheets/denso_{i * 20:04d}.jpg")
print("folhas em", os.path.join(W, "sheets"))
