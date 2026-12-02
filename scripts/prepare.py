"""Inspeciona o vídeo cru, normaliza se preciso (VFR / resolução / fps estranho), extrai áudio 16 kHz
e detecta a posição do rosto. Escreve <work>/meta.json.

uso: python prepare.py --src "<video cru>" --work "<pasta de trabalho>"
"""
import argparse, json, os, subprocess, sys
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, run, save_json

ap = argparse.ArgumentParser()
ap.add_argument("--src", required=True)
ap.add_argument("--work", required=True)
a = ap.parse_args()
C = cfg(); FF, FP = C["ffmpeg"], C["ffprobe"]
os.makedirs(a.work, exist_ok=True)

info = json.loads(subprocess.run([FP, "-v", "error", "-show_streams", "-show_format", "-of", "json", a.src],
                                 capture_output=True, text=True, encoding="utf-8").stdout)
v = next(s for s in info["streams"] if s["codec_type"] == "video")
has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
if not has_audio:
    raise SystemExit("O vídeo não tem trilha de áudio.")
w, h = int(v["width"]), int(v["height"])
rot = 0
for sd in v.get("side_data_list", []) or []:
    if "rotation" in sd: rot = abs(int(sd["rotation"]))
if rot in (90, 270): w, h = h, w
r_fr = Fraction(v.get("r_frame_rate", "30/1")); avg = Fraction(v.get("avg_frame_rate", "0/1") or "0/1")
dur = float(info["format"]["duration"])
vfr = avg == 0 or abs(float(avg) - float(r_fr)) / float(r_fr) > 0.01
fps = float(r_fr)
std = min([24, 25, 30, 50, 60], key=lambda f: abs(f - fps))
odd_fps = abs(fps - std) > 0.05
need_scale = (w, h) != (1920, 1080)
vertical = h > w

src_used = a.src
if vfr or odd_fps or need_scale:
    tgt = 60 if std >= 50 else std
    mez = os.path.join(a.work, "source_normalized.mp4")
    if not os.path.exists(mez):
        vf = f"fps={tgt},"
        if vertical:
            # vídeo vertical: centraliza com fundo desfocado do próprio vídeo (nunca estica)
            vf += ("split[a][b];[a]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=30:3,"
                   "eq=brightness=-0.08[bg];[b]scale=-2:1080[fg];[bg][fg]overlay=(W-w)/2:0")
        else:
            vf += "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
        print("normalizando vídeo:", "VFR" if vfr else "", "fps" if odd_fps else "", "escala" if need_scale else "")
        run([FF, "-v", "error", "-stats", "-y", "-i", a.src, "-vf", vf + ",format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", mez])
    src_used = mez; fps = tgt

aud = os.path.join(a.work, "audio16k.wav")
if not os.path.exists(aud):
    run([FF, "-v", "error", "-y", "-i", src_used, "-vn", "-ac", "1", "-ar", "16000", aud])

# rosto: segmenta a pessoa (rembg u2net_human_seg) em 3 frames; topo da cabeça + largura -> centro do rosto
face = [960, 520]
try:
    import numpy as np
    from PIL import Image
    from rembg import remove, new_session
    sess = new_session("u2net_human_seg"); pts = []
    for frac in (0.25, 0.5, 0.75):
        tmp = os.path.join(a.work, "_face.jpg")
        subprocess.run([FF, "-v", "error", "-y", "-ss", str(dur * frac), "-i", src_used, "-frames:v", "1",
                        "-vf", "scale=1920:1080", tmp], check=True)
        m = np.asarray(remove(Image.open(tmp).convert("RGB"), session=sess, only_mask=True), np.float32) / 255
        rows = np.where(m.max(1) > 0.5)[0]
        if not len(rows): continue
        top = rows[0]; band = m[top:top + 130]
        cx = float((band * np.arange(m.shape[1])[None, :]).sum() / max(band.sum(), 1))
        row = m[min(1079, top + 216)] > 0.5; l = r = int(cx)
        while l > 0 and row[l - 1]: l -= 1
        while r < 1919 and row[r + 1]: r += 1
        pts.append((cx, top + 0.6 * max(r - l, 200)))
    if os.path.exists(os.path.join(a.work, "_face.jpg")): os.remove(os.path.join(a.work, "_face.jpg"))
    if pts:
        face = [int(np.median([p[0] for p in pts])), int(min(800, np.median([p[1] for p in pts])))]
except Exception as e:
    print("detecção de rosto falhou, usando centro:", e)

meta = dict(src=a.src, src_used=src_used, fps=fps, width=1920, height=1080, duration=dur, face=face,
            vertical_source=vertical, normalized=src_used != a.src)
save_json(os.path.join(a.work, "meta.json"), meta)
print(json.dumps(meta, ensure_ascii=False, indent=1))
