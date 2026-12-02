"""Perfil objetivo de SFX e músicas (para escolher com critério, não pelo nome).

uso: python audio_analyze.py sfx   <arquivos ou pasta>
     python audio_analyze.py music <arquivos ou pasta>
SFX:   duração, ataque (ms até o pico), corpo (s acima de -12 dB do pico), brilho (centroide Hz),
       grave% (<150 Hz) e agudo% (>6 kHz). "Brilho/chiado" = centroide alto + agudo% alto.
Música: BPM (autocorrelação do fluxo espectral), loudness média, dinâmica (desvio entre blocos de 4 s),
       intro (s até atingir 70% da energia típica) e energia por terço (início/meio/fim).
"""
import os, subprocess, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg

C = cfg(); FF = C["ffmpeg"]
mode, paths = sys.argv[1], sys.argv[2:]
files = []
for p in paths:
    if os.path.isdir(p): files += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith((".mp3", ".wav", ".ogg", ".m4a"))]
    else: files.append(p)

def load(p, sr):
    raw = subprocess.run([FF, "-v", "error", "-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)

def stft_mag(x, n=2048, hop=512):
    if len(x) < n: x = np.pad(x, (0, n - len(x)))
    fr = np.lib.stride_tricks.sliding_window_view(x, n)[::hop] * np.hanning(n)
    return np.abs(np.fft.rfft(fr, axis=1))

out = []
for f in files:
    if mode == "sfx":
        sr = 44100; x = load(f, sr)
        if len(x) == 0: continue
        env = np.abs(x); k = 441; e = np.sqrt(np.convolve(x ** 2, np.ones(k) / k, mode="same"))
        pk = int(np.argmax(e)); peak = e[pk] + 1e-9
        start = int(np.argmax(e > peak * 0.1))
        body = (e > peak * 0.25).sum() / sr
        S = stft_mag(x); freqs = np.fft.rfftfreq(2048, 1 / sr); pw = (S ** 2).sum(0) + 1e-12
        cen = float((freqs * pw).sum() / pw.sum())
        low = float(pw[freqs < 150].sum() / pw.sum() * 100); high = float(pw[freqs > 6000].sum() / pw.sum() * 100)
        r = dict(file=os.path.basename(f), dur=round(len(x) / sr, 2), attack_ms=int((pk - start) / sr * 1000),
                 peak_s=round(pk / sr, 2), body_s=round(body, 2), centroid=int(cen), low_pct=round(low, 1), high_pct=round(high, 1))
        out.append(r)
        print(f"{r['file']:28s} dur={r['dur']:5.2f}s ataque={r['attack_ms']:5d}ms pico@{r['peak_s']:5.2f}s corpo={r['body_s']:4.2f}s "
              f"brilho={r['centroid']:5d}Hz grave={r['low_pct']:5.1f}% agudo={r['high_pct']:5.1f}%")
    else:
        sr = 22050; x = load(f, sr)
        if len(x) == 0: continue
        S = np.log1p(stft_mag(x, 2048, 512)); flux = np.maximum(0, np.diff(S, axis=0)).sum(1)
        flux = (flux - flux.mean()) / (flux.std() + 1e-9); fps = sr / 512
        ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
        bpms = np.arange(60, 181); lags = fps * 60 / bpms
        score = np.interp(lags, np.arange(len(ac)), ac) * np.exp(-0.5 * (np.log2(bpms / 110) / 0.9) ** 2)
        bpm = int(bpms[int(np.argmax(score))])
        blk = int(4 * sr); n = len(x) // blk
        rms = np.array([np.sqrt(np.mean(x[i * blk:(i + 1) * blk] ** 2)) for i in range(n)]) if n else np.array([np.sqrt(np.mean(x ** 2))])
        db = 20 * np.log10(rms + 1e-9); typ = np.median(db)
        intro = next((i * 4 for i, v in enumerate(db) if v >= typ - 3), 0)
        thirds = [round(float(np.mean(db[i * n // 3:(i + 1) * n // 3])), 1) if n >= 3 else round(float(typ), 1) for i in range(3)]
        r = dict(file=os.path.basename(f), dur=round(len(x) / sr), bpm=bpm, loud=round(float(typ), 1),
                 dyn=round(float(np.std(db)), 1), intro=intro, thirds=thirds)
        out.append(r)
        print(f"{r['file']:24s} {r['dur']:4d}s  BPM={bpm:3d}  energia={r['loud']:6.1f}dB  dinâmica={r['dyn']:4.1f}  "
              f"intro={intro:3d}s  terços(início/meio/fim)={thirds}")
json.dump(out, open(os.path.join(os.path.dirname(files[0]) if files else ".", f"_{mode}_profile.json"), "w"), indent=1)
