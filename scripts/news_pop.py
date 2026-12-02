"""Pop de notícia (lower third): etiqueta + manchete + linha de contexto. Use a linha menor para deixar claro o que é
rumor/relato e o que é confirmado. Plano: "news_pops": [{"t": 365.3, "dur": 7, "tag": "NOTÍCIA", "title": "...", "sub": "..."}]"""
import os
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

def _f(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght:
        try:
            ax = f.get_variation_axes(); f.set_variation_by_axes([wght if b"wght" in (x.get("name") or b"").lower() or b"weight" in (x.get("name") or b"").lower() else x["default"] for x in ax])
        except Exception: pass
    return f

def _card(n, assets):
    SS = 2; A = lambda s: int(s * SS); ft = _f(os.path.join(assets, "Anton-Regular.ttf"), A(64)); fs = _f(os.path.join(assets, "Inter.ttf"), A(30), 650); fg = _f(os.path.join(assets, "Anton-Regular.ttf"), A(40))
    tag, title, sub = n.get("tag", "NOTÍCIA"), n["title"].upper(), n.get("sub", "")
    tw = fg.getlength(tag) + A(62); w = int(max(ft.getlength(title), fs.getlength(sub)) + tw + A(76)); h = A(164); im = Image.new("RGBA", (w + A(30), h + A(30)), (0, 0, 0, 0))
    sh = Image.new("L", im.size, 0); ImageDraw.Draw(sh).rounded_rectangle((A(10), A(14), w + A(8), h + A(14)), A(20), fill=150); sh = np.asarray(sh).astype(np.float32); sh = cv2.GaussianBlur(sh, (0, 0), A(9))
    b = np.zeros((*sh.shape, 4), np.uint8); b[..., 3] = sh.astype(np.uint8); im = Image.fromarray(b); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w, h), A(20), fill=(16, 12, 26, 244), outline=(255, 255, 255, 56), width=A(2))
    grad = np.zeros((h, int(tw), 4), np.uint8); yy = np.linspace(0, 1, h)[:, None]; c0, c1 = np.array((255, 74, 58)), np.array((226, 22, 96)); grad[..., :3] = (c0 * (1 - yy) + c1 * yy).astype(np.uint8)[:, None, :]; grad[..., 3] = 255
    m = Image.new("L", (int(tw), h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, int(tw) + A(30), h), A(20), fill=255); im.paste(Image.fromarray(grad), (0, 0), m); d = ImageDraw.Draw(im)
    d.text((tw / 2, h / 2 + A(1)), tag, font=fg, fill=(255, 255, 255, 255), anchor="mm")
    x = tw + A(34); d.text((x, A(14)), title, font=ft, fill=(255, 255, 255, 255)); d.text((x, A(112)), sub, font=fs, fill=(255, 206, 120, 255))
    arr = np.asarray(im).astype(np.float32); arr[..., :3] *= arr[..., 3:4] / 255; sm = cv2.resize(arr, (im.width // SS, im.height // SS), interpolation=cv2.INTER_AREA); al = np.maximum(sm[..., 3:4], 1e-3); sm[..., :3] = np.clip(sm[..., :3] * 255 / al, 0, 255); return sm.astype(np.uint8)

class NewsPop:
    def __init__(self, pops, assets, x=44, y=782):
        self.p = [dict(n, img=_card(n, assets)) for n in pops]; self.x, self.y = x, y
    def draw(self, fr, t):
        for n in self.p:
            a, b = n["T"], n["T"] + float(n.get("dur", 6))
            if not a <= t < b: continue
            i = min(1, (t - a) / .36) - 1; o = max(0, (t - (b - .26)) / .26); back = 1 + 2.4 * i ** 3 + 1.4 * i ** 2; im = n["img"]; x = int(self.x - (im.shape[1] + 70) * (1 - back) - (im.shape[1] + 70) * o ** 2); y = self.y
            x0 = max(x, 0); x1 = min(x + im.shape[1], fr.shape[1]); y1 = min(y + im.shape[0], fr.shape[0])
            if x1 <= x0: continue
            s = im[0:y1 - y, x0 - x:x1 - x].astype(np.float32); m = s[..., 3:4] / 255; r = fr[y:y1, x0:x1].astype(np.float32); fr[y:y1, x0:x1] = (r * (1 - m) + s[..., :3] * m).astype(np.uint8)
