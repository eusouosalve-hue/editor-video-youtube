"""Thumbnail 16:9 "pessoa no centro + logos/telas flutuando ao redor + frase com palavra destacada em caixa".

Estilo inspirado em thumbs de criadores tech: fundo escuro com cards flutuando em profundidade (desfoque por
camada, perspectiva curvada para o centro), pessoa recortada no centro e frase grande embaixo, com a palavra-chave
numa caixa de cor de destaque.

uso:
  python thumbnail_collage.py --photo "<foto>" --logos "<pasta com png>" --order chatgpt,claude,gemini,deepseek,grok,perplexity \
      --style cards --text "A bolha das" --hl "IAs" --name thumb_A --out-dir "<pasta>"
  --style bubbles   -> logos dentro de bolhas de sabão (uma estourando)
  --names "ChatGPT,Claude,..."  nomes exibidos nos cards de chat (mesma ordem de --order)
  --head-w 640 (largura da cabeça na thumb) --head-y 95 (topo do cabelo) --color "#A4EA4F"
Logos: PNG com transparência (Wikimedia Commons serve PNG de SVG). Wordmarks (ícone + nome) são cortados no ícone.
"""
import argparse, os, sys, math
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, hex2rgb

ap = argparse.ArgumentParser()
ap.add_argument("--photo", required=True); ap.add_argument("--logos", required=True)
ap.add_argument("--order", required=True); ap.add_argument("--names", default="")
ap.add_argument("--style", default="cards", choices=["cards", "bubbles"])
ap.add_argument("--text", required=True); ap.add_argument("--hl", default="")
ap.add_argument("--name", default="thumbnail"); ap.add_argument("--out-dir", required=True)
ap.add_argument("--color", default="#A4EA4F"); ap.add_argument("--head-w", type=float, default=640)
ap.add_argument("--head-y", type=int, default=95); ap.add_argument("--text-size", type=int, default=150)
ap.add_argument("--white-logos", default="grok", help="logos pretos que viram brancos")
a = ap.parse_args()
C = cfg(); FONT = os.path.join(C["assets"], "Inter.ttf")
W, H = 1920, 1080
ACC = np.array(hex2rgb(a.color), np.float32) / 255
rng = np.random.default_rng(7)

def imread_u(p, flags=cv2.IMREAD_UNCHANGED):
    return cv2.imdecode(np.fromfile(p, dtype=np.uint8), flags)
def imwrite_u(p, img, params=()):
    ok, buf = cv2.imencode(os.path.splitext(p)[1], img, list(params)); buf.tofile(p)
def font(sz, wght=900):
    f = ImageFont.truetype(FONT, sz); f.set_variation_by_axes([32, wght]); return f

# ---------------------------------------------------------------- logos
def load_logo(key):
    im = Image.open(os.path.join(a.logos, key + ".png")).convert("RGBA")
    arr = np.asarray(im).astype(np.float32) / 255
    al = arr[..., 3]
    cols = np.where(al.max(0) > 0.1)[0]; rows = np.where(al.max(1) > 0.1)[0]
    arr = arr[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
    al = arr[..., 3]
    h, w = al.shape
    if w > h * 1.6:  # wordmark: fica só com o ícone (1º bloco de colunas antes de um vão)
        occ = al.max(0) > 0.1; gap = 0; end = w
        for x in range(w):
            if occ[x]: gap = 0
            else:
                gap += 1
                if gap >= max(6, h // 12): end = x - gap + 1; break
        arr = arr[:, :end]
        rows = np.where(arr[..., 3].max(1) > 0.1)[0]; arr = arr[rows[0]:rows[-1] + 1]
    if key == "chatgpt":  # ladrilho verde -> só o nó branco
        rgb = arr[..., :3]; white = np.clip((rgb.min(-1) - 0.75) / 0.2, 0, 1) * arr[..., 3]
        arr = np.dstack([np.ones_like(rgb), white])
    if key in a.white_logos.split(","):
        arr = np.dstack([np.ones_like(arr[..., :3]), arr[..., 3]])
    if key == "perplexity":  # teal escuro some no fundo escuro -> clareia
        arr[..., :3] = np.clip(arr[..., :3] * 0.4 + np.array([0.13, 0.75, 0.80]) * 0.6, 0, 1)
    # quadrado com margem
    h, w = arr.shape[:2]; s = max(h, w)
    sq = np.zeros((s, s, 4), np.float32); sq[(s - h) // 2:(s - h) // 2 + h, (s - w) // 2:(s - w) // 2 + w] = arr
    return Image.fromarray((sq * 255).astype(np.uint8), "RGBA")

KEYS = a.order.split(",")
NAMES = dict(zip(KEYS, a.names.split(","))) if a.names else {k: k.capitalize() for k in KEYS}
LOGOS = {k: load_logo(k) for k in KEYS}

# ---------------------------------------------------------------- cards (RGBA PIL)
def rrect(sz, r, fill, outline=None, width=2):
    im = Image.new("RGBA", sz, (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, sz[0] - 1, sz[1] - 1], r, fill=fill, outline=outline, width=width); return im

def card_tile(key, s=260):
    im = rrect((s, s), int(s * 0.22), (20, 22, 26, 245), (255, 255, 255, 38), 3)
    g = Image.new("RGBA", (s, s), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)  # brilho sutil no topo
    gd.rounded_rectangle([4, 4, s - 5, s // 2], int(s * 0.2), fill=(255, 255, 255, 14))
    im.alpha_composite(g)
    lg = LOGOS[key].resize((int(s * 0.6),) * 2, Image.LANCZOS)
    im.alpha_composite(lg, ((s - lg.width) // 2, (s - lg.height) // 2)); return im

def card_chat(key, w=460, h=290):
    im = rrect((w, h), 24, (18, 20, 24, 240), (255, 255, 255, 34), 2); d = ImageDraw.Draw(im)
    lg = LOGOS[key].resize((44, 44), Image.LANCZOS); im.alpha_composite(lg, (22, 18))
    d.text((78, 40), NAMES[key], font=font(28, 650), fill=(235, 238, 240, 255), anchor="lm")
    d.line([(0, 76), (w, 76)], fill=(255, 255, 255, 22), width=2)
    y = 96
    bw = int(w * rng.uniform(0.38, 0.55))  # bolha do usuário à direita
    d.rounded_rectangle([w - 22 - bw, y, w - 22, y + 34], 17, fill=(52, 56, 62, 255)); y += 52
    for i in range(3):
        lw = int((w - 44) * rng.uniform(0.55, 0.95))
        d.rounded_rectangle([22, y, 22 + lw, y + 16], 8, fill=(72, 76, 82, 255)); y += 30
    d.rounded_rectangle([22, h - 58, w - 22, h - 18], 20, outline=(255, 255, 255, 40), width=2)
    return im

def card_chart(w=440, h=280):
    im = rrect((w, h), 24, (18, 20, 24, 240), (255, 255, 255, 34), 2); d = ImageDraw.Draw(im)
    d.rounded_rectangle([22, 22, 180, 40], 9, fill=(72, 76, 82, 255))
    d.text((w - 30, 32), "▼", font=font(30, 800), fill=(240, 70, 70, 255), anchor="mm")
    for gy in range(80, h - 20, 45): d.line([(22, gy), (w - 22, gy)], fill=(255, 255, 255, 16), width=1)
    n = 26; xs = np.linspace(26, w - 26, n)
    base = np.r_[np.linspace(0.25, 0.12, 14), np.linspace(0.18, 0.86, n - 14)]
    ys = 70 + (h - 100) * np.clip(base + rng.normal(0, 0.035, n), 0.05, 0.95)
    pts = list(zip(xs.astype(int), ys.astype(int)))
    area = Image.new("RGBA", (w, h), (0, 0, 0, 0)); ad = ImageDraw.Draw(area)
    ad.polygon(pts + [(int(xs[-1]), h - 20), (int(xs[0]), h - 20)], fill=(240, 70, 70, 40))
    im.alpha_composite(area); d = ImageDraw.Draw(im)
    d.line(pts, fill=(245, 80, 80, 255), width=5, joint="curve"); return im

# ---------------------------------------------------------------- layering
canvas = np.zeros((H, W, 3), np.float32)
def place(card, cx, cy, scale=1.0, yaw=None, roll=0.0, blur=0.0, dim=1.0, f=1500.0, shadow=True):
    arr = np.asarray(card).astype(np.float32) / 255
    h, w = arr.shape[:2]
    if yaw is None: yaw = -(cx - W / 2) / (W / 2) * 32
    ya, ro = math.radians(yaw), math.radians(roll)
    dst = []
    for (x, y) in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
        x, y = x * scale, y * scale
        x, y = x * math.cos(ro) - y * math.sin(ro), x * math.sin(ro) + y * math.cos(ro)
        X, Z = x * math.cos(ya), x * math.sin(ya)
        dst.append((cx + X * f / (f + Z), cy + y * f / (f + Z)))
    M = cv2.getPerspectiveTransform(np.float32([(0, 0), (w, 0), (w, h), (0, h)]), np.float32(dst))
    lay = cv2.warpPerspective(arr, M, (W, H), flags=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    sh = cv2.GaussianBlur(lay[..., 3], (0, 0), 18 * scale + blur)  # sombra
    global canvas
    if shadow: canvas *= 1 - 0.55 * np.roll(sh, int(14 * scale), 0)[..., None] * min(1, dim + 0.2)
    if blur > 0: lay = cv2.GaussianBlur(lay, (0, 0), blur)
    al = lay[..., 3:4]
    canvas = canvas * (1 - al) + lay[..., :3] * dim * al

def bg_base():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.ones((H, W, 3), np.float32) * np.array([0.035, 0.04, 0.045], np.float32)
    g += np.exp(-(((xx - 960) / 760) ** 2 + ((yy - 380) / 420) ** 2))[..., None] * np.array([0.06, 0.075, 0.07])
    g += np.exp(-(((xx - 960) / 420) ** 2 + ((yy - 330) / 260) ** 2))[..., None] * ACC * 0.10
    return g, yy, xx

canvas, YY, XX = bg_base()

if a.style == "cards":
    K = KEYS
    far = [("chat", K[2], 470, 150), ("chat", K[3], 1450, 140), ("tile", K[4], 790, 340), ("chat", K[1], 1170, 350),
           ("chat", K[5], 260, 600), ("chart", None, 1680, 610), ("chat", K[0], 960, 110), ("chat", K[2], 1500, 880),
           ("chat", K[4], 420, 900), ("tile", K[5], 1250, 120)]
    mid = [("chat", K[0], 230, 230), ("chat", K[1], 1700, 230), ("chat", K[2], 610, 580), ("chart", None, 1330, 610),
           ("chat", K[5], 150, 810), ("chat", K[0], 1770, 860), ("chat", K[3], 1560, 660)]
    near = [("tile", K[0], 330, 440, 1.0), ("tile", K[1], 1600, 410, 1.0), ("tile", K[2], 610, 210, 0.78),
            ("tile", K[3], 1330, 205, 0.78), ("tile", K[4], 150, 760, 0.62), ("tile", K[5], 1790, 770, 0.62)]
    def mk(kind, key, sc):
        return card_tile(key) if kind == "tile" else card_chat(key) if kind == "chat" else card_chart()
    for kind, key, x, y in far: place(mk(kind, key, 1), x, y, 0.62, roll=rng.uniform(-4, 4), blur=3.0, dim=0.5)
    for kind, key, x, y in mid: place(mk(kind, key, 1), x, y, 0.82, roll=rng.uniform(-4, 4), blur=1.1, dim=0.8)
    NEAR = near
else:
    NEAR = []

# ---------------------------------------------------------------- bolhas
def bubble(R, key=None, popping=False):
    s = int(R * 2.6); c = s / 2
    yy, xx = np.mgrid[0:s, 0:s].astype(np.float32)
    dx, dy = (xx - c) / R, (yy - c) / R; r = np.sqrt(dx * dx + dy * dy); ang = np.arctan2(dy, dx)
    inside = np.clip((1 - r) * R / 1.5, 0, 1)
    fres = np.clip(r, 0, 1) ** 7
    t = ang / (2 * np.pi) * 2 + r * 1.6 + np.sin(ang * 3) * 0.15  # múltiplo inteiro: sem emenda em ±180°
    irid = 0.55 + 0.45 * np.cos(2 * np.pi * (t[..., None] + np.array([0, 0.33, 0.67])))
    col = irid * 0.55 + 0.45
    alpha = inside * (0.06 + 0.8 * fres)
    if popping:  # sobra só o aro, quebrado em pedaços
        keep = np.sin(ang * 4 + 0.6) + 0.6 * np.sin(ang * 7 + 2.0) > 0.35
        alpha = inside * 0.9 * np.clip(r, 0, 1) ** 14 * keep
    sp = np.exp(-(((xx - c + R * 0.42) / (R * 0.22)) ** 2 + ((yy - c + R * 0.48) / (R * 0.13)) ** 2))
    sp2 = np.exp(-(((xx - c - R * 0.45) / (R * 0.10)) ** 2 + ((yy - c - R * 0.5) / (R * 0.07)) ** 2)) * 0.5
    if popping: sp *= 0.3; sp2 *= 0
    rgb = col * alpha[..., None] + (sp + sp2)[..., None]
    A = np.clip(alpha + sp + sp2, 0, 1)
    rgba = np.dstack([np.clip(rgb / np.maximum(A, 1e-3)[..., None], 0, 1), A])
    im = Image.fromarray((rgba * 255).astype(np.uint8), "RGBA")
    if key:
        lg = LOGOS[key].resize((int(R * 1.05),) * 2, Image.LANCZOS)
        base = Image.new("RGBA", (s, s), (0, 0, 0, 0)); base.alpha_composite(lg, (int(c - lg.width / 2), int(c - lg.height / 2)))
        base.alpha_composite(im); im = base
    if popping:  # pedaços do filme voando + gotículas
        d = ImageDraw.Draw(im)
        for k in range(9):
            rr = R * rng.uniform(1.06, 1.2); st = rng.uniform(0, 360); ext = rng.uniform(10, 26)
            d.arc([c - rr, c - rr, c + rr, c + rr], st, st + ext, fill=(225, 240, 255, int(rng.uniform(120, 200))),
                  width=max(2, int(R * 0.018)))
        for k in range(46):
            th = rng.uniform(0, 2 * np.pi); rr = R * rng.uniform(0.95, 1.28); sz = R * rng.uniform(0.012, 0.035)
            x, y = c + rr * math.cos(th), c + rr * math.sin(th)
            d.ellipse([x - sz, y - sz, x + sz, y + sz], fill=(230, 245, 255, int(rng.uniform(140, 240))))
    return im

if a.style == "bubbles":
    for i in range(16):  # bolhas vazias ao fundo
        R = rng.uniform(30, 85); x = rng.uniform(80, W - 80); y = rng.uniform(60, H - 160)
        place(bubble(R), x, y, 1.0, yaw=0, blur=rng.uniform(2.5, 6), dim=0.55, shadow=False)
    K = KEYS
    NEAR = [("bub", K[0], 330, 430, 175, True), ("bub", K[1], 1590, 400, 165, False), ("bub", K[2], 600, 185, 110, False),
            ("bub", K[3], 1340, 180, 112, False), ("bub", K[4], 165, 790, 92, False), ("bub", K[5], 1770, 780, 92, False)]

# ---------------------------------------------------------------- pessoa
src = imread_u(a.photo, cv2.IMREAD_COLOR)
if src is None: raise SystemExit("não consegui abrir a foto")
while src.shape[1] > 3400: src = cv2.resize(src, (src.shape[1] // 2, src.shape[0] // 2), interpolation=cv2.INTER_AREA)
frame = cv2.cvtColor(src, cv2.COLOR_BGR2RGB).astype(np.float32) / 255
ih, iw = frame.shape[:2]
os.makedirs(a.out_dir, exist_ok=True)
mask_cache = os.path.join(a.out_dir, os.path.splitext(os.path.basename(a.photo))[0] + f"_mask{iw}.png")
if os.path.exists(mask_cache):
    mask = imread_u(mask_cache, cv2.IMREAD_GRAYSCALE)
else:
    from rembg import remove, new_session
    mk = remove(Image.fromarray((frame * 255).astype(np.uint8)), session=new_session("birefnet-portrait"),
                only_mask=True, post_process_mask=False)
    mask = np.asarray(mk); imwrite_u(mask_cache, mask)
mask = mask.astype(np.float32) / 255
rows = np.where(mask.max(1) > 0.5)[0]; top = int(rows[0])
band = mask[top:top + int(0.12 * ih)]; cx = float((band * np.arange(iw)[None, :]).sum() / max(band.sum(), 1))
ym = min(ih - 1, top + int(0.20 * ih)); row = mask[ym] > 0.5
l = r = int(cx)
while l > 0 and row[l - 1]: l -= 1
while r < iw - 1 and row[r + 1]: r += 1
S = a.head_w / max(r - l, 50)
M = np.float32([[S, 0, 960 - S * cx], [0, S, a.head_y - S * top]])
bottom = a.head_y + S * (ih - top)
print(f"cabeça larg={r - l}px escala={S:.3f} base da foto em y={bottom:.0f}")
fg = cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_AREA if S < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
m = cv2.warpAffine(mask, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
m = np.clip((cv2.GaussianBlur(m, (0, 0), 1.0) - 0.08) / 0.84, 0, 1)
if bottom < H + 5:  # pessoa termina antes da base: dissolve no escuro
    m *= np.clip((bottom - 6 - YY) / 110, 0, 1)
m = m[..., None]
# cor: contraste, leve quente, sombra lateral
p = np.clip((fg - 0.5) * 1.18 + 0.5 - 0.06, 0, 1) * np.array([1.03, 1.0, 0.95], np.float32)
lumv = p.mean(-1, keepdims=True); p = np.clip(lumv + (p - lumv) * 1.08, 0, 1)
p *= 1 - 0.38 * np.clip(((XX - 960) / 820) ** 2 + ((YY - 420) / 820) ** 2, 0, 1)[..., None]
edge = np.clip(m[..., 0] - cv2.GaussianBlur(m[..., 0], (0, 0), 7), 0, 1)
edge = cv2.GaussianBlur(edge, (0, 0), 2.5)[..., None] * np.clip(1.15 - YY / 800, 0, 1)[..., None]
p = np.clip(p + edge * (0.35 + 0.65 * ACC) * 0.55, 0, 1)

# halo atrás da pessoa + escurece o fundo ao redor dela (separação)
halo = cv2.GaussianBlur(m[..., 0], (0, 0), 60)[..., None]
canvas = canvas * (1 - 0.35 * halo) + ACC * 0.10 * cv2.GaussianBlur(m[..., 0], (0, 0), 90)[..., None]
canvas = canvas * (1 - m) + p * m

# elementos na frente (cards grandes ou bolhas) — ficam nas laterais, não cobrem o rosto
for it in NEAR:
    if it[0] == "bub":
        _, key, x, y, R, pop = it; place(bubble(R, key, pop), x, y, 1.0, yaw=0, shadow=False)
    else:
        kind, key, x, y, sc = it; place(card_tile(key), x, y, sc, roll=rng.uniform(-5, 5))

# vinheta + gradiente embaixo para o texto
canvas *= 1 - 0.55 * np.clip(((XX - 960) / 1150) ** 2 + ((YY - 480) / 760) ** 2, 0, 1)[..., None]
canvas *= 1 - 0.55 * np.clip((YY - 760) / 320, 0, 1)[..., None]

# ---------------------------------------------------------------- texto
TS = a.text_size
fw = font(TS, 900)
words = a.text.strip(); hl = a.hl.strip()
gap = TS * 0.28; pad_x, pad_y = TS * 0.16, TS * 0.06
w1 = fw.getlength(words) if words else 0
w2 = fw.getlength(hl) + 2 * pad_x if hl else 0
total = w1 + (gap if words and hl else 0) + w2
if total > W - 160:
    TS = int(TS * (W - 160) / total); return_scale = True
    fw = font(TS, 900); gap = TS * 0.28; pad_x, pad_y = TS * 0.16, TS * 0.06
    w1 = fw.getlength(words) if words else 0; w2 = fw.getlength(hl) + 2 * pad_x if hl else 0
    total = w1 + (gap if words and hl else 0) + w2
x0 = (W - total) / 2; yc = H - TS * 0.80
asc, desc = fw.getmetrics()
txt = Image.new("RGBA", (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(txt)
shadow = Image.new("L", (W, H), 0); sd = ImageDraw.Draw(shadow)
if words:
    td.text((x0, yc), words, font=fw, fill=(255, 255, 255, 255), anchor="lm")
    sd.text((x0, yc + 6), words, font=fw, fill=255, anchor="lm")
if hl:
    bx = x0 + w1 + (gap if words else 0)
    bb = fw.getbbox("Hg", anchor="lm")  # altura de caixa consistente
    box = [bx, yc + bb[1] - pad_y, bx + w2, yc + bb[3] + pad_y * 0.4]
    acc8 = tuple(int(c * 255) for c in ACC)
    sd.rectangle(box, fill=255)
    td.rectangle(box, fill=acc8 + (255,))
    td.text((bx + pad_x, yc), hl, font=fw, fill=(10, 14, 6, 255), anchor="lm")
sh = cv2.GaussianBlur(np.asarray(shadow, np.float32) / 255, (0, 0), 14)[..., None]
canvas = canvas * (1 - 0.75 * sh)
tarr = np.asarray(txt).astype(np.float32) / 255
canvas = canvas * (1 - tarr[..., 3:4]) + tarr[..., :3] * tarr[..., 3:4]

canvas = np.clip(canvas + rng.normal(0, 0.010, canvas.shape).astype(np.float32), 0, 1)
out = (canvas * 255).astype(np.uint8)
out = cv2.addWeighted(out, 1.3, cv2.GaussianBlur(out, (0, 0), 1.0), -0.3, 0)
bgr = cv2.cvtColor(out, cv2.COLOR_RGB2BGR)
imwrite_u(os.path.join(a.out_dir, a.name + "_1920x1080.png"), bgr)
imwrite_u(os.path.join(a.out_dir, a.name + "_1280x720.jpg"), cv2.resize(bgr, (1280, 720), interpolation=cv2.INTER_AREA),
          [cv2.IMWRITE_JPEG_QUALITY, 92])
print("ok ->", os.path.join(a.out_dir, a.name + "_1280x720.jpg"))
