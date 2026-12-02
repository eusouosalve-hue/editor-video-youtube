"""Mix de áudio de reels/shorts com narração externa (ElevenLabs, locução gravada): voz + trilha com ducking + SFX.

uso: python reel_mix.py --voice narr.mp3 --music trilha.mp3 --music-start 4.0 --sfx sfx.json --out mix.wav
     [--duration 30.6] [--music-db -16] [--gap-boost 6] [--target -14]
sfx.json: [[t, "arquivo.mp3", ganho_dB, "onset"|"peak", duracao_max_s, inicio_no_arquivo_s?], ...]
- Voz: passa-alta 70 Hz, presença leve, compressão 3:1 (locução de IA já vem limpa: sem redução de ruído).
- Trilha: normalizada a -16 LUFS e posta --music-db abaixo da voz; sobe --gap-boost dB nas pausas da fala
  (ducking com ataque 80 ms / liberação 400 ms) e faz fade-out de 1,2 s no fim.
- SFX: "peak" alinha o pico do efeito no tempo t; "onset" alinha o início. Cada um é cortado em duracao_max_s com fade.
- Final: loudness --target LUFS (padrão -14, Reels/Shorts/YouTube) e limitador (pico ~-1 dBTP).
"""
import argparse, json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg

ap = argparse.ArgumentParser()
ap.add_argument("--voice", required=True); ap.add_argument("--music", default=""); ap.add_argument("--music-start", type=float, default=0.0)
ap.add_argument("--sfx", default=""); ap.add_argument("--out", required=True); ap.add_argument("--duration", type=float, default=0)
ap.add_argument("--music-db", type=float, default=-16.0); ap.add_argument("--gap-boost", type=float, default=6.0)
ap.add_argument("--target", type=float, default=-14.0); ap.add_argument("--music-cuts", default="", help="JSON [[t_video, t_faixa, dur], ...]")
ap.add_argument("--ambience", default="", help="JSON [{t0, t1, tags|file, lu, lp, room, gap}]: camas de ambiente (sfx_design)"); ap.add_argument("--keep", default="", help="pasta para copiar os SFX da biblioteca usados")
a = ap.parse_args()
C = cfg(); FF = C["ffmpeg"]; SR = 48000

def load(p, af=None, start=0.0):
    cmd = [FF, "-v", "error", "-ss", f"{start:.3f}", "-i", p, "-vn", "-ac", "2", "-ar", str(SR)] + (["-af", af] if af else []) + ["-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
def lufs(p):
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", p, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    return json.loads(r[r.rfind("{"):r.rfind("}") + 1])
def write(p, x):
    subprocess.run([FF, "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", p],
                   input=np.clip(x, -1, 1).astype(np.float32).tobytes(), check=True)

voice = load(a.voice, "highpass=f=70,equalizer=f=3000:t=q:w=1.2:g=1.5,acompressor=threshold=-20dB:ratio=3:attack=8:release=150:makeup=1.5")
N = int((a.duration or len(voice) / SR + 0.1) * SR); mix = np.zeros((N, 2), np.float32)
vg = 10 ** ((-16 - float(lufs(a.voice)["input_i"])) / 20)   # voz em -16 LUFS antes do mix
L = min(N, len(voice)); mix[:L] += voice[:L] * vg

import sfx_design as SD
VL = SD.voice_level(mix); VG = SD.voice_gate(mix[:, 0]); KEEP = a.keep or os.path.join(os.path.dirname(os.path.abspath(a.out)), "sfx_usados"); RECENT = []
def pick(ev):   # dict com "file" ou "tags"/"role": a biblioteca escolhe, sem repetir
    if ev.get("file"): return ev["file"]
    c_ = SD.search(ev.get("tags", ""), ev.get("role"), ev.get("length"), ev.get("energy"), 4, avoid=RECENT); return c_[0][1]["path"] if c_ else None
def put(y, i0):
    if i0 < 0: y = y[-i0:]; i0 = 0
    n_ = min(len(y), N - i0)
    if n_ > 0: mix[i0:i0 + n_] += y[:n_]
for am in (json.load(open(a.ambience, encoding="utf-8")) if a.ambience else []):
    f_ = pick(dict(am, role="ambience"))
    if not f_: print("ambiente sem som:", am); continue
    y_ = SD.bed(am, SD.keep(f_, KEEP), am["t1"] - am["t0"], VL + SD.level_of("ambience", am.get("lu", -20)))
    if y_ is not None: i_ = int(am["t0"] * SR); g_ = 10 ** (((1 - VG[i_:i_ + len(y_)]) * float(am.get("gap", 5))) / 20); y_[: len(g_)] *= g_[:, None]; put(y_, i_); print("ambiente", am["t0"], os.path.basename(f_))

if a.music:
    m = load(a.music, None, a.music_start)
    if a.music_cuts:   # trilha recortada na palavra: [[t_no_video, t_na_faixa, duração], ...]; fora dos trechos fica o silêncio do "MAS"
        src_m, m = m, np.zeros((N, 2), np.float32); fd = int(0.008 * SR)
        for t_o, t_s, d in json.load(open(a.music_cuts, encoding="utf-8")):
            i0, j0 = int(t_o * SR), int((t_s - a.music_start) * SR); L_ = min(int(d * SR), N - i0, len(src_m) - j0)
            if L_ <= 2 * fd: continue
            p_ = src_m[j0:j0 + L_].copy(); r_ = np.linspace(0, 1, fd, dtype=np.float32)[:, None]; p_[:fd] *= r_; p_[-fd:] *= r_[::-1]; m[i0:i0 + L_] += p_
    tmp = a.out + ".m.wav"; write(tmp, m[: min(len(m), N)]); mg = 10 ** ((-16 - float(lufs(tmp)["input_i"])) / 20); os.remove(tmp)
    while len(m) < N: m = np.concatenate([m, m])
    m = m[:N] * mg
    # ducking: envelope da voz (RMS 50 ms) -> sobe a trilha nas pausas
    hop = int(0.05 * SR); env = np.sqrt(np.convolve((mix[:, 0] ** 2), np.ones(hop) / hop, "same") + 1e-12)
    active = (20 * np.log10(env + 1e-9) > -40).astype(np.float32)
    g = np.empty(N, np.float32); cur = 1.0; att, rel = 1 - np.exp(-1 / (0.08 * SR)), 1 - np.exp(-1 / (0.4 * SR))
    for i in range(0, N, 64):   # suavização em blocos (rápido o bastante para 60 s)
        tgt = 1.0 if active[i] else 0.0; cur += (tgt - cur) * (att if tgt > cur else rel) * 64; cur = min(1, max(0, cur)); g[i:i + 64] = cur
    gdb = a.music_db + (1 - g) * a.gap_boost
    fade = np.clip((N - np.arange(N)) / (1.2 * SR), 0, 1)
    mix += m * (10 ** (gdb / 20) * fade)[:, None]

for ev in (json.load(open(a.sfx, encoding="utf-8")) if a.sfx else []):
    if isinstance(ev, dict):   # {"t", "tags"|"file", "role", "lu", "align", "length", "energy", "pan", "lp", "room", "reverse", "max"}
        f_ = pick(ev)
        if not f_: print("SFX sem som:", ev); continue
        it_ = SD.item_of(f_); RECENT.append(f_); r_ = SD.shot(ev, SD.keep(f_, KEEP), VL + SD.level_of((it_ or {}).get("role", "foley"), ev.get("lu")))
        if r_: put(r_[0], int(ev["t"] * SR) - r_[1]); print(f"sfx {ev['t']:6.2f} {os.path.basename(f_)}")
        continue
    t, f, db, mode = ev[0], ev[1], ev[2], ev[3]; mx = ev[4] if len(ev) > 4 else 2.0; st = ev[5] if len(ev) > 5 else 0.0
    y = load(f, None, st); env = np.abs(y).max(1)
    on = int(np.argmax(env > 0.03 * env.max())) if mode == "onset" else 0
    y = y[on:]; pk = int(np.argmax(np.convolve(np.abs(y).max(1), np.ones(480) / 480, "same")[: int(4 * SR)])) if mode == "peak" else 0
    y = y[: int(max(mx * SR, pk + 0.3 * SR))] / (np.abs(y).max() + 1e-9) * 10 ** (db / 20)
    fl = min(len(y), int(0.15 * SR)); y[-fl:] *= np.linspace(1, 0, fl, dtype=np.float32)[:, None]
    i0 = int(t * SR) - pk
    if i0 < 0: y = y[-i0:]; i0 = 0
    Lx = min(len(y), N - i0)
    if Lx > 0: mix[i0:i0 + Lx] += y[:Lx]

pre = a.out + ".pre.wav"; write(pre, mix * 0.7)
gain = a.target - float(lufs(pre)["input_i"])
subprocess.run([FF, "-v", "error", "-y", "-i", pre, "-af", f"volume={gain:.2f}dB,alimiter=limit=0.84:attack=2:release=60:level=disabled",
                "-c:a", "pcm_s16le", a.out], check=True)
os.remove(pre); fm = lufs(a.out)
print(f"mix: {fm['input_i']} LUFS, pico {fm['input_tp']} dBTP, {N / SR:.1f}s -> {a.out}")
