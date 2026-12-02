import json, os
W = os.path.dirname(os.path.abspath(__file__))
DUR = 66.0
tpl = open(os.path.join(W, "hf", "gta_template.html"), encoding="utf-8").read()
segs = json.load(open(os.path.join(W, "transcript.json"), encoding="utf-8"))
words = []
for s in segs:
    for w in s["words"]:
        t = w["w"].strip()
        if not t: continue
        if t == "%" and words: words[-1]["text"] += "%"; words[-1]["end"] = round(w["e"], 3); continue
        words.append({"text": t, "start": round(w["s"], 3), "end": round(w["e"], 3)})
clips = json.load(open(os.path.join(W, "clips.json"), encoding="utf-8"))
vids = []
for name, src, ss, dur, cx, mode, extra in clips:
    t = extra["t"]
    if mode == "card":
        vids.append(f'      <video id="v_{name}_bg" class="clip broll" data-start="{t}" data-duration="{dur}" data-media-start="0" data-track-index="1" muted playsinline src="assets/media/{name}_bg.mp4"></video>')
        vids.append(f'      <video id="v_{name}_fg" class="clip fg" data-start="{t}" data-duration="{dur}" data-media-start="0" data-track-index="2" muted playsinline src="assets/media/{name}_fg.mp4"></video>')
    else:
        vids.append(f'      <video id="v_{name}" class="clip broll" data-start="{t}" data-duration="{dur}" data-media-start="0" data-track-index="1" muted playsinline src="assets/media/{name}.mp4"></video>')
star = '<div class="star" id="s{i}"><svg class="o" viewBox="0 0 100 100"><polygon points="50,5 61,38 96,38 68,58 79,92 50,72 21,92 32,58 4,38 39,38" /></svg><svg class="f" viewBox="0 0 100 100"><polygon points="50,5 61,38 96,38 68,58 79,92 50,72 21,92 32,58 4,38 39,38" /></svg></div>'
belt = "".join(f'<span class="pill{c}">{x}</span>' for x, c in [("Grind", ""), ("$ Microtransação", " r"), ("Grind", ""), ("$$$", " r"), ("Repete", " c")] * 3)
tedio = "".join(f'<span class="a" style="display: inline-block; font-size: 220px; color: #cfcfd4; text-shadow: 0 8px 0 rgba(0,0,0,0.8)">{c}</span>' for c in "TÉDIO")
rep = {"__DUR__": str(DUR), "__WORDS__": json.dumps(words, ensure_ascii=False), "__VIDEOS__": "\n".join(vids),
       "__STARS__": "".join(star.format(i=i) for i in range(5)), "__BELT__": belt, "__TEDIO__": tedio,
       "__LEAKS__": "[7.55, 15.05, 27.85, 38.0, 52.25, 59.45, 63.2]", "__GLITCHES__": "[2.25, 30.1, 36.1, 48.5, 50.9]",
       "__FLASHES__": "[3.5, 10.4, 13.0, 21.0, 25.0, 31.35, 34.5, 40.5, 55.2, 57.7, 61.4]"}
for k, v in rep.items(): tpl = tpl.replace(k, v)
open(os.path.join(W, "hf", "gta", "index.html"), "w", encoding="utf-8").write(tpl)
print(len(words), "palavras;", len(vids), "vídeos")
