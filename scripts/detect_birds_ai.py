"""Confirma canto de passarinho com o classificador YAMNet (AudioSet, 4 MB, leve em memória).

uso: python detect_birds_ai.py --work W [--hop 0.2] [--th 0.12]
Roda em dois sinais: o áudio original e uma versão só com os agudos (> 2 kHz, normalizada por janela), onde a voz incomoda menos.
Saída: W/birds_ai.npz (curvas) e lista de trechos com a probabilidade das classes Bird / Bird song / Chirp.
"""
import argparse, json, os, subprocess, sys, zipfile
import numpy as np
from ai_edge_litert.interpreter import Interpreter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--hop", type=float, default=.2); ap.add_argument("--th", type=float, default=.12); a = ap.parse_args()
C = cfg(); FF = C["ffmpeg"]; MODEL = os.path.join(C["assets"], "yamnet.tflite"); SR = 16000; WIN = 15600; P = lambda *x: os.path.join(a.work, *x)
L = zipfile.ZipFile(MODEL).read("yamnet_label_list.txt").decode().splitlines(); BIRD = [106, 107, 108]
src = json.load(open(P("meta.json"), encoding="utf-8"))["src"]
def load(af=None):
    cmd = [FF, "-nostdin", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(SR)] + (["-af", af] if af else []) + ["-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)
raw, hp = load(), load("highpass=f=2000,highpass=f=2000")
it = Interpreter(MODEL, num_threads=2); it.allocate_tensors(); I, O = it.get_input_details()[0]["index"], it.get_output_details()[0]["index"]
def run(w): it.set_tensor(I, w.astype(np.float32)); it.invoke(); return it.get_tensor(O)[0]
hop = int(a.hop * SR); pos = range(0, len(raw) - WIN, hop); R = np.zeros(len(pos), np.float32); H = np.zeros(len(pos), np.float32); top = []
for k, p in enumerate(pos):
    s = run(raw[p:p + WIN]); R[k] = s[BIRD].max()
    w = hp[p:p + WIN]; w = w / (np.abs(w).max() + 1e-6) * .35; s2 = run(w); H[k] = s2[BIRD].max(); top.append(L[int(s2.argmax())])
T = (np.arange(len(pos)) * hop + WIN / 2) / SR; np.savez(P("birds_ai.npz"), t=T, raw=R, hp=H)
print("janelas", len(pos), "| máx original", round(float(R.max()), 3), "| máx agudos", round(float(H.max()), 3))
S = np.maximum(R, H); on = S >= a.th; i = 0; ev = []
while i < len(S):
    if not on[i]: i += 1; continue
    j = i
    while j + 1 < len(S) and (on[j + 1] or (j + 3 < len(S) and on[j + 3])): j += 1
    m = i + int(S[i:j + 1].argmax()); ev.append({"t0": round(float(T[i] - .49), 2), "t1": round(float(T[j] + .49), 2), "peak_t": round(float(T[m]), 2), "raw": round(float(R[i:j + 1].max()), 3), "hp": round(float(H[i:j + 1].max()), 3), "top": top[m]}); i = j + 1
json.dump(ev, open(P("birds_ai.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(ev), "trechos acima de", a.th)
for e in ev: print(f"{e['t0']:7.2f}-{e['t1']:7.2f}  pico {e['peak_t']:7.2f}  original {e['raw']:.3f}  agudos {e['hp']:.3f}  classe: {e['top']}")
