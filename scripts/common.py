"""Utilidades compartilhadas pelos scripts da skill."""
import json, os, subprocess, wave
import numpy as np

DATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "yt-video-editor")


def cfg():
    p = os.path.join(DATA, "config.json")
    if not os.path.exists(p):
        raise SystemExit("config.json não encontrado — rode scripts/setup.ps1 primeiro.")
    return json.load(open(p, encoding="utf-8-sig"))


def load_json(p, default=None):
    if not os.path.exists(p):
        return default
    return json.load(open(p, encoding="utf-8-sig"))


def save_json(p, obj):
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def run(cmd, **kw):
    print(">", " ".join(str(c) for c in cmd[:5]), "...", flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def read_wav(p):
    with wave.open(p) as wf:
        sr, ch = wf.getframerate(), wf.getnchannels()
        d = wf.readframes(wf.getnframes())
    x = np.frombuffer(d, dtype=np.int16).astype(np.float32) / 32768.0
    return x.reshape(-1, ch), sr


def write_wav(p, x, sr=48000):
    x = np.clip(x, -1, 1)
    if x.ndim == 1:
        x = x[:, None]
    with wave.open(p, "w") as wf:
        wf.setnchannels(x.shape[1]); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((x * 32767).astype(np.int16).tobytes())


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
