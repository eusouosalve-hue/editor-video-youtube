"""Linha dos olhos do apresentador (âncora dos zooms), com o detector facial YuNet do OpenCV.

uso: python detect_eyes.py --work W [--samples 40]
Amostra quadros do vídeo usado (meta.json src_used), detecta rosto + olhos e grava em meta.json:
  "eyes": [x, y] (ponto médio entre os olhos, mediana), "face_box": [x, y, w, h] (mediana), no quadro 1920x1080.
Modelo: assets/face_detection_yunet_2023mar.onnx (opencv_zoo, licença MIT); o setup.ps1 baixa.
"""
import argparse, os, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, load_json, save_json

ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--samples", type=int, default=40)
a = ap.parse_args()
C = cfg(); META = load_json(os.path.join(a.work, "meta.json"))
model = os.path.join(C["assets"], "face_detection_yunet_2023mar.onnx")
if not os.path.exists(model):
    import urllib.request
    urllib.request.urlretrieve("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx", model)
W, H = 1920, 1080
det = cv2.FaceDetectorYN.create(model, "", (W, H), 0.7, 0.3, 5000)
dur = float(META["duration"]); eyes = []; boxes = []
for k in range(a.samples):
    t = dur * (k + 0.5) / a.samples
    raw = subprocess.run([C["ffmpeg"], "-v", "error", "-ss", f"{t:.2f}", "-i", META["src_used"], "-frames:v", "1",
                          "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True).stdout
    if len(raw) < W * H * 3: continue
    img = np.frombuffer(raw[:W * H * 3], np.uint8).reshape(H, W, 3)
    _, faces = det.detect(img)
    if faces is None or len(faces) == 0: continue
    f = max(faces, key=lambda r: r[2] * r[3])          # maior rosto = apresentador
    (x, y, w, h), (rex, rey, lex, ley) = f[:4], f[4:8]  # caixa + olho direito/esquerdo
    eyes.append(((rex + lex) / 2, (rey + ley) / 2)); boxes.append((x, y, w, h))
if len(eyes) < 3: raise SystemExit("rosto não detectado em quadros suficientes; defina \"eyes\": [x, y] no plan.json")
ex, ey = np.median(np.array(eyes), 0); bx = np.median(np.array(boxes), 0)
META["eyes"] = [int(ex), int(ey)]; META["face_box"] = [int(v) for v in bx]
save_json(os.path.join(a.work, "meta.json"), META)
print(f"olhos em ({int(ex)}, {int(ey)}) = {ey / H:.0%} da altura | rosto {bx[2]:.0f}x{bx[3]:.0f}px | {len(eyes)}/{a.samples} quadros")
