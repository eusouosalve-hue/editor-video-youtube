"""Acabamento "caro": texto cinético, cards de vídeo, transições, look de filme e micro-UI.

Mecânica medida quadro a quadro no material de treino 1 (ver references/acabamento_caro.md). Tudo é função do tempo `t`
(segundos do vídeo final), sem estado: a prévia e o render dão o mesmo quadro. Quadros são RGB uint8 (H, W, 3).
"""
import math, os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

FPS = 30.0

# ------------------------------------------------------------------ easing
def clamp(p): return min(1.0, max(0.0, p))
def expo_out(p): p = clamp(p); return 1.0 if p >= 1 else 1 - 2 ** (-10 * p)
def expo_in(p): p = clamp(p); return 0.0 if p <= 0 else 2 ** (10 * (p - 1))
def smooth(p): p = clamp(p); return p * p * (3 - 2 * p)
def spring(tau, decay=6.0, freq=1.9):
    """1 no início, cruza 0, passa do ponto (overshoot) e assenta em 0."""
    return 1.0 if tau <= 0 else math.exp(-decay * tau) * math.cos(2 * math.pi * freq * tau)
def hex2rgb(h): h = h.lstrip("#"); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
BG_NAMES = {"white": "#FEFEFE", "black": "#000000", "gray": "#C8C8C8", "green": "#184230"}
def bg_rgb(name, theme="#0E0E12"):
    return hex2rgb(theme if name == "theme" else BG_NAMES.get(name, name))

def blend(dst, src, x, y, a=1.0):
    if a <= 0.003: return
    h, w = src.shape[:2]; x0, y0 = max(0, x), max(0, y); x1, y1 = min(dst.shape[1], x + w), min(dst.shape[0], y + h)
    if x1 <= x0 or y1 <= y0: return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x]; al = s[..., 3:4].astype(np.float32) * (a / 255.0)
    d = dst[y0:y1, x0:x1].astype(np.float32); dst[y0:y1, x0:x1] = (d + (s[..., :3].astype(np.float32) - d) * al).astype(np.uint8)

def font(path, size, wght=None):
    f = ImageFont.truetype(path, int(size))
    if wght:
        try:
            ax = f.get_variation_axes(); vals = []
            for a in ax:
                nm = (a.get("name") or b""); nm = nm.decode() if isinstance(nm, bytes) else nm
                if "eight" in nm: vals.append(min(a["maximum"], max(a["minimum"], wght)))
                elif "ptical" in nm: vals.append(min(a["maximum"], max(a["minimum"], size)))
                else: vals.append(a["default"])
            f.set_variation_by_axes(vals)
        except Exception: pass
    return f

# ------------------------------------------------------------------ texto cinético
class Kinetic:
    """Texto com entrada animada.

    text   "frase com *destaque*"; "\\n" quebra linha
    anim   type | wave | drop | pop | slam | swap | blur | lens | cut
    size   76 (px em 1080p); weight 640; tracking -0.032 (em); font = caminho .ttf (padrão Inter)
    color  "#FFFFFF"; hl "#FFE14D" (destaque); fill ["#FF6A00", "#FF2E88", "#9B5CFF"] = degradê horizontal
    shadow soft | hard | none; glow "#FFFFFF" (só em fundo preto)
    pos    c | b | t | l | r | bl | br | tl | tr, ou xy [cx, cy]
    drift  variação de escala por segundo (-0.018 = afasta devagar; 0 = parado)
    bold   engrossa a letra (em); 0.012 para serifadas finas
    stair  deslocamento em px de cada linha (layout em escada); line_scale [1, .62, ...]
    out    cut | fade | through (a palavra passa pela câmera)
    """
    def __init__(self, spec, assets, t_in, t_out, wt=None, W=1920, H=1080):
        self.s = s = spec; self.W, self.H, self.t0, self.t1 = W, H, t_in, t_out
        self.anim = s.get("anim", "type"); self.k = H / 1080 if W >= H else W / 1080
        self.size = float(s.get("size", {"swap": 250, "lens": 230}.get(self.anim, 76))) * self.k
        fp = s.get("font") or "Inter.ttf"; fp = fp if os.path.exists(fp) else os.path.join(assets, fp)
        self.fp = fp; self.wght = s.get("weight", 900 if self.anim == "swap" else 640)
        self.track = float(s.get("tracking", -0.032 if "Inter" in os.path.basename(fp) else 0.0))
        self.color = hex2rgb(s.get("color", "#FFFFFF")); self.hlc = hex2rgb(s.get("hl", "#FFE14D"))
        self.shadow = s.get("shadow", "soft"); self.glow = hex2rgb(s["glow"]) if s.get("glow") else None
        self.drift = float(s.get("drift", -0.012)); self.out = s.get("out", "cut")
        self.speed = float(s.get("speed", {"type": 0.042, "wave": 0.033, "pop": 0.03, "drop": 0.067}.get(self.anim, 0.04)))
        self._layout(wt); self._cache = None

    def _layout(self, wt):
        """Posição de cada letra (com kerning), palavra a que pertence, se é destaque e quando entra."""
        self.chars = []; self.words = []; lines = self.s["text"].split("\n"); ls = self.s.get("line_scale") or []
        stair = float(self.s.get("stair", 0)) * self.k; y = 0.0; wi = -1; maxw = 0; hot = False; rows = []
        for li, line in enumerate(lines):
            sz = self.size * (ls[li] if li < len(ls) else 1.0); f = font(self.fp, sz, self.wght); plain = line.replace("*", "")
            width = f.getlength(plain) + self.track * sz * max(0, len(plain) - 1); rows.append((width, sz, y, f)); x = 0.0; i = 0; prev = " "
            for ch in line:
                if ch == "*": hot = not hot; continue
                if ch != " " and prev == " ": wi += 1; self.words.append({"t": 0.0, "chars": [], "line": li})
                if ch != " ":
                    c = {"ch": ch, "x": f.getlength(plain[:i]) + self.track * sz * i, "y": y, "w": wi, "hot": hot, "sz": sz, "f": f, "line": li, "lw": width}
                    self.words[wi]["chars"].append(len(self.chars)); self.chars.append(c)
                prev = ch; i += 1
            prev = " "; maxw = max(maxw, width + stair * li); y += sz * float(self.s.get("leading", 0.98))
        self.tw, self.th = maxw, y
        for c in self.chars: c["x"] += (stair * c["line"]) if stair else (maxw - c["lw"]) / 2
        # quando cada palavra/letra entra
        n = len(self.words)
        if wt and len(wt) == n:
            for w, v in zip(self.words, wt): w["t"] = max(self.t0, v - 0.04)
        else:
            t = self.t0
            for w in self.words:
                w["t"] = t; t += self.speed if self.anim == "drop" else self.speed * (len(w["chars"]) + 1)
        if self.anim in ("wave", "pop", "drop", "slam", "blur", "lens", "cut") and not self.s.get("sync"):   # só 'type' e 'swap' seguem a fala por padrão
            t = self.t0
            for w in self.words:
                w["t"] = t
                if self.anim in ("wave", "pop"): t += self.speed * len(w["chars"])
                elif self.anim == "drop": t += self.speed          # slam, blur, lens e cut entram com a frase inteira
        for j, w in enumerate(self.words):
            nxt = self.words[j + 1]["t"] if j + 1 < n else w["t"] + 0.4
            step = self.speed if self.anim != "type" else min(self.speed, max(0.012, (nxt - w["t"]) * 0.8 / max(1, len(w["chars"]))))
            for q, ci in enumerate(w["chars"]): self.chars[ci]["t"] = w["t"] + (0 if self.anim in ("drop", "swap", "slam", "blur", "lens", "cut") else q * step)
        self.t_done = max([c["t"] for c in self.chars] or [self.t0]) + {"wave": 0.75, "drop": 0.7, "pop": 0.6, "type": 0.02, "slam": 0.4, "blur": 0.45, "lens": 0.6}.get(self.anim, 0.02)
        hot_t = [c["t"] for c in self.chars if c["hot"]]; ht = self.s.get("hl_t"); base = ht if ht is not None else (min(hot_t) + 0.3 if hot_t else 0); q = 0
        for c in self.chars:
            if c["hot"]: c["th"] = base + q * 0.033; q += 1; self.t_done = max(self.t_done, c["th"] + 0.05)

    def _glyph(self, c, col):
        key = (c["ch"], round(c["sz"], 1), col)
        g = getattr(self, "_g", None)
        if g is None: g = self._g = {}
        if key not in g:
            pad = int(c["sz"] * 0.35) + 2; w = int(c["f"].getlength(c["ch"])) + 2 * pad; h = int(c["sz"] * 1.4) + 2 * pad
            m = Image.new("L", (w, h), 0); bw = int(round(float(self.s.get("bold", 0)) * c["sz"])); ImageDraw.Draw(m).text((pad, pad + c["sz"]), c["ch"], font=c["f"], fill=255, anchor="ls", stroke_width=bw, stroke_fill=255)
            a = np.asarray(m, np.float32) / 255; g[key] = (np.dstack([np.broadcast_to(np.float32(col), (h, w, 3)) * a[..., None], a]), pad)
        return g[key]

    def _col(self, c, t):
        fl = self.s.get("fill")
        if fl:
            cols = np.float32([hex2rgb(x) for x in fl]); u = clamp(c["x"] / max(1, self.tw)) * (len(cols) - 1); i = min(int(u), len(cols) - 2)
            return tuple(int(v) for v in cols[i] * (1 - (u - i)) + cols[i + 1] * (u - i))
        return self.hlc if (c["hot"] and t >= c["th"]) else self.color

    def _layer(self, t):
        """Camada premultiplicada (float) com todas as letras no estado do tempo t."""
        P = int(self.size * 1.9) + 40; Lw, Lh = int(self.tw) + 2 * P, int(self.th) + 2 * P
        L = np.zeros((Lh, Lw, 4), np.float32)
        for c in self.chars:
            tau = t - c["t"]
            if tau < -1e-6: continue
            sz = c["sz"]; s, dy, dx, a, lv = 1.0, 0.0, 0.0, 1.0, 0
            if self.anim == "wave":
                y = spring(tau, 6.0, 1.9); dy = 0.72 * sz * y; s = 0.45 + 0.55 * expo_out(tau / 0.22); a = clamp((tau + 1 / FPS) / 0.12); lv = abs(y - spring(tau - 1 / FPS, 6.0, 1.9)) * 0.72 * sz if tau > 0 else 0
            elif self.anim == "drop":
                y = spring(tau, 7.0, 1.55); dy = 1.55 * sz * y; a = clamp((tau + 1 / FPS) / 0.07); lv = abs(y - spring(tau - 1 / FPS, 7.0, 1.55)) * 1.55 * sz if tau > 0 else sz * 0.5
            elif self.anim == "pop":
                s = max(0.05, 1 - 0.85 * spring(tau, 7.5, 1.7)); a = clamp((tau + 1 / FPS) / 0.1)
            elif self.anim == "slam":
                e = expo_out(tau / 0.2); dy = 0.75 * sz * (1 - e); a = clamp((tau + 1 / FPS) / 0.1); lv = (expo_out(tau / 0.2) - expo_out((tau - 1 / FPS) / 0.2)) * 0.95 * sz
            elif self.anim == "blur":
                a = smooth(tau / 0.35)
            elif self.anim == "swap":
                nx = self.words[c["w"] + 1]["t"] if c["w"] + 1 < len(self.words) else 1e9
                if t >= nx: continue
                w = self.words[c["w"]]["chars"]; x0 = self.chars[w[0]]["x"]; lst = self.chars[w[-1]]; x1 = lst["x"] + lst["f"].getlength(lst["ch"])
                dx = self.tw / 2 - (x0 + x1) / 2; dy = -c["y"] + (self.th - self.size) / 2
            G, pad = self._glyph(c, self._col(c, t)); gh, gw = G.shape[:2]
            if a < 1: G = G * a
            cx, cy = P + c["x"] + dx + gw / 2 - pad, P + c["y"] + dy + gh / 2 - pad
            if lv >= 3:
                q = int(min(lv, sz * 0.9)); G = cv2.copyMakeBorder(G, q, q, 0, 0, cv2.BORDER_CONSTANT); G = cv2.blur(G, (1, q)); gh = G.shape[0]
            X, Y = cx - gw * s / 2, cy - gh * s / 2; ix, iy = int(math.floor(X)), int(math.floor(Y)); tw, th = int(math.ceil(gw * s)) + 2, int(math.ceil(gh * s)) + 2
            if abs(s - 1) > 1e-3 or X != ix or Y != iy:
                G = cv2.warpAffine(G, np.float32([[s, 0, X - ix], [0, s, Y - iy]]), (tw, th), flags=cv2.INTER_LINEAR if s >= .7 else cv2.INTER_AREA)
            x0, y0 = max(0, ix), max(0, iy); x1, y1 = min(Lw, ix + G.shape[1]), min(Lh, iy + G.shape[0])
            if x1 <= x0 or y1 <= y0: continue
            g = G[y0 - iy:y1 - iy, x0 - ix:x1 - ix]; L[y0:y1, x0:x1] = g + L[y0:y1, x0:x1] * (1 - g[..., 3:4])
        return self._finish(L), P

    def _finish(self, L):
        a = L[..., 3]; out = np.zeros_like(L)
        def over(top_rgb_pm, top_a): out[..., :3] = top_rgb_pm + out[..., :3] * (1 - top_a[..., None]); out[..., 3] = top_a + out[..., 3] * (1 - top_a)
        if self.glow is not None:   # brilho suave de letreiro (dois raios)
            for r, k in ((self.size * 0.10, 0.55), (self.size * 0.55, 0.40)):
                g = np.clip(cv2.GaussianBlur(a, (0, 0), max(1.0, r)) * k * 1.6, 0, 1); over(np.float32(self.glow) * g[..., None], g)
        elif self.shadow == "soft":
            g = np.clip(cv2.GaussianBlur(np.roll(a, max(1, int(self.size * 0.03)), 0), (0, 0), max(1.5, self.size * 0.06)) * 0.75, 0, 1); over(np.zeros_like(L[..., :3]), g)
        elif self.shadow == "hard":   # sombra dura deslocada (títulos serifados e palavra de impacto)
            d = max(2, int(self.size * 0.035)); g = np.zeros_like(a)
            for i in range(1, d + 1): g = np.maximum(g, np.roll(np.roll(a, i, 0), i, 1))
            over(np.zeros_like(L[..., :3]), g)
        over(L[..., :3], a); return out

    def _pos(self, sc):
        m = 110 * self.k; w, h = self.tw, self.th; p = self.s.get("pos", "c")
        if self.s.get("xy"): return self.s["xy"][0] * self.k, self.s["xy"][1] * self.k
        cx = {"l": m + w / 2, "r": self.W - m - w / 2}.get(p[-1] if p[-1] in "lr" else "", self.W / 2)
        cy = {"t": m + h / 2, "b": self.H - 150 * self.k - h / 2}.get(p[0] if p[0] in "tb" else "", self.H / 2)
        return cx, cy

    def draw(self, fr, t):
        if t < self.t0 - 1e-6 or t >= self.t1: return
        if t >= self.t_done and self.anim != "swap":
            if self._cache is None: self._cache = self._layer(max(t, self.t_done + 1))
            L, P = self._cache
        else: L, P = self._layer(t)
        sc, a = 1 + self.drift * (t - self.t0), 1.0
        if self.anim == "lens":   # nasce gigante, colado na lente, e assenta com leve "almofada"
            e = expo_out((t - self.t0) / 0.55); sc *= 1 + 6.0 * (1 - e)
        elif self.anim == "slam": sc *= 0.965 + 0.035 * expo_out((t - self.t0) / 0.35)
        elif self.anim == "blur":
            q = 1 - expo_out((t - self.t0) / 0.4)
            if q > 0.03: L = cv2.GaussianBlur(L, (0, 0), 0.3 + self.size * 0.22 * q)
        left = self.t1 - t
        if self.out == "fade": a *= clamp(left / 0.2)
        elif self.out == "through" and left < 0.17: q = 1 - left / 0.17; sc *= 1 + 7 * expo_in(0.35 + 0.65 * q); a *= 1 - 0.75 * q
        st_ = self.s.get("strike_T")
        if st_ is not None and t >= st_ and self.anim != "lens":   # traço que risca a palavra
            q_ = expo_out((t - st_) / .28); L = L.copy(); y_ = int(P + self.th * .5 + self.size * .17); th_ = max(3, int(self.size * .055)); x0_ = int(P - self.size * .08); x1_ = int(x0_ + (self.tw + self.size * .16) * q_); col_ = hex2rgb(self.s.get("strike_color", "#E8B04B")); L[y_ - th_ // 2:y_ + th_ - th_ // 2, x0_:x1_] = (*col_, 1.0)
        cx, cy = self._pos(sc); h, w = L.shape[:2]; tcx, tcy = P + self.tw / 2, P + self.th / 2 + self.size * 0.15
        self._stamp(fr, L, tcx, tcy, cx, cy, sc, a)

    def _stamp(self, fr, L, ax, ay, cx, cy, s, a):
        """Cola a camada no quadro com escala e posição subpixel (recorta no quadro: serve para escalas enormes)."""
        h, w = L.shape[:2]; x0, y0 = max(0, int(cx - ax * s) - 1), max(0, int(cy - ay * s) - 1)
        x1, y1 = min(fr.shape[1], int(cx + (w - ax) * s) + 2), min(fr.shape[0], int(cy + (h - ay) * s) + 2)
        if x1 <= x0 or y1 <= y0: return
        if self.anim == "lens":
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); u = (xx - cx) / (fr.shape[1] / 2); k = 1 / (s * (0.86 + 0.42 * np.abs(u) ** 1.6))
            R = cv2.remap(L, (xx - cx) / (s * (0.95 + 0.12 * u * u)) + ax, (yy - cy) * k + ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        else:
            R = cv2.warpAffine(L, np.float32([[s, 0, cx - ax * s - x0], [0, s, cy - ay * s - y0]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
        d = fr[y0:y1, x0:x1].astype(np.float32); fr[y0:y1, x0:x1] = np.clip(R[..., :3] * a + d * (1 - R[..., 3:4] * a), 0, 255).astype(np.uint8)

def title_overlap(title, script, assets, W=1920, H=1080, gold="#F5A80E", serif="InstrumentSerif-Regular.ttf", script_font="MrDafoe-Regular.ttf", size=190, squeeze=0.74, script_k=.92, script_y=1.32):
    """Título "caro": serifada alta e estreita em dourado com brilho + palavra em script branca por cima."""
    f = font(os.path.join(assets, serif), size); size = int(min(300, size * .74 * W / max(1, f.getlength(title) * squeeze)))   # ocupa ~74% da largura
    P = 220; f = font(os.path.join(assets, serif), size); tw = int(f.getlength(title)); sw0 = int(font(os.path.join(assets, script_font), size * script_k).getlength(script or "")); px = max(P, int((sw0 / squeeze - tw) / 2 + P)); m = Image.new("L", (tw + 2 * px, int(size * max(1.5, script_y + .25)) + 2 * P), 0)
    ImageDraw.Draw(m).text((px, P + size), title, font=f, fill=255, anchor="ls", stroke_width=max(1, int(size * .012)), stroke_fill=255); a = np.asarray(m, np.float32) / 255
    a = cv2.resize(a, None, fx=squeeze, fy=1.0, interpolation=cv2.INTER_AREA); h, w = a.shape; L = np.zeros((h, w, 4), np.float32)
    def over(col, al): L[..., :3] = np.float32(col) * al[..., None] + L[..., :3] * (1 - al[..., None]); L[..., 3] = al + L[..., 3] * (1 - al)
    g = hex2rgb(gold)
    for r, k in ((10, .45), (70, .55)): over(g, np.clip(cv2.GaussianBlur(a, (0, 0), r) * k, 0, 1))
    over(g, a)
    if script:
        fs = font(os.path.join(assets, script_font), size * script_k); sw = int(fs.getlength(script)); ms = Image.new("L", (w, h), 0)
        ImageDraw.Draw(ms).text(((w - sw) / 2, P + size * script_y), script, font=fs, fill=255, anchor="ls"); b = np.asarray(ms, np.float32) / 255
        over((0, 0, 0), np.clip(cv2.GaussianBlur(b, (0, 0), 12) * .9, 0, 1)); over((255, 255, 255), np.clip(cv2.GaussianBlur(b, (0, 0), 16) * .5, 0, 1)); over((255, 255, 255), b)
    return L
def stamp_layer(fr, L, s, a=1.0, cx=None, cy=None):
    h, w = L.shape[:2]; cx = fr.shape[1] / 2 if cx is None else cx; cy = fr.shape[0] / 2 if cy is None else cy
    x0, y0 = max(0, int(cx - w * s / 2)), max(0, int(cy - h * s / 2)); x1, y1 = min(fr.shape[1], int(cx + w * s / 2) + 1), min(fr.shape[0], int(cy + h * s / 2) + 1)
    if x1 <= x0 or y1 <= y0: return
    R = cv2.warpAffine(L, np.float32([[s, 0, cx - w * s / 2 - x0], [0, s, cy - h * s / 2 - y0]]), (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    d = fr[y0:y1, x0:x1].astype(np.float32); fr[y0:y1, x0:x1] = np.clip(R[..., :3] * a + d * (1 - R[..., 3:4] * a), 0, 255).astype(np.uint8)

# ------------------------------------------------------------------ look de filme
def film_look(fr, halation=0.0, bloom=0.0, thr=205):
    """Halation (aura vermelho-alaranjada só na BORDA das altas luzes) e bloom suave. Barato: calculado em 1/4."""
    if halation <= 0 and bloom <= 0: return fr
    H, W = fr.shape[:2]; sm = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32); lum = sm.max(2)
    hi = np.clip((lum - thr) / (255 - thr), 0, 1) ** 1.3; add = np.zeros((*hi.shape, 3), np.float32)
    if halation > 0:
        ring = np.clip(cv2.GaussianBlur(hi, (0, 0), 3.2) * 1.15 - hi * 1.25, 0, 1); add += ring[..., None] * np.float32((255, 62, 18)) * halation * 1.7
    if bloom > 0: add += cv2.GaussianBlur(sm * hi[..., None], (0, 0), 14) * bloom
    add = cv2.resize(add, (W, H), interpolation=cv2.INTER_LINEAR); inv = 255 - fr.astype(np.float32)
    return np.clip(255 - inv * (1 - np.clip(add, 0, 255) / 255), 0, 255).astype(np.uint8)

def to_gray(fr, k):
    """k = 1 preto e branco, 0 cor original."""
    if k <= 0: return fr
    g = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)[..., None].astype(np.float32); return (fr.astype(np.float32) * (1 - k) + g * k).astype(np.uint8)

# ------------------------------------------------------------------ transições (a = quadro que sai, b = que entra)
_DIST = {}
def _dist(W, H):
    if (W, H) not in _DIST:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); _DIST[(W, H)] = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2)
    return _DIST[(W, H)]
def _scale(fr, s, cx=.5, cy=.5):
    H, W = fr.shape[:2]; return cv2.warpAffine(fr, np.float32([[s, 0, (1 - s) * W * cx], [0, s, (1 - s) * H * cy]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
def radial_blur(fr, amt, n=7):
    if amt < 0.01: return fr
    H, W = fr.shape[:2]; sm = cv2.resize(fr, (W // 2, H // 2), interpolation=cv2.INTER_AREA); acc = np.zeros(sm.shape, np.float32)
    for i in range(n): acc += _scale(sm, 1 + amt * i / (n - 1))
    return cv2.resize((acc / n).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)
def iris(a, b, p):
    """Círculo que abre do centro: 75% do raio nos 4 primeiros quadros (expo-out), borda difusa que vai afinando."""
    H, W = a.shape[:2]; e = expo_out(p); R = math.hypot(W, H) / 2 * 1.04 * e; fe = 14 + 110 * (1 - e)
    m = np.clip((R - _dist(W, H)) / fe + .5, 0, 1)[..., None]; bb = _scale(b, 1 + .07 * (1 - e))
    return (a.astype(np.float32) * (1 - m) + bb.astype(np.float32) * m).astype(np.uint8)
def zoom_through(a, b, p):
    """Mergulho: A acelera para dentro com borrão radial, B chega desacelerando. Corte no meio."""
    if p < .42: q = expo_in(.3 + .7 * p / .42); return radial_blur(_scale(a, 1 + .7 * q), .28 * q)
    q = 1 - expo_out((p - .42) / .58); return radial_blur(_scale(b, 1 + .38 * q), .22 * q)
def vdrop(a, b, p):
    """B cai no lugar com rastro vertical (tilt rápido da câmera)."""
    e, e0 = expo_out(p), expo_out(p - .11); H, W = b.shape[:2]; dy = (1 - e) * -.55 * H; L = int(min(170, (e - e0) * .55 * H))
    o = cv2.warpAffine(b, np.float32([[1, 0, 0], [0, 1, dy]]), (W, H), borderMode=cv2.BORDER_REFLECT); return cv2.blur(o, (1, L)) if L >= 3 else o
TRANSITIONS = {"iris": (iris, .45, 0.0), "zoom": (zoom_through, .40, .17), "vdrop": (vdrop, .34, 0.0)}   # função, duração, quanto começa antes

# ------------------------------------------------------------------ cards de vídeo
_MASKS = {}
def rr(w, h, r):
    k = (w, h, int(r))
    if k not in _MASKS:
        if len(_MASKS) > 120: _MASKS.clear()
        m = Image.new("L", (w * 2, h * 2), 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], int(r) * 2, fill=255); _MASKS[k] = np.asarray(m.resize((w, h), Image.LANCZOS), np.float32)[..., None] / 255
    return _MASKS[k]
def draw_cards(bg, imgs, spec, t, t_in, t_out, W, H):
    """Vídeos em cards arredondados sobre cor sólida. Entrada: 0,66 -> 1 expo-out em ~8 quadros, com desfoque, sem overshoot."""
    fr = np.empty((H, W, 3), np.uint8); fr[:] = bg; n = len(imgs); ars = [float(c.get("ar", 1.5 if n == 1 else .78)) for c in spec["cards"]]
    maxw, maxh, gap = float(spec.get("w", .72)) * W, float(spec.get("h", .80)) * H, .018 * W
    h = min(maxh, (maxw - gap * (n - 1)) / sum(ars)); tot = h * sum(ars) + gap * (n - 1); x = (W - tot) / 2
    for i, (im, ar) in enumerate(zip(imgs, ars)):
        w = h * ar; tau = t - t_in - i * .07
        if tau >= 0 and im is not None:
            e = expo_out((tau + 1 / FPS) / .30); s = (.60 + .40 * e) * (1 + float(spec.get("drift", .004)) * tau); cw, ch = max(8, int(w * s) // 2 * 2), max(8, int(h * s) // 2 * 2)
            ih, iw = im.shape[:2]; k = min(iw / ar, ih); sw, sh = int(k * ar), int(k); cx = float(spec["cards"][i].get("cx", .5)); sx = int(min(max(cx * iw - sw / 2, 0), iw - sw)); sy = (ih - sh) // 2
            c = cv2.resize(im[sy:sy + sh, sx:sx + sw], (cw, ch), interpolation=cv2.INTER_AREA).astype(np.float32); m = rr(cw, ch, .05 * min(w, h)); q = 1 - e
            if q > .04: c = cv2.GaussianBlur(c, (0, 0), 1 + 22 * q); m = cv2.GaussianBlur(m, (0, 0), .5 + 9 * q)[..., None]
            x0, y0 = int(x + w / 2 - cw / 2), int(H / 2 + float(spec.get("dy", 0)) * H - ch / 2); X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + cw), min(H, y0 + ch)
            if X1 > X0 and Y1 > Y0:
                r = fr[Y0:Y1, X0:X1].astype(np.float32); mm = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]; fr[Y0:Y1, X0:X1] = (r + (c[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0] - r) * mm).astype(np.uint8)
        x += w + gap
    return fr

def spot(fr, sc, t, t_in, t_out):
    """Lupa/holofote: escurece o resto e amplia um círculo. sc: x, y, r, zoom (1.2), dim (.55)."""
    e = min(expo_out((t - t_in) / .45), clamp((t_out - t) / .18)); H, W = fr.shape[:2]; x, y, r = sc["x"], sc["y"], float(sc.get("r", 260)) * e
    if e <= .01: return fr
    z = 1 + (float(sc.get("zoom", 1.2)) - 1) * e; big = cv2.warpAffine(fr, np.float32([[z, 0, (1 - z) * x], [0, z, (1 - z) * y]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2); m = np.clip((r - d) / 3 + .5, 0, 1)[..., None]; sh = np.exp(-np.clip(d - r, 0, None) / 26)[..., None] * .35
    out = fr.astype(np.float32) * (1 - float(sc.get("dim", .55)) * e) * (1 - sh * e); return (out * (1 - m) + big.astype(np.float32) * m).astype(np.uint8)

# ------------------------------------------------------------------ micro-UI (chat, campo de texto, botão, inscreva-se, barra)
def _rgba(w, h): return Image.new("RGBA", (w, h), (0, 0, 0, 0))
def _np(im): return np.asarray(im, np.uint8)
def _xf(img, s=1.0, rot=0.0):
    if abs(s - 1) < 1e-3 and abs(rot) < .05: return img
    h, w = img.shape[:2]; D = int(math.hypot(w, h) * max(s, .05)) + 4; M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, s); M[0, 2] += D / 2 - w / 2; M[1, 2] += D / 2 - h / 2
    p = img.astype(np.float32); p[..., :3] *= p[..., 3:4] / 255; p = cv2.warpAffine(p, M, (D, D), flags=cv2.INTER_LINEAR if s > .6 else cv2.INTER_AREA); p[..., :3] = np.where(p[..., 3:4] > .5, p[..., :3] * 255 / np.maximum(p[..., 3:4], 1), 0)
    return np.clip(p, 0, 255).astype(np.uint8)
def _at(fr, img, cx, cy, a=1.0): blend(fr, img, int(round(cx - img.shape[1] / 2)), int(round(cy - img.shape[0] / 2)), a)
def cursor_img(k=1.0):
    S = int(92 * k); im = _rgba(S * 2, S * 2); d = ImageDraw.Draw(im); q = S * 2 / 100; pts = [(18, 8), (18, 74), (33, 60), (43, 84), (55, 79), (45, 56), (66, 55)]
    sh = _rgba(S * 2, S * 2); ImageDraw.Draw(sh).polygon([((x + 5) * q, (y + 7) * q) for x, y in pts], fill=(0, 0, 0, 110)); sh = Image.fromarray(cv2.GaussianBlur(_np(sh), (0, 0), 5)); im.alpha_composite(sh)
    ImageDraw.Draw(im).polygon([(x * q, y * q) for x, y in pts], fill=(255, 255, 255, 255), outline=(10, 10, 10, 255), width=int(4 * q)); return _np(im.resize((S, S), Image.LANCZOS))

class UI:
    """Micro-interface. type: chat | input | button | subscribe | progress. Tempos (T, t) já em segundos do vídeo final."""
    def __init__(self, sc, assets, t_in, t_out, W=1920, H=1080):
        self.sc, self.A, self.t0, self.t1, self.W, self.H = sc, assets, t_in, t_out, W, H; self.k = (H / 1080 if W >= H else W / 1080) * float(sc.get("scale", 1.3)); self._c = {}; self.cur = cursor_img(self.k)
    def F(self, size, w=500):
        key = (size, w)
        if key not in self._c: self._c[key] = font(os.path.join(self.A, "Inter.ttf"), size * self.k, w)
        return self._c[key]
    def pill(self, w, h, fill, r=None, outline=None, shadow=0):
        P = 40 if shadow else 4; im = _rgba((w + 2 * P) * 2, (h + 2 * P) * 2); d = ImageDraw.Draw(im); r = h / 2 if r is None else r
        if shadow: d.rounded_rectangle([P * 2, P * 2 + 16, (P + w) * 2, (P + h) * 2 + 16], r * 2, fill=(0, 0, 0, shadow)); im = Image.fromarray(cv2.GaussianBlur(_np(im), (0, 0), 18)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([P * 2, P * 2, (P + w) * 2 - 1, (P + h) * 2 - 1], r * 2, fill=fill, outline=outline, width=4 if outline else 0); return im.resize((w + 2 * P, h + 2 * P), Image.LANCZOS), P
    def text_on(self, im, xy, s, f, fill, anchor="mm"): ImageDraw.Draw(im).text(xy, s, font=f, fill=fill, anchor=anchor); return im
    def draw(self, fr, t):
        if t < self.t0 or t >= self.t1: return fr
        getattr(self, "_" + self.sc.get("type", "input"))(fr, t); return fr
    def _chat(self, fr, t):
        k = self.k; y0 = self.H / 2 - (len(self.sc["msgs"]) - 1) * 62 * k; X = 520 * k
        for i, m in enumerate(self.sc["msgs"]):
            T, ty = m["T"], float(m.get("typing", .45 if m.get("side") == "l" else 0))
            if t < T - ty: continue
            typing = t < T; s_ = m["text"]; f = self.F(50, 480); w = int((f.getlength(s_) if not typing else 96 * k) + 64 * k); h = int(92 * k); mine = m.get("side", "r") == "r"
            key = ("b", i, typing)
            if key not in self._c:
                im, P = self.pill(w, h, (52, 120, 246, 255) if mine else (229, 231, 235, 255)); d = ImageDraw.Draw(im)
                tail = [(P + w - 30 * k, P + h * .62), (P + w + 3, P + h + 2), (P + w - 62 * k, P + h - 2)] if mine else [(P + 30 * k, P + h * .62), (P - 3, P + h + 2), (P + 62 * k, P + h - 2)]; d.polygon(tail, fill=(52, 120, 246, 255) if mine else (229, 231, 235, 255))
                if not typing: self.text_on(im, (P + w / 2, P + h / 2), s_, f, (255, 255, 255, 255) if mine else (10, 10, 12, 255))
                self._c[key] = _np(im)
            im = self._c[key].copy()
            if typing:
                for j in range(3): cv2.circle(im, (int(im.shape[1] / 2 + (j - 1) * 28 * k), im.shape[0] // 2), int(9 * k), (120, 124, 132, int(130 + 125 * max(0, math.sin(t * 8 - j)))), -1)
            e = expo_out((t - (T if not typing else T - ty)) / .35); s = (.92 + .08 * e) if (ty > 0 and not typing) else .7 + .3 * e; img = _xf(im, s); cx = self.W / 2 + (X - w / 2 if mine else -X + w / 2); _at(fr, img, cx, y0 + i * 124 * k + (1 - e) * 46 * k, 1.0 if (ty > 0 and not typing) else clamp(e * 1.5))
    def _input(self, fr, t):
        k = self.k; W, H = int(1180 * k), int(112 * k); e = expo_out((t - self.t0) / .4); cx, cy = self.W / 2, self.H / 2 + (1 - e) * 190 * k; lines = self.sc["lines"]; on = [l for l in lines if t >= l["T"]]; n = max(1, len(on)); Hh = int(H + (n - 1) * 62 * k)
        im, P = self.pill(W, Hh, (255, 255, 255, 255), 56 * k, (214, 216, 220, 255), 46); d = ImageDraw.Draw(im); f = self.F(50, 480)
        for i, l in enumerate(on):
            nx = lines[lines.index(l) + 1]["T"] if lines.index(l) + 1 < len(lines) else self.t1; sp = min(.045, max(.02, (nx - l["T"]) * .8 / max(1, len(l["text"])))); c = int((t - l["T"]) / sp) + 1; s_ = l["text"][:c]; last = i == len(on) - 1
            y = P + H / 2 + i * 62 * k; d.text((P + 56 * k, y), s_, font=f, fill=(10, 10, 12, 255) if last else (140, 143, 150, 255), anchor="lm")
            if last and int(t * 2.4) % 2 == 0: x = P + 58 * k + f.getlength(s_); d.line([(x, y - 28 * k), (x, y + 28 * k)], fill=(52, 120, 246, 255), width=max(2, int(4 * k)))
        bx, by, r = P + W - 62 * k, P + Hh - 56 * k, 38 * k; d.ellipse([bx - r, by - r, bx + r, by + r], fill=(0, 122, 255, 255)); d.line([(bx, by + 19 * k), (bx, by - 17 * k)], fill=(255, 255, 255, 255), width=int(8 * k)); d.line([(bx - 15 * k, by - 3 * k), (bx, by - 19 * k), (bx + 15 * k, by - 3 * k)], fill=(255, 255, 255, 255), width=int(8 * k), joint="curve")
        _at(fr, _np(im), cx, cy, clamp(e * 1.4))
    def _click(self, fr, t, T, tx, ty):
        """Cursor voa até o alvo (expo-in-out), clica em T e some depois."""
        q = smooth(clamp((t - (T - .55)) / .45)); x = tx + (1 - q) * 360 * self.k; y = ty + (1 - q) * 330 * self.k
        if T - .55 <= t < T + .45: press = .86 if 0 <= t - T < .09 else 1.0; c = _xf(self.cur, press); blend(fr, c, int(x - 14 * self.k), int(y - 6 * self.k), clamp((T + .45 - t) / .12))
    def _button(self, fr, t):
        k = self.k; s_ = self.sc["label"]; f = self.F(66, 620); w = int(f.getlength(s_) + 120 * k); h = int(160 * k); T = self.sc["click_T"]
        if "btn" not in self._c: im, P = self.pill(w, h, (34, 34, 36, 255), 38 * k, None, 120); self._c["btn"] = _np(self.text_on(im, (P + w / 2, P + h / 2), s_, f, (255, 255, 255, 255)))
        e = expo_out((t - self.t0) / .4); tau = t - T; s = (1.25 - .25 * e) * (1 - .07 * math.exp(-tau * 9) * (tau >= 0)) ; rot = 4.5 * spring(tau, 7, 2.2) if tau >= 0 else 0; _at(fr, _xf(self._c["btn"], s, rot), self.W / 2, self.H / 2 + (1 - e) * 120 * k, clamp(e * 1.5)); self._click(fr, t, T, self.W / 2 + w * .2, self.H / 2 + h * .18)
    def _subscribe(self, fr, t):
        k = self.k; T = self.sc["click_T"]; w, h = int(600 * k), int(150 * k); on = t >= T + .05; e = expo_out((t - self.t0) / .75); im, P = self.pill(w, h, (255, 255, 255, 255), 20 * k, None, 90); d = ImageDraw.Draw(im); q = expo_out((t - T) / .4) if t >= T else 0
        if q > 0: ov = _rgba(*im.size); ImageDraw.Draw(ov).rounded_rectangle([P + w / 2 * (1 - q), P, P + w - w / 2 * (1 - q), P + h], 20 * k, fill=(226, 18, 28, 255)); im.alpha_composite(ov); d = ImageDraw.Draw(im)
        lab = (self.sc.get("label_on") or "inscrito") if on else (self.sc.get("label") or "inscreva-se"); n = int((t - self.t0 - .35) / .045) if not on else 99; s_ = lab[:max(0, n)]; col = (255, 255, 255, 255) if on else (20, 20, 22, 255); ix, iy = P + 92 * k, P + h / 2; c = (255, 255, 255, 255) if on else (226, 18, 28, 255)
        d.rounded_rectangle([ix - 52 * k, iy - 36 * k, ix + 52 * k, iy + 36 * k], 18 * k, fill=c); d.polygon([(ix - 14 * k, iy - 19 * k), (ix - 14 * k, iy + 19 * k), (ix + 22 * k, iy)], fill=(226, 18, 28, 255) if on else (255, 255, 255, 255)); d.text((P + 178 * k, iy), s_, font=self.F(62, 560), fill=col, anchor="lm")
        tau = t - T; s = (.12 + .88 * e) * (1 + .06 * spring(tau, 8, 2.4) * (tau >= 0)); rot = -115 * (1 - e); _at(fr, _xf(_np(im), s, rot), self.W / 2, self.H / 2 + float(self.sc.get("dy", 0)) * self.H, clamp((t - self.t0) / .08) * clamp((self.t1 - t) / .15)); self._click(fr, t, T, self.W / 2 + w * .15, self.H / 2 + float(self.sc.get("dy", 0)) * self.H + h * .15)
    def _progress(self, fr, t):
        k = self.k; e = expo_out((t - self.t0) / .35); w, h = int(1180 * k), int(14 * k); f = self.F(58, 560); lab = self.sc.get("label") or "Carregando"; p = smooth((t - self.t0 - .25) / max(.2, self.t1 - self.t0 - .5)); P = 30; im = _rgba(w + 2 * P, int(170 * k)); d = ImageDraw.Draw(im); d.text((P, 60 * k), lab, font=f, fill=(255, 255, 255, 255), anchor="lm"); d.text((P + w, 60 * k), f"{int(p * 100)}%", font=f, fill=(160, 164, 172, 255), anchor="rm"); y = 130 * k
        d.rounded_rectangle([P, y, P + w, y + h], h / 2, fill=(60, 62, 68, 255)); d.rounded_rectangle([P, y, P + max(h, w * p), y + h], h / 2, fill=hex2rgb(self.sc.get("color", "#3B82F6")) + (255,)); _at(fr, _np(im), self.W / 2, self.H / 2 + (1 - e) * 60 * k, e)

if __name__ == "__main__":
    import sys
    print(__doc__); print("animações:", "type wave drop pop slam swap blur lens cut", "| transições:", *TRANSITIONS)
