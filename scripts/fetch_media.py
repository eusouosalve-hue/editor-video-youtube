"""Baixa B-roll / música / SFX a partir de uma lista JSON e registra créditos.

uso: python fetch_media.py --work W --list media.json
media.json: [{"file": "broll/teclado.mp4", "url": "<link direto do arquivo>", "page": "<página do item>",
              "title": "...", "author": "...", "source": "Pexels|Pixabay|Mixkit|Coverr|Life of Vids", "kind": "video|music|sfx"}]
- Vídeos são convertidos para H.264 1080p sem áudio (decodificação rápida no render) e cortados em no máximo 40 s.
- Gera W/media_credits.json (usado por `pipeline.py credits`).
"""
import argparse, json, os, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, load_json, save_json

ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--list", required=True)
a = ap.parse_args(); C = cfg(); FF = C["ffmpeg"]
items = load_json(a.list); cred = load_json(os.path.join(a.work, "media_credits.json"), [])
done = {c["file"] for c in cred}
for it in items:
    dst = os.path.join(a.work, it["file"]); os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        if it["file"] not in done: cred.append(it)
        continue
    raw = dst + ".download"
    try:
        req = urllib.request.Request(it["url"], headers={"User-Agent": "Mozilla/5.0", "Referer": it.get("page", "")})
        with urllib.request.urlopen(req, timeout=120) as r, open(raw, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b: break
                f.write(b)
    except Exception as e:
        print("FALHOU", it["file"], e); continue
    if it.get("kind", "video") == "video":
        subprocess.run([FF, "-v", "error", "-y", "-i", raw, "-t", "40", "-an", "-vf",
                        "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", dst], check=False)
        os.remove(raw)
    else:
        os.replace(raw, dst)
    print("ok", it["file"]); cred.append(it)
save_json(os.path.join(a.work, "media_credits.json"), cred)
print(len(cred), "itens nos créditos")
