"""Pré-render dos clipes de um reels/shorts vertical (1080x1920 30 fps, sem áudio, GOP curto para o HyperFrames buscar rápido).

uso: python reel_clips.py --clips clips.json --out <projeto_hf>/assets/media [--src-dir <pasta das fontes>] [nomes...]
clips.json: [[nome, fonte, início_na_fonte, duração, centro_x(0-1), modo, extra], ...]
  fonte: caminho do vídeo (absoluto ou relativo a --src-dir)
  modo:
    "full"    recorte 9:16 centrado em centro_x
    "card"    gera <nome>_bg (9:16 desfocado e escuro) + <nome>_fg (16:9 com 1000 px, para card com borda arredondada)
    "stutter" repete um pedaço curto n vezes (efeito "mais do mesmo"); extra {"n": 3}
  extra: {"t": início_na_timeline, "slow": fator, "grade": filtro ffmpeg, "reverse": true, "n": 3}
- Faixas pretas (trailers 2.39:1) são detectadas com cropdetect e removidas antes do recorte.
- "slow" automático quando a fonte é curta. Passe "slow" fixo quando a fonte tem um corte no meio
  (ex.: a cena útil vai de 0,8 a 2,5 s). Assim o trecho estica sem invadir a próxima cena.
- "reverse" no último clipe faz o vídeo terminar no mesmo quadro do primeiro, fechando o loop.
"""
import argparse, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg

ap = argparse.ArgumentParser(); ap.add_argument("--clips", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--src-dir", default=""); ap.add_argument("only", nargs="*")
a = ap.parse_args()
FF = cfg()["ffmpeg"]; FP = FF.replace("ffmpeg.exe", "ffprobe.exe") if FF.endswith("ffmpeg.exe") else FF.replace("ffmpeg", "ffprobe")
GRADE = "eq=contrast=1.07:saturation=1.16:brightness=-0.01,colorbalance=rh=0.05:bh=0.04:bs=0.05:rs=0.02,vignette=angle=0.5"
ENC = ["-an", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-g", "10", "-movflags", "+faststart"]
os.makedirs(a.out, exist_ok=True)

def probe(p):
    j = json.loads(subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", p],
                                  capture_output=True, text=True).stdout)
    return j["streams"][0]["width"], j["streams"][0]["height"], float(j["format"]["duration"])
def active(p, ss, h):
    r = subprocess.run([FF, "-nostdin", "-ss", f"{ss + 0.2:.2f}", "-i", p, "-t", "1.2", "-vf", "cropdetect=limit=24:round=2:reset=0", "-f", "null", "-"],
                       capture_output=True, text=True, errors="ignore").stderr
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r)
    if not m: return 0, h
    _, ch, _, cy = map(int, m[-1])
    return (0, h) if ch > h - 16 else (cy + 2, ch - 4)
def run(args): subprocess.run([FF, "-nostdin", "-v", "error", "-y"] + args, check=True)

for c in json.load(open(a.clips, encoding="utf-8")):
    name, src, ss, dur, cx, mode = c[:6]; ex = c[6] if len(c) > 6 else {}
    if a.only and name not in a.only: continue
    p = src if os.path.isabs(src) else os.path.join(a.src_dir, src)
    w, h, D = probe(p); need = dur + 0.15
    if w < h:   # fonte já vertical: sem detecção de faixas (cena escura enganaria o cropdetect); 1080x2048 corta a altura
        y0 = 0
        if w / h < 9 / 16: nh = int(w * 16 / 9) // 2 * 2; y0 = int(ex.get("cy", 0.5) * (h - nh)); h = nh
    else:
        y0, h = active(p, ss, h)
    slow = ex.get("slow", max(1.0, need / max(0.1, D - ss)))
    pre = f"setpts={slow:.4f}*PTS," if slow > 1.001 else ""
    grade = ex.get("grade", GRADE); cw = min(w, int(h * 9 / 16) // 2 * 2)
    x = int(min(max(cx * w - cw / 2, 0), w - cw)); o = lambda suf="": os.path.join(a.out, name + suf + ".mp4")
    if mode == "full":
        vf = f"{pre}crop={cw}:{h}:{x}:{y0},scale=1080:1920:flags=lanczos,unsharp=5:5:0.6,{grade}" + (f",trim=duration={need:.3f},reverse" if ex.get("reverse") else "")
        run(["-ss", f"{ss:.3f}", "-i", p, "-t", f"{need:.3f}", "-vf", vf] + ENC + [o()])
    elif mode == "card":
        xc = int((w - cw) / 2)
        run(["-ss", f"{ss:.3f}", "-i", p, "-t", f"{need:.3f}", "-vf", f"{pre}crop={cw}:{h}:{xc}:{y0},scale=540:960,boxblur=24:3,scale=1080:1920,eq=brightness=-0.18:saturation=1.3"] + ENC + [o("_bg")])
        run(["-ss", f"{ss:.3f}", "-i", p, "-t", f"{need:.3f}", "-vf", f"{pre}crop={w}:{h}:0:{y0},scale=1000:-2:flags=lanczos,{grade}"] + ENC + [o("_fg")])
    elif mode == "stutter":
        n = ex.get("n", 3); seg = dur / n
        run(["-i", p, "-vf", f"trim=start={ss:.3f}:duration={seg:.3f},setpts=PTS-STARTPTS,crop={cw}:{h}:{x}:{y0},scale=1080:1920:flags=lanczos,{grade},"
             f"loop=loop={n}:size={int(seg * 30) + 2}:start=0,trim=duration={need:.3f}"] + ENC + [o()])
    print("ok", name, f"{dur:.2f}s", f"barras y0={y0}" if y0 else "", f"slow={slow:.2f}" if slow > 1.001 else "")
