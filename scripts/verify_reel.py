"""Portão de aceite do reels/shorts renderizado (ideia do verify-render.mjs do repositório nopefallacy/vertical-video-editing-skills,
reescrita em Python com o ffmpeg do config e as regras do canal).

uso: python verify_reel.py final.mp4 [--duration 66.0] [--tol 0.5] [--lufs -14] [--sheet folha.jpg] [--n 20] [--w 1080 --h 1920]
Checa (FALHA = código de saída 1):
  - 1080x1920 (ou --w/--h), h264, yuv420p, 30 fps, áudio presente;
  - duração dentro de --tol da esperada (se passar --duration);
  - loudness integrada em --lufs ± 1 LU e true peak <= -1 dBTP;
  - loop: diferença média entre o quadro 0 e o último quadro (cinza 270x480) < 10;
Avisa (não falha): capa escura demais (luma média do quadro 0 < 20) e silêncio digital > 0,4 s.
--sheet monta a folha de contato com --n quadros rotulados com o tempo.
"""
import argparse, io, json, os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg

ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("--duration", type=float); ap.add_argument("--tol", type=float, default=0.5)
ap.add_argument("--lufs", type=float, default=-14.0); ap.add_argument("--sheet", default=""); ap.add_argument("--n", type=int, default=20)
ap.add_argument("--w", type=int, default=1080); ap.add_argument("--h", type=int, default=1920)
a = ap.parse_args()
C = cfg(); FF = C["ffmpeg"]; FP = C.get("ffprobe") or FF.replace("ffmpeg.exe", "ffprobe.exe")
res = []
def check(name, ok, detail, warn=False): res.append((name, ok, detail, warn))

j = json.loads(subprocess.run([FP, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", a.file], capture_output=True, text=True).stdout)
v = next((s for s in j["streams"] if s["codec_type"] == "video"), None); au = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
dur = float(j["format"]["duration"])
check(f"dimensões {a.w}x{a.h}", v and v["width"] == a.w and v["height"] == a.h, f'{v["width"]}x{v["height"]}' if v else "sem vídeo")
check("h264 / yuv420p", v and v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p", f'{v["codec_name"]}/{v["pix_fmt"]}' if v else "-")
fps = eval(v["r_frame_rate"]) if v else 0
check("30 fps", abs(fps - 30) < .01, f"{fps:.2f}")
check("áudio presente", au is not None, au["codec_name"] if au else "nenhum")
if a.duration: check(f"duração ~{a.duration}s (±{a.tol})", abs(dur - a.duration) <= a.tol, f"{dur:.2f}s")
else: check("duração", dur > 0, f"{dur:.2f}s")
if au:
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", a.file, "-af", "loudnorm=print_format=json", "-vn", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    L = json.loads(r[r.rfind("{"):r.rfind("}") + 1])
    check(f"loudness {a.lufs} ±1 LUFS", abs(float(L["input_i"]) - a.lufs) <= 1, f'{L["input_i"]} LUFS')
    check("true peak <= -1 dBTP", float(L["input_tp"]) <= -0.9, f'{L["input_tp"]} dBTP')
    x = np.frombuffer(subprocess.run([FF, "-v", "error", "-i", a.file, "-vn", "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    h = 400; db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i + h] ** 2)) + 1e-9) for i in range(0, len(x) - h, h)])
    run = best = 0
    for d in db: run = run + 1 if d < -60 else 0; best = max(best, run)
    check("sem silêncio digital > 0,4 s", best * .05 <= .4, f"maior silêncio {best * .05:.2f}s", warn=True)
def frame(t, w=270, h=480):
    raw = subprocess.run([FF, "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", a.file, "-frames:v", "1", "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).astype(np.float32).reshape(h, w) if len(raw) == w * h else None
f0, fl = frame(0), frame(dur - 1.5 / max(fps, 1))
if f0 is not None and fl is not None:
    dd = float(np.abs(f0 - fl).mean())
    check("loop (último quadro ≈ quadro 0)", dd < 10, f"diferença média {dd:.1f}")
    check("capa legível (luma do quadro 0)", f0.mean() >= 20, f"{f0.mean():.0f}", warn=True)
if a.sheet:
    from PIL import Image, ImageDraw, ImageFont
    n = a.n; cols = 5; TW, TH = 216, 384; rows = (n + cols - 1) // cols
    sh = Image.new("RGB", (cols * TW, rows * TH), (20, 20, 20)); d = ImageDraw.Draw(sh)
    try: fnt = ImageFont.truetype("arial.ttf", 18)
    except Exception: fnt = ImageFont.load_default()
    for i in range(n):
        t = 0 if i == 0 else (dur - 0.05 if i == n - 1 else dur * i / (n - 1))
        png = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", a.file, "-frames:v", "1", "-vf", f"scale={TW}:{TH}", "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        if png: sh.paste(Image.open(io.BytesIO(png)).convert("RGB"), ((i % cols) * TW, (i // cols) * TH))
        d.rectangle([(i % cols) * TW, (i // cols) * TH, (i % cols) * TW + 70, (i // cols) * TH + 24], fill=(0, 0, 0)); d.text(((i % cols) * TW + 4, (i // cols) * TH + 3), f"{t:.1f}s", fill=(255, 220, 0), font=fnt)
    sh.save(a.sheet, quality=88); print("folha de contato:", a.sheet)
bad = False
print(f"\nverify_reel — {a.file}\n")
for name, ok, detail, warn in res:
    tag = "OK  " if ok else ("AVISO" if warn else "FALHA")
    if not ok and not warn: bad = True
    print(f"  [{tag}] {name} — {detail}")
print("\nPORTÃO: " + ("REPROVADO" if bad else "APROVADO") + "\n")
sys.exit(1 if bad else 0)
