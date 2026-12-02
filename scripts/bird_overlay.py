"""Easter egg: bem-te-vi em estilo adesivo no canto superior direito, cantando nos momentos em que há passarinho no áudio.

BirdOverlay(chirps) recebe [(t0, t1), ...] em tempo do VÍDEO FINAL. Entra um pouco antes do 1º piado de cada aparição, abre o bico
em cada piado, solta notas musicais e sai voando depois de ~1 s sem piar. Tudo é função do tempo (render determinístico).
"""
import math
import numpy as np, cv2
from PIL import Image, ImageDraw

SZ = 214          # tamanho do adesivo na tela
_INK = (24, 22, 28, 255)

def _sprite(beak=0.0, blink=False, wing=0):
    S = 1000; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    OL, BR, BR2, YE, YE2, WH = _INK, (112, 76, 46, 255), (150, 106, 66, 255), (255, 210, 28, 255), (255, 170, 16, 255), (250, 250, 248, 255)
    # galho e folhas
    d.line([(1010, 792), (760, 770), (560, 782), (330, 760)], fill=OL, width=64, joint="curve"); d.line([(1010, 792), (760, 770), (560, 782), (330, 760)], fill=(122, 82, 50, 255), width=40, joint="curve")
    for (x, y, r) in ((865, 690, -30), (310, 815, 28)):
        lf = Image.new("RGBA", (220, 120), (0, 0, 0, 0)); l = ImageDraw.Draw(lf); l.ellipse((6, 10, 214, 110), fill=(64, 178, 92, 255), outline=OL, width=12); l.line((20, 60, 200, 60), fill=(30, 110, 56, 255), width=6)
        lf = lf.rotate(r, expand=True, resample=Image.BICUBIC); im.alpha_composite(lf, (x - lf.width // 2, y - lf.height // 2))
    d = ImageDraw.Draw(im)
    # cauda
    d.polygon([(630, 520), (935, 640), (900, 720), (600, 640)], fill=BR, outline=OL, width=14); d.line([(650, 575), (900, 675)], fill=BR2, width=12)
    # patas
    for x in (420, 520):
        d.line([(x, 700), (x - 8, 775)], fill=(238, 132, 40, 255), width=22); d.line([(x - 8, 770), (x - 44, 792)], fill=(238, 132, 40, 255), width=16); d.line([(x - 8, 770), (x + 26, 792)], fill=(238, 132, 40, 255), width=16)
    # corpo marrom + barriga amarela
    d.ellipse((235, 285, 715, 745), fill=BR, outline=OL, width=16)
    bel = Image.new("L", (S, S), 0); ImageDraw.Draw(bel).ellipse((245, 300, 610, 738), fill=255); body = Image.new("L", (S, S), 0); ImageDraw.Draw(body).ellipse((243, 293, 707, 737), fill=255)
    mask = Image.fromarray(np.minimum(np.asarray(bel), np.asarray(body))); yel = Image.new("RGBA", (S, S), YE); im.paste(yel, (0, 0), mask)
    sh = Image.new("L", (S, S), 0); ImageDraw.Draw(sh).ellipse((290, 560, 590, 760), fill=255); m2 = Image.fromarray(np.minimum(np.asarray(sh), np.asarray(mask))); im.paste(Image.new("RGBA", (S, S), YE2), (0, 0), m2); d = ImageDraw.Draw(im)
    # asa
    w = Image.new("RGBA", (420, 300), (0, 0, 0, 0)); wd = ImageDraw.Draw(w); wd.ellipse((10, 20, 408, 270), fill=BR2, outline=OL, width=14)
    for k in range(3): wd.arc((70 + k * 74, 70, 250 + k * 74, 270), 200, 330, fill=OL, width=9)
    w = w.rotate(-24 + (16 if wing else 0), expand=True, resample=Image.BICUBIC); im.alpha_composite(w, (690 - w.width + 34, 520 - w.height // 2 + (-14 if wing else 0))); d = ImageDraw.Draw(im)
    # bico (atrás da cabeça); abre em volta da base
    bx, by = 222, 322; ang = math.radians(4 + 30 * beak); up = math.radians(-3 - 13 * beak); L = 150
    if beak > .05: d.polygon([(bx + 10, by - 16), (bx - L * .62 * math.cos(up + .02), by + L * .62 * math.sin(up) ), (bx - L * .62 * math.cos(ang), by + L * .62 * math.sin(ang)), (bx + 10, by + 22)], fill=(205, 40, 62, 255))
    d.polygon([(bx + 14, by - 40), (bx - L * math.cos(up), by + L * math.sin(up)), (bx + 14, by + 6)], fill=(44, 42, 48, 255), outline=OL, width=10)
    d.polygon([(bx + 14, by + 2), (bx - L * .9 * math.cos(ang), by + L * .9 * math.sin(ang)), (bx + 14, by + 42)], fill=(30, 28, 34, 255), outline=OL, width=10)
    # cabeça do bem-te-vi: coroa preta, sobrancelha branca, máscara preta e garganta branca
    c = (372, 300); R = 172; hb = (c[0] - R, c[1] - R, c[0] + R, c[1] + R); hm = Image.new("L", (S, S), 0); ImageDraw.Draw(hm).ellipse(hb, fill=255); h = Image.new("RGBA", (S, S), WH); hd = ImageDraw.Draw(h)
    hd.rectangle((0, 0, S, 228), fill=(30, 28, 34, 255)); hd.polygon([(170, 222), (560, 196), (570, 262), (180, 282)], fill=WH); hd.polygon([(176, 280), (560, 256), (566, 356), (340, 372), (190, 342)], fill=(30, 28, 34, 255)); hd.ellipse((395, 112, 470, 170), fill=(255, 200, 24, 255))
    im.paste(h, (0, 0), hm); d = ImageDraw.Draw(im); d.ellipse(hb, outline=OL, width=16)
    ex, ey = 322, 302
    if blink: d.arc((ex - 40, ey - 34, ex + 40, ey + 34), 20, 160, fill=WH, width=13)
    else:
        d.ellipse((ex - 44, ey - 44, ex + 44, ey + 44), fill=WH, outline=OL, width=8); d.ellipse((ex - 34, ey - 26, ex + 22, ey + 30), fill=(14, 12, 18, 255)); d.ellipse((ex - 24, ey - 18, ex - 4, ey + 2), fill=WH)
    # borda de adesivo + sombra
    a = np.asarray(im.split()[3]); k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31)); border = cv2.dilate(a, k); rgba = np.asarray(im).astype(np.float32)
    shadow = cv2.GaussianBlur(np.roll(cv2.dilate(a, k), (16, 8), (0, 1)).astype(np.float32), (0, 0), 16) * .5
    out = np.zeros((S, S, 4), np.float32); out[..., 3] = shadow; bm = border > 0; out[bm, :3] = 255; out[bm, 3] = 255
    fa = rgba[..., 3:4] / 255; out[..., :3] = rgba[..., :3] * fa + out[..., :3] * (1 - fa); out[..., 3] = np.maximum(out[..., 3], rgba[..., 3])
    pm = out.copy(); pm[..., :3] *= pm[..., 3:4] / 255; sm = cv2.resize(pm, (SZ, SZ), interpolation=cv2.INTER_AREA); sa = np.maximum(sm[..., 3:4], 1e-3)
    sm[..., :3] = np.clip(sm[..., :3] * 255 / sa, 0, 255); return sm.astype(np.uint8)

def _note(kind, col):
    S = 240; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def shape(fill, g):
        if kind == 0:
            d.ellipse((40 - g, 150 - g, 124 + g, 212 + g), fill=fill); d.rectangle((104 - g, 34 - g, 124 + g, 184 + g), fill=fill); d.polygon([(114, 30), (198 + g, 70), (198 + g, 116 + g), (114, 82)], fill=fill)
        else:
            for x in (22, 132): d.ellipse((x - g, 160 - g, x + 76 + g, 216 + g), fill=fill)
            d.rectangle((82 - g, 42 - g, 100 + g, 192 + g), fill=fill); d.rectangle((192 - g, 42 - g, 210 + g, 192 + g), fill=fill); d.polygon([(82 - g, 30 - g), (210 + g, 30 - g), (210 + g, 84 + g), (82 - g, 84 + g)], fill=fill)
    shape((255, 255, 255, 255), 16); shape(_INK, 7); shape(col + (255,), 0)
    return cv2.resize(np.asarray(im), (58, 58), interpolation=cv2.INTER_AREA)

def _blend(fr, spr, x, y, a=1.0):
    h, w = spr.shape[:2]; H, W = fr.shape[:2]; x0, y0 = max(x, 0), max(y, 0); x1, y1 = min(x + w, W), min(y + h, H)
    if x1 <= x0 or y1 <= y0: return
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32); m = s[..., 3:4] / 255 * a; r = fr[y0:y1, x0:x1].astype(np.float32); fr[y0:y1, x0:x1] = (r * (1 - m) + s[..., :3] * m).astype(np.uint8)

class BirdOverlay:
    def __init__(self, chirps, W=1920, margin=(0, 8), gap=2.6, tail=1.0, lead=.38):
        self.ch = sorted((float(a), float(b)) for a, b in chirps); self.W = W; self.mx, self.my = margin; self.lead, self.tail = lead, tail; self.win = []
        for a, b in self.ch:
            if self.win and a - self.win[-1][1] <= gap: self.win[-1][1] = b
            else: self.win.append([a, b])
        self.win = [(a - lead, b + tail) for a, b in self.win]
        self.spr = {(b, bl, w): _sprite(b / 3, bool(bl), w) for b in range(4) for bl in (0, 1) for w in (0, 1)}
        self.notes = [_note(0, (255, 210, 40)), _note(1, (255, 74, 150)), _note(0, (70, 214, 255))]
    def windows(self): return list(self.win)
    def active(self, t): return any(a <= t < b for a, b in self.win)
    def draw(self, fr, t):
        w = next(((a, b) for a, b in self.win if a <= t < b), None)
        if w is None: return
        a, b = w; p_in = min(1, (t - a) / self.lead); q = 1 - p_in; back = 1 + 2.7 * (p_in - 1) ** 3 + 1.7 * (p_in - 1) ** 2; p_out = max(0, (t - (b - .3)) / .3)
        dx = int(250 * (1 - back) + 300 * p_out ** 2); dy = int(-250 * (1 - back) - 280 * p_out ** 2); sing = 0.0; since = 9.0
        for c0, c1 in self.ch:
            if c0 - .03 <= t < c1 + .05: sing = max(sing, abs(math.sin((t - c0) * math.pi * 7.5)) * .55 + .45)
            if c0 <= t: since = min(since, t - c0)
        beak = int(round(sing * 3)); blink = (t % 2.7) < .09 and beak == 0; wing = 1 if p_out > 0 or q > .2 or (sing > 0 and int(t * 14) % 2 == 0) else 0
        if p_out > 0: wing = int(t * 26) % 2
        spr = self.spr[(beak, int(blink), wing)]; bob = math.sin(t * 5.2) * 3.5 + (-7 * sing); sq = 1 + .045 * sing
        s2 = cv2.resize(spr, (int(SZ / sq), int(SZ * sq)), interpolation=cv2.INTER_LINEAR) if sing > 0 else spr
        x = self.W - SZ - self.mx + dx + (SZ - s2.shape[1]) // 2; y = self.my + dy + int(bob) + SZ - s2.shape[0]
        # notas: nascem no bico e saem para a esquerda, ondulando (sem sair do topo da tela)
        if p_out == 0:
            for i, (c0, _) in enumerate(self.ch):
                for j in range(2):
                    e = t - (c0 + j * .11)
                    if 0 <= e < 1.0 and a <= c0 <= b:
                        k = (i * 2 + j) % 3; n = self.notes[k]; pr = e / 1.0; sc = min(1, e / .12) * (1 + .1 * math.sin(e * 9)); nn = cv2.resize(n, (max(4, int(58 * sc)), max(4, int(58 * sc))), interpolation=cv2.INTER_LINEAR)
                        nx = int(x + 26 - 40 - (70 + 28 * j) * pr * 2.0); ny = int(self.my + 66 + (30 if j else -8) + 28 * math.sin(pr * 6.3 + i) - 18 * pr)
                        _blend(fr, nn, nx, max(2, ny), min(1, (1 - pr) * 2.6))
        _blend(fr, s2, x, y)
