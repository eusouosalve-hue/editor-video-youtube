"""Folha de contato de candidatos de B-roll: baixa miniaturas e monta uma grade rotulada com o id.

uso: python thumbsheet.py --in cand.txt --out sheet.jpg [--cols 8]
cand.txt: uma linha por candidato "id|url_da_miniatura" (ids repetidos são ignorados)
"""
import argparse, io, urllib.request
from PIL import Image, ImageDraw, ImageFont
ap = argparse.ArgumentParser(); ap.add_argument("--in", dest="inp", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--cols", type=int, default=8)
a = ap.parse_args()
rows = []; seen = set()
for line in open(a.inp, encoding="utf-8-sig"):
    if "|" not in line: continue
    i, u = line.strip().split("|", 1)
    if i in seen: continue
    seen.add(i); rows.append((i, u))
TW, TH = 320, 180
n = len(rows); cols = a.cols; r = (n + cols - 1) // cols
sheet = Image.new("RGB", (cols * TW, r * TH), (20, 20, 20)); d = ImageDraw.Draw(sheet)
try: f = ImageFont.truetype("arial.ttf", 18)
except Exception: f = ImageFont.load_default()
for k, (i, u) in enumerate(rows):
    x, y = (k % cols) * TW, (k // cols) * TH
    try:
        req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
        im = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())).convert("RGB")
        im = im.resize((TW, int(im.height * TW / im.width))).crop((0, 0, TW, TH)); sheet.paste(im, (x, y))
    except Exception:
        pass
    d.rectangle([x, y, x + 8 + int(d.textlength(i, font=f)) + 8, y + 24], fill=(0, 0, 0))
    d.text((x + 8, y + 2), i, font=f, fill=(255, 230, 0))
sheet.save(a.out, quality=88)
print("ok", n, "candidatos ->", a.out)
