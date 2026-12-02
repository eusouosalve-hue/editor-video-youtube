"""Thumbnail 16:9 estilo "texto gigante brilhante atrás da pessoa" (glow + aberração cromática RGB).

uso:
  python thumbnail.py --photo "<foto>" --text "F#DEU" --accent-chars "#" --name thumbnail_A --out-dir "<pasta>"
  python thumbnail.py --photo "<foto>" --text "FUDEU" --bar "CENSURADO" --name thumbnail_B --out-dir "<pasta>"
opções: --color "#83E509" (cor de destaque) --scale 1.0 (ajuste fino do tamanho da pessoa) --head-y 262 (onde fica o topo da cabeça)
Gera <name>_1280x720.jpg (para upload) e <name>_1920x1080.png. Recorte com rembg birefnet-portrait (baixa ~1 GB na 1ª vez).
"""
import argparse, os, sys
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, hex2rgb

ap = argparse.ArgumentParser()
ap.add_argument("--photo", required=True); ap.add_argument("--text", required=True)
ap.add_argument("--accent-chars", default=""); ap.add_argument("--bar", default="")
ap.add_argument("--name", default="thumbnail"); ap.add_argument("--out-dir", required=True)
ap.add_argument("--color", default="#83E509"); ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--head-y", type=int, default=262)
a = ap.parse_args()
C = cfg(); FONT = os.path.join(C["assets"], "Inter.ttf")
W, H = 1920, 1080
ACC = np.array(hex2rgb(a.color), np.float32) / 255

def imread_u(p):  # suporta caminhos com acento
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), cv2.IMREAD_COLOR)
def imwrite_u(p, img, params=()):
    ok, buf = cv2.imencode(os.path.splitext(p)[1], img, list(params)); buf.tofile(p)

src = imread_u(a.photo)
if src is None: raise SystemExit("não consegui abrir a foto")
frame = cv2.cvtColor(src, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
ih, iw = frame.shape[:2]
mask_cache = os.path.splitext(a.photo)[0] + "_mask.png"
mask_cache = os.path.join(a.out_dir, os.path.basename(mask_cache))
os.makedirs(a.out_dir, exist_ok=True)
if os.path.exists(mask_cache):
    mask = cv2.imdecode(np.fromfile(mask_cache, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
else:
    from rembg import remove, new_session
    mk = remove(Image.fromarray((frame * 255).astype(np.uint8)), session=new_session("birefnet-portrait"),
                only_mask=True, post_process_mask=False)
    mask = np.asarray(mk); imwrite_u(mask_cache, mask)
mask = mask.astype(np.float32) / 255

# ---- localizar cabeça: topo, centro e largura
rows = np.where(mask.max(1) > 0.5)[0]
top = int(rows[0])
band = mask[top:top + int(0.12 * ih)]
cols = np.arange(iw)[None, :]
cx = float((band * cols).sum() / max(band.sum(), 1))
ym = min(ih - 1, top + int(0.20 * ih)); row = mask[ym] > 0.5
l = int(cx); r = int(cx)
while l > 0 and row[l - 1]: l -= 1
while r < iw - 1 and row[r + 1]: r += 1
head_w = max(r - l, 50)
S = 570.0 / head_w * a.scale
tx, ty = 960, a.head_y
M = np.float32([[S, 0, tx - S * cx], [0, S, ty - S * top]])
print(f"cabeça: topo={top} centro_x={cx:.0f} largura={head_w}px -> escala {S:.2f}")
if ty + S * (ih - top) < H: print("aviso: a foto não cobre a base da thumb (pessoa vai 'flutuar'); use uma foto com mais corpo")

fg = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_CUBIC if S > 1 else cv2.INTER_AREA, borderMode=cv2.BORDER_REFLECT)
m = cv2.warpAffine(mask, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
m = np.clip((cv2.GaussianBlur(m, (0, 0), 1.2) - 0.08) / 0.84, 0, 1)[..., None]

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
bg = cv2.GaussianBlur(fg, (0, 0), 14); lum = bg.mean(2, keepdims=True)
bg = (lum * 0.55 + bg * 0.45) * 0.26 * np.array([0.92, 1.0, 0.95], np.float32)
bg += np.exp(-(((xx - 960) / 900) ** 2 + ((yy - 300) / 330) ** 2))[..., None] * ACC * 0.22
bg *= 1 - 0.55 * np.clip(((xx - 960) / 1100) ** 2 + ((yy - 520) / 760) ** 2, 0, 1)[..., None]

p = np.clip((fg - 0.5) * 1.12 + 0.5 - 0.03, 0, 1) * np.array([1.03, 1.0, 0.96], np.float32)
p *= 1 - 0.35 * np.clip(((xx - 960) / 1000) ** 2 + ((yy - 640) / 700) ** 2, 0, 1)[..., None]
edge = np.clip(m[..., 0] - cv2.GaussianBlur(m[..., 0], (0, 0), 6), 0, 1)
edge = cv2.GaussianBlur(edge, (0, 0), 2)[..., None] * np.clip(1.1 - yy / 700, 0, 1)[..., None]
p = np.clip(p + edge * (0.6 + 0.4 * ACC) * 0.45, 0, 1)

# ---- texto
WHITE = np.array([1, 1, 1], np.float32)
size = 400; tracking = -0.035
def font(sz):
    f = ImageFont.truetype(FONT, sz); f.set_variation_by_axes([32, 900]); return f
def text_width(sz):
    f = font(sz); return sum(f.getlength(c) for c in a.text) + tracking * sz * (len(a.text) - 1)
while text_width(size) > 1600 and size > 160: size -= 10
f = font(size); YC = 255
x = (W - text_width(size)) / 2
layers = []
for ch in a.text:
    im = Image.new("L", (W, H), 0); ImageDraw.Draw(im).text((x, YC), ch, font=f, fill=255, anchor="lm")
    col = ACC if ch in a.accent_chars else WHITE
    layers.append((np.asarray(im, np.float32) / 255, col))
    x += f.getlength(ch) + tracking * size

glow = np.zeros((H, W, 3), np.float32)
for al, col in layers:
    al = cv2.GaussianBlur(al, (0, 0), 1.3)
    rr = np.roll(al, -11, axis=1); bb = np.roll(al, 11, axis=1)
    fr = np.stack([np.clip(rr - al, 0, 1), np.clip(rr - al, 0, 1) * 0.35, np.clip(bb - al, 0, 1)], -1)
    glow += fr * 0.95 + cv2.GaussianBlur(al, (0, 0), 18)[..., None] * col * 0.75 + cv2.GaussianBlur(al, (0, 0), 70)[..., None] * col * 0.55
base = np.clip(bg + glow, 0, 1)
for al, col in layers:
    al = cv2.GaussianBlur(al, (0, 0), 1.3)[..., None]; base = base * (1 - al) + col * al

if a.bar:
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); fb = ImageFont.truetype(FONT, 60); fb.set_variation_by_axes([32, 850])
    accb = tuple(int(c * 255) for c in ACC) + (255,)
    bw = int(fb.getlength(a.bar)) + 160; bh = 124
    bar = Image.new("RGBA", (bw, bh), (14, 18, 10, 255)); bd = ImageDraw.Draw(bar)
    bd.rectangle([0, 0, bw - 1, 7], fill=accb); bd.rectangle([0, bh - 8, bw - 1, bh - 1], fill=accb)
    bd.text((bw / 2, bh / 2 + 2), a.bar, font=fb, fill=accb, anchor="mm")
    bar = bar.rotate(-5, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(bar, (int(640 - bar.width / 2), int(YC - bar.height / 2 - 18)))
    arr = np.asarray(im, np.float32) / 255
    base = base * (1 - cv2.GaussianBlur(arr[..., 3], (0, 0), 16)[..., None] * 0.6)
    base = base * (1 - arr[..., 3:4]) + arr[..., :3] * arr[..., 3:4]

comp = base * (1 - m) + p * m
comp = np.clip(comp + cv2.GaussianBlur(glow, (0, 0), 40) * m * 0.18, 0, 1)
comp = np.clip(comp + np.random.default_rng(3).normal(0, 0.012, comp.shape).astype(np.float32), 0, 1)
out = (comp * 255).astype(np.uint8)
out = cv2.addWeighted(out, 1.35, cv2.GaussianBlur(out, (0, 0), 1.0), -0.35, 0)
bgr = cv2.cvtColor(out, cv2.COLOR_RGB2BGR)
imwrite_u(os.path.join(a.out_dir, a.name + "_1920x1080.png"), bgr)
imwrite_u(os.path.join(a.out_dir, a.name + "_1280x720.jpg"), cv2.resize(bgr, (1280, 720), interpolation=cv2.INTER_AREA),
          [cv2.IMWRITE_JPEG_QUALITY, 92])
print("ok ->", os.path.join(a.out_dir, a.name + "_1280x720.jpg"))
