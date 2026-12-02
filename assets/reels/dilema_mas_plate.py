import shutil, os
"""Placa-pôster do Morpheus: sobe a imagem 170 px (pílulas acima da UI do app), levanta a luz e divide em vermelho/azul."""
import cv2, numpy as np, subprocess
P = os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\projects")
OUT = P + r"\shorts_viral\hf\reel\assets\media"
FF = shutil.which("ffmpeg") or "ffmpeg"
W, H = 1080, 1920; SHIFT = 170
src = cv2.resize(cv2.imread(P + r"\reel_matrix\plate_morpheus.png"), (W, H)).astype(np.float32) / 255
img = np.zeros_like(src); img[:H - SHIFT] = src[SHIFT:]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
lum = img.mean(2, keepdims=True)
img = np.clip((img - 0.015) * 1.72, 0, 1) ** 0.82                     # levanta rosto e mãos, pretos densos
for m, c, k in ((np.clip(1 - xx / (W * .62), 0, 1) ** 1.5, (60, 40, 255), .42), (np.clip((xx - W * .38) / (W * .62), 0, 1) ** 1.5, (255, 130, 40), .46)):
    img = 1 - (1 - img) * (1 - (m * k)[..., None] * (np.array(c, np.float32) / 255) * np.clip(lum * 3 + .28, 0, 1))
# rodapé: some com o texto antigo e vira um brilho vermelho/azul
fade = np.clip((1395 - yy) / 120, 0, 1)[..., None]; img *= fade
floor = np.exp(-((yy - 1520) / 300) ** 2)[..., None]
img += floor * (1 - fade) * (np.clip(1 - xx / 620, 0, 1)[..., None] * np.array((.03, .02, .30), np.float32) + np.clip((xx - 460) / 620, 0, 1)[..., None] * np.array((.34, .10, .02), np.float32))
cv2.imwrite(OUT + r"\plate.png", (np.clip(img, 0, 1) * 255).astype(np.uint8))
# quadros congelados do "MAS"
M = OUT
for name, clip, t in (("freeze1", "c02", 2.32), ("freeze2", "c12", 1.22)):
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-ss", str(t), "-i", f"{M}\\{clip}.mp4", "-frames:v", "1", "-vf", "hue=s=0,eq=contrast=1.25:brightness=-0.16", f"{M}\\{name}.jpg"], check=True)
print("ok")
