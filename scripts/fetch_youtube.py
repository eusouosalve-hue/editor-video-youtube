"""B-roll do YouTube (complemento quando os bancos gratuitos não bastam), via yt-dlp.

Por padrão só aceita vídeos com licença **Creative Commons (CC BY)**: reutilização permitida pelo autor, com
atribuição obrigatória (o `pipeline.py credits` gera as linhas para colar na descrição).
Vídeos com a licença padrão do YouTube só entram com `--allow-noncc`, e apenas com o OK explícito do usuário
(risco de Content ID e de strike de direitos autorais, que é bem pior que uma reivindicação).

uso:
  python fetch_youtube.py search --work W --q "data center servers" [--n 16] [--any-license]
      -> lista + W/yt/cand_<slug>.txt (para thumbsheet.py) + W/yt/search_<slug>.json
  python fetch_youtube.py storyboard --work W --id <id> [--step 5] [--max 1500]
      -> baixa versão leve (360p, sem áudio) e monta W/yt/story_<id>.jpg com o tempo de cada quadro
  python fetch_youtube.py grab --work W --id <id> --start 83.5 --dur 6 --file broll/Y01.mp4 [--zoom 1.08] [--allow-noncc]
      -> trecho em H.264 1080p30 sem áudio + entrada em W/media_credits.json (source "YouTube")
"""
import argparse, json, os, re, subprocess, sys, glob, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, load_json, save_json

ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["search", "storyboard", "grab", "info"])
ap.add_argument("--work", required=True); ap.add_argument("--q", default=""); ap.add_argument("--n", type=int, default=16)
ap.add_argument("--any-license", action="store_true", help="busca sem o filtro Creative Commons")
ap.add_argument("--id", default=""); ap.add_argument("--step", type=float, default=5); ap.add_argument("--max", type=float, default=1500)
ap.add_argument("--start", type=float, default=0); ap.add_argument("--dur", type=float, default=6)
ap.add_argument("--file", default=""); ap.add_argument("--zoom", type=float, default=1.0)
ap.add_argument("--allow-noncc", action="store_true")
a = ap.parse_args()
C = cfg(); FF = C["ffmpeg"]; YT = C.get("ytdlp") or "yt-dlp"
YD = os.path.join(a.work, "yt"); os.makedirs(YD, exist_ok=True)
BASE = [YT, "--no-warnings", "--ffmpeg-location", os.path.dirname(FF)]
if C.get("deno"): BASE += ["--js-runtimes", "deno:" + C["deno"]]

def url_of(i): return i if i.startswith("http") else f"https://www.youtube.com/watch?v={i}"
def vid_of(i):
    m = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", i); return m.group(1) if m else i
def ytjson(args):
    r = subprocess.run(BASE + ["-J"] + args, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0: raise SystemExit("yt-dlp falhou:\n" + r.stderr[-1500:])
    return json.loads(r.stdout)
def is_cc(info): return "creative commons" in (info.get("license") or "").lower()
def fmt(t): t = int(t or 0); return f"{t // 60}:{t % 60:02d}"

if a.mode == "search":
    sp = "" if a.any_license else "&sp=EgIwAQ%253D%253D"  # filtro "Creative Commons" da busca do YouTube
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(a.q) + sp
    d = ytjson(["--flat-playlist", "--playlist-end", str(a.n), url])
    slug = re.sub(r"[^a-z0-9]+", "_", a.q.lower()).strip("_")[:40]
    rows = []
    for e in d.get("entries", []):
        if not e or e.get("ie_key", "Youtube") not in ("Youtube", None) or len(e.get("id", "")) != 11: continue
        rows.append({"id": e["id"], "title": e.get("title"), "channel": e.get("channel") or e.get("uploader"),
                     "duration": e.get("duration"), "url": url_of(e["id"]),
                     "thumb": f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg"})
    save_json(os.path.join(YD, f"search_{slug}.json"), rows)
    open(os.path.join(YD, f"cand_{slug}.txt"), "w", encoding="utf-8").write("\n".join(f"{r['id']}|{r['thumb']}" for r in rows))
    print(f"{len(rows)} resultados {'(Creative Commons)' if not a.any_license else '(QUALQUER licença)'} -> {YD}\\cand_{slug}.txt")
    for r in rows: print(f"  {r['id']}  {fmt(r['duration']):>6}  {str(r['channel'])[:22]:22}  {str(r['title'])[:70]}")

elif a.mode == "info":
    info = ytjson(["--skip-download", url_of(a.id)])
    print(json.dumps({k: info.get(k) for k in ("id", "title", "channel", "duration", "license", "upload_date", "webpage_url")},
                     ensure_ascii=False, indent=1))

elif a.mode == "storyboard":
    vid = vid_of(a.id); low = os.path.join(YD, "cache", vid + ".mp4"); os.makedirs(os.path.dirname(low), exist_ok=True)
    info = ytjson(["--skip-download", url_of(vid)])
    print(f"{info.get('title')} | {info.get('channel')} | {fmt(info.get('duration'))} | licença: {info.get('license') or 'YouTube padrão'}")
    if not is_cc(info): print("ATENÇÃO: não é Creative Commons; só use com --allow-noncc e com o OK do usuário.")
    if not os.path.exists(low):
        end = min(info.get("duration") or a.max, a.max)
        r = subprocess.run(BASE + ["-f", "bv*[height<=360][ext=mp4]/bv*[height<=360]/wv*", "--download-sections", f"*0-{end}",
                                   "-o", low, url_of(vid)], capture_output=True, text=True, encoding="utf-8")
        if r.returncode != 0 or not os.path.exists(low): raise SystemExit("download falhou:\n" + r.stderr[-1500:])
    fr = os.path.join(YD, "cache", vid + "_f"); os.makedirs(fr, exist_ok=True)
    for f in glob.glob(os.path.join(fr, "*.jpg")): os.remove(f)
    # select (não fps): o quadro k fica exatamente em k*step, então o rótulo bate com o --start do grab
    sel = f"select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,{a.step - 0.02})'"
    subprocess.run([FF, "-v", "error", "-i", low, "-vf", sel + ",scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2",
                    "-fps_mode", "vfr", "-q:v", "4", os.path.join(fr, "%05d.jpg")], check=True)
    from PIL import Image, ImageDraw, ImageFont
    fs = sorted(glob.glob(os.path.join(fr, "*.jpg"))); cols = 10; rws = (len(fs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 320, rws * 180), (15, 15, 15)); dr = ImageDraw.Draw(sheet)
    try: f = ImageFont.truetype("arial.ttf", 20)
    except Exception: f = ImageFont.load_default()
    for k, p in enumerate(fs):
        x, y = (k % cols) * 320, (k // cols) * 180; sheet.paste(Image.open(p), (x, y))
        lab = f"{k * a.step:.0f}s"; dr.rectangle([x, y, x + 12 + dr.textlength(lab, font=f), y + 26], fill=(0, 0, 0))
        dr.text((x + 6, y + 2), lab, font=f, fill=(255, 230, 0))
    out = os.path.join(YD, f"story_{vid}.jpg"); sheet.save(out, quality=85)
    print("ok ->", out, f"({len(fs)} quadros, 1 a cada {a.step:g}s)")

elif a.mode == "grab":
    if not a.file: raise SystemExit("--file obrigatório (ex.: broll/Y01.mp4)")
    vid = vid_of(a.id); info = ytjson(["--skip-download", url_of(vid)])
    cc = is_cc(info)
    if not cc and not a.allow_noncc:
        raise SystemExit(f"RECUSADO: '{info.get('title')}' não é Creative Commons (licença: {info.get('license') or 'YouTube padrão'}).\n"
                         "Procure um vídeo CC ou peça o OK do usuário e use --allow-noncc.")
    dst = os.path.join(a.work, a.file); os.makedirs(os.path.dirname(dst), exist_ok=True)
    raw = dst + ".yt.mp4"
    if os.path.exists(raw): os.remove(raw)
    s0 = max(0.0, a.start - 2.0)  # baixa com folga de 2 s e corta com precisão no ffmpeg
    r = subprocess.run(BASE + ["-f", "bv*[height<=1080][height>=720][ext=mp4]/bv*[height<=1080][height>=720]/bv*[height<=1080]",
                               "--download-sections", f"*{s0}-{a.start + a.dur + 1}", "-o", raw, url_of(vid)],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0 or not os.path.exists(raw): raise SystemExit("download falhou:\n" + r.stderr[-1500:])
    vf = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080"
    if a.zoom > 1.0: vf += f",crop=iw/{a.zoom}:ih/{a.zoom},scale=1920:1080"  # corta marca d'água/bordas
    subprocess.run([FF, "-v", "error", "-y", "-ss", f"{a.start - s0:.3f}", "-i", raw, "-t", f"{a.dur:.3f}", "-an",
                    "-vf", vf + ",fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", dst], check=True)
    os.remove(raw)
    page = f"https://www.youtube.com/watch?v={vid}&t={int(a.start)}s"
    item = {"file": a.file.replace("\\", "/"), "kind": "video", "source": "YouTube", "title": info.get("title"),
            "author": info.get("channel") or info.get("uploader"), "page": page,
            "license": info.get("license") or "Licença padrão do YouTube", "cc": cc,
            "range": f"{fmt(a.start)}–{fmt(a.start + a.dur)}"}
    cp = os.path.join(a.work, "media_credits.json"); cred = [c for c in load_json(cp, []) if c["file"] != item["file"]]
    cred.append(item); save_json(cp, cred)
    print(f"ok {a.file}  ({item['range']} de '{item['title']}', {item['author']}, {'CC BY' if cc else 'NÃO-CC'})")
