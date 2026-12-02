r"""Inscreva-se + sininho com a foto do canal (overlay sobre o vídeo, sem cobrir o rosto).

plan.json: {"kind": "sub", "src": [a, b], "photo": "perfil.png", "crop": [0.12, 0.04, 0.74], "title": "Se isso te ajudou", "sub": "fica por aqui",
            "xy": [960, 890], "accent": "#E8B04B", "click": 0.36, "bell": 0.62}
click/bell = fração da duração em que cada clique acontece. A foto se forma em grão (vem da direita e assenta), o anel se desenha, o cartão
abre, o cursor clica em "Inscrever-se" (vira "Inscrito") e depois no sino, que balança. Sai fechando no próprio avatar.
"""
import math, os
import numpy as np, cv2
from PIL import Image, ImageDraw
from expensive import expo_out, expo_in, smooth, clamp, font, blend, cursor_img, hex2rgb, spring, _xf

def _ss(w, h, fn, k=3):
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0)); fn(ImageDraw.Draw(im), k); return im.resize((w, h), Image.LANCZOS)
def bell_icon(S, filled, col):
    def dr(d, k):
        q = S * k / 256; W = max(2, int(15 * q)); body = []
        for a in range(180, 361, 4): body.append((128 + 56 * math.cos(math.radians(a)), 104 + 62 * math.sin(math.radians(a))))
        body += [(184, 148), (191, 166), (208, 188)]; left = [(256 - x, y) for x, y in reversed([(184, 148), (191, 166), (208, 188)])]; body = left + body; pts = [(x * q, y * q) for x, y in body]
        if filled: d.polygon(pts, fill=col)
        d.line(pts + [pts[0]], fill=col, width=W, joint="curve"); d.line([(48 * q, 188 * q), (208 * q, 188 * q)], fill=col, width=W); r = W / 2
        for x, y in (pts[0], pts[-1], (48 * q, 188 * q), (208 * q, 188 * q)): d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        d.ellipse([116 * q, 22 * q, 140 * q, 46 * q], fill=col); d.pieslice([102 * q, 190 * q, 154 * q, 240 * q], 0, 180, fill=col)
    return np.asarray(_ss(S, S, dr), np.uint8)
class SubscribePro:
    def __init__(self, sc, assets, t_in, t_out, W=1920, H=1080):
        self.sc, self.t0, self.t1, self.W, self.H = sc, t_in, t_out, W, H; D = t_out - t_in; self.k = k = H / 1080 if W >= H else W / 1080; self.k = k = k * float(sc.get("scale", 1.0))
        self.tc, self.tb = t_in + float(sc.get("click", .36)) * D, t_in + float(sc.get("bell", .62)) * D; self.acc = hex2rgb(sc.get("accent", "#E8B04B")); self.cx, self.cy = sc.get("xy", [W / 2, H * .825])
        P = lambda n: int(round(n * k)); self.P = P; F = lambda s, w: font(os.path.join(assets, "Inter.ttf"), s * k, w); self.cw, self.ch, self.av = P(1010), P(196), P(150)
        # avatar circular
        im = Image.open(sc["photo"]).convert("RGB"); c = sc.get("crop", [.12, .04, .74]); w, h = im.size; s = int(c[2] * w); im = im.crop((int(c[0] * w), int(c[1] * h), int(c[0] * w) + s, int(c[1] * h) + s)).resize((self.av, self.av), Image.LANCZOS); self.photo = np.asarray(im, np.float32)
        yy, xx = np.mgrid[0:self.av, 0:self.av].astype(np.float32); r = self.av / 2; self.circ = np.clip(r - np.sqrt((xx - r + .5) ** 2 + (yy - r + .5) ** 2) + .5, 0, 1); rg = np.random.default_rng(7); n = rg.random((self.av // 2, self.av // 2)).astype(np.float32); self.noise = cv2.resize(n, (self.av, self.av), interpolation=cv2.INTER_NEAREST) * .55 + (xx / self.av) * .45
        # cartão de vidro escuro
        m = 60
        def card(d, q): d.rounded_rectangle([m * q, m * q, (m + self.cw) * q, (m + self.ch) * q], P(40) * q, fill=(13, 15, 19, 222), outline=(255, 255, 255, 34), width=max(1, int(1.5 * q)))
        base = _ss(self.cw + 2 * m, self.ch + 2 * m, card, 2); sh = Image.new("L", base.size, 0); ImageDraw.Draw(sh).rounded_rectangle([m, m + P(14), m + self.cw, m + self.ch + P(14)], P(40), fill=150); sh = cv2.GaussianBlur(np.asarray(sh), (0, 0), 20); lay = np.zeros((*sh.shape, 4), np.uint8); lay[..., 3] = sh
        b = Image.fromarray(lay); b.alpha_composite(base); self.card, self.m = np.asarray(b, np.uint8).copy(), m
        # textos
        t1, t2 = sc.get("title", "Se isso te ajudou"), sc.get("sub", "fica por aqui"); f1, f2 = F(40, 640), F(29, 440); self.tx = Image.new("RGBA", (P(430), self.ch), (0, 0, 0, 0)); d = ImageDraw.Draw(self.tx); d.text((0, self.ch * .40), t1, font=f1, fill=(246, 244, 240, 255), anchor="lm"); d.text((0, self.ch * .64), t2, font=f2, fill=(176, 180, 188, 255), anchor="lm"); self.tx = np.asarray(self.tx, np.uint8)
        # botão nos dois estados
        self.bw, self.bh = P(286), P(88); fb = F(34, 640)
        def pill(txt, fill, tc, outline=None, check=False):
            im = _ss(self.bw, self.bh, lambda d, q: d.rounded_rectangle([1 * q, 1 * q, (self.bw - 1) * q, (self.bh - 1) * q], self.bh * q // 2, fill=fill, outline=outline, width=2 * q)); d = ImageDraw.Draw(im); tw = fb.getlength(txt); x = self.bw / 2 + (P(20) if check else 0); d.text((x, self.bh / 2), txt, font=fb, fill=tc, anchor="mm")
            if check: x0 = x - tw / 2 - P(50); y = self.bh / 2; ck = _ss(P(40), P(40), lambda q_, k_: q_.line([(5 * k_ * self.k, 20 * k_ * self.k), (16 * k_ * self.k, 31 * k_ * self.k), (36 * k_ * self.k, 9 * k_ * self.k)], fill=tc, width=int(5 * k_ * self.k), joint="curve")); im.alpha_composite(ck, (int(x0), int(y - P(20))))
            return np.asarray(im, np.uint8)
        self.p0, self.p1 = pill("Inscrever-se", (246, 244, 240, 255), (14, 14, 16, 255)), pill("Inscrito", (38, 41, 47, 255), (246, 244, 240, 255), (255, 255, 255, 40), True)
        self.bs = P(88); circ = lambda fill, o: np.asarray(_ss(self.bs, self.bs, lambda d, q: d.ellipse([1 * q, 1 * q, (self.bs - 1) * q, (self.bs - 1) * q], fill=fill, outline=o, width=2 * q)), np.uint8); self.c0, self.c1 = circ((38, 41, 47, 255), (255, 255, 255, 40)), circ(tuple(self.acc) + (255,), None)
        self.b0, self.b1 = bell_icon(P(52), False, (246, 244, 240, 255)), bell_icon(P(52), True, (16, 14, 10, 255)); self.cur = cursor_img(k * .92)
    def _avatar(self, fr, x, y, t):
        p = clamp((t - self.t0) / .85); th = smooth(p) * 1.25 - .12; a = np.clip((th - self.noise) / .10, 0, 1) * self.circ; sh = int((1 - expo_out(p)) * 46 * self.k); img = self.photo   # grão que vem da direita
        x0, y0 = int(x - self.av / 2) + sh, int(y - self.av / 2); r = fr[y0:y0 + self.av, x0:x0 + self.av].astype(np.float32); fr[y0:y0 + self.av, x0:x0 + self.av] = (r + (img - r) * a[..., None]).astype(np.uint8)
        e = expo_out((t - self.t0 - .25) / .9)
        if e > .01: q = 4; S = int(self.av + 26 * self.k); ring = np.zeros((S * q // 2, S * q // 2, 4), np.uint8); ring[..., :3] = self.acc; c = S * q // 4; cv2.ellipse(al := np.zeros(ring.shape[:2], np.uint8), (c, c), (int((self.av / 2 + 6 * self.k) * q / 2),) * 2, -90, 0, 360 * e, 255, max(2, int(3.2 * self.k * q / 2)), cv2.LINE_AA); ring[..., 3] = al; ring = cv2.resize(ring, (S, S), interpolation=cv2.INTER_AREA); blend(fr, ring, int(x - S / 2), int(y - S / 2))
    def draw(self, fr, t):
        if t < self.t0 or t >= self.t1: return
        P = self.P; op = expo_out((t - self.t0 - .30) / .70); cl = smooth(clamp((self.t1 - t) / .42)); e = op * cl; cx, cy = self.cx, self.cy + (1 - expo_out((t - self.t0) / .5)) * P(26); full = self.cw; w = int(self.ch + (full - self.ch) * e); x0 = int(cx - w / 2); m = self.m
        ghost = np.zeros((1,)); a_card = clamp((t - self.t0) / .18) * clamp((self.t1 - t) / .16)
        # cartão que abre: pontas fixas + miolo esticado
        cap_ = P(60) + m; L, Rr = self.card[:, :cap_], self.card[:, -cap_:]; mid = self.card[:, cap_:cap_ + 8]; mw = max(1, w + 2 * m - 2 * cap_); lay = np.concatenate([L, cv2.resize(mid, (mw, mid.shape[0]), interpolation=cv2.INTER_LINEAR), Rr], 1); blend(fr, lay, x0 - m, int(cy - self.ch / 2) - m, a_card)
        ax = x0 + self.ch / 2; tmp = fr if a_card >= .999 else fr.copy(); self._avatar(tmp, ax, cy, t)
        if tmp is not fr: fr[:] = cv2.addWeighted(fr, 1 - a_card, tmp, a_card, 0)
        a_in = smooth(clamp((e - .72) / .28))
        if a_in <= .01: return
        tx = x0 + self.ch + P(8); blend(fr, self.tx[:, :max(1, int(self.tx.shape[1]))], int(tx + (1 - a_in) * P(-18)), int(cy - self.ch / 2), a_in)
        bx, by = x0 + w - P(34) - self.bs - P(18) - self.bw / 2, cy; sx = x0 + w - P(34) - self.bs / 2
        # botão: aperta, vira "Inscrito" com a cor varrendo do centro
        tau = t - self.tc; sc = 1 - .075 * math.exp(-tau * 11) if tau >= 0 else 1; q = expo_out(tau / .35) if tau >= 0 else 0; b = self.p0
        if q > 0: b = self.p0.copy(); hw = int(self.bw / 2 * q); c = self.bw // 2; b[:, c - hw:c + hw] = self.p1[:, c - hw:c + hw]
        b = _xf(b, sc); blend(fr, b, int(bx - b.shape[1] / 2), int(by - b.shape[0] / 2), a_in)
        # sino: preenche, balança e emite ondas
        tb = t - self.tb; on = tb >= 0; sc2 = 1 + .16 * math.exp(-tb * 7) * math.cos(tb * 22) if on else 1; c = _xf(self.c1 if on else self.c0, sc2); blend(fr, c, int(sx - c.shape[1] / 2), int(by - c.shape[0] / 2), a_in); rot = 24 * math.exp(-tb * 2.6) * math.sin(tb * 2 * math.pi * 3.1) if on else 0
        ic = self.b1 if on else self.b0; h_, w_ = ic.shape[:2]; pad = P(22); big = cv2.copyMakeBorder(ic, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0)); M = cv2.getRotationMatrix2D((w_ / 2 + pad, pad + h_ * .12), rot, 1); pm = big.astype(np.float32); pm[..., :3] *= pm[..., 3:4] / 255; pm = cv2.warpAffine(pm, M, (big.shape[1], big.shape[0]), flags=cv2.INTER_LINEAR); pm[..., :3] = np.where(pm[..., 3:4] > 1, pm[..., :3] * 255 / np.maximum(pm[..., 3:4], 1), 0); blend(fr, np.clip(pm, 0, 255).astype(np.uint8), int(sx - big.shape[1] / 2), int(by - big.shape[0] / 2), a_in)
        if on and tb < 1.1:
            for i in range(2):
                u = clamp((tb - i * .16) / .75)
                if 0 < u < 1: S = P(260); wv = np.zeros((S, S, 4), np.uint8); wv[..., :3] = self.acc; al = np.zeros((S, S), np.uint8); cv2.circle(al, (S // 2, S // 2), int(self.bs / 2 + P(44) * expo_out(u)), 255, max(1, int(3 * self.k)), cv2.LINE_AA); wv[..., 3] = al; blend(fr, wv, int(sx - S / 2), int(by - S / 2), a_in * (1 - u) * .8)
        # cursor: entra, clica no botão, vai ao sino, clica e sai
        ts = self.tc - .62
        if ts <= t < self.tb + .75:
            q1 = smooth(clamp((t - ts) / .52)); q2 = smooth(clamp((t - self.tc - .22) / max(.2, self.tb - self.tc - .30))); X = (bx + P(330)) * (1 - q1) + (bx + P(40)) * q1; Y = (by + P(250)) * (1 - q1) + (by + P(14)) * q1; X = X * (1 - q2) + (sx + P(4)) * q2; Y = Y * (1 - q2) + (by + P(6)) * q2
            pr = .84 if 0 <= t - self.tc < .10 or 0 <= t - self.tb < .10 else 1.0; c = _xf(self.cur, pr); blend(fr, c, int(X - 16 * self.k), int(Y - 8 * self.k), clamp((self.tb + .75 - t) / .2) * clamp((t - ts) / .12))
