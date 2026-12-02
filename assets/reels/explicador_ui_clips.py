# Modelo da skill: copie para $W\gen_clips.py. ROT = roteiro visual do reels "Comece a criar agora"; troque pelo seu.
# FACE = centro do rosto/assunto (fração da altura) medido NO CLIPE PROCESSADO; vira object-position no painel B.
"""Gera clips.json (formato do reel_clips.py) a partir do roteiro visual abaixo."""
import json, os
W = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(W, "broll")
G = "eq=contrast=1.08:saturation=1.14:brightness=0.012,vignette=angle=0.42"
DULL = "hue=s=0.3,eq=contrast=1.12:brightness=-0.02,vignette=angle=0.5"
# nome, fonte, início na fonte, início na timeline, fim na timeline, extra
ROT = [
    ("P0", "P0_ring", 0.0, 0.0, 6.05, {}),
    ("c01", "B01_doubt", 1.0, 6.05, 7.75, {}),
    ("c02", "B02_lens", 1.0, 7.75, 8.65, {}),
    ("c03", "B03_studio", 1.0, 8.65, 9.75, {}),
    ("c04", "B04_crew", 1.0, 9.75, 10.85, {}),
    ("c05", "B05_monitor", 1.0, 10.85, 12.15, {}),
    ("c06", "B06_ringphone", 1.0, 13.86, 14.95, {}),
    ("c07", "B07_gimbal", 1.0, 14.95, 15.55, {}),
    ("c08", "B08_senior", 1.0, 15.55, 16.55, {}),
    ("c09", "B09_laugh", 1.0, 16.55, 18.35, {}),
    ("c10", "B10_clock", 1.0, 18.35, 19.65, {}),
    ("c11", "B11_gimbal2", 1.0, 19.65, 20.85, {}),
    ("c12", "B12_headdown", 1.0, 20.85, 22.35, {}),
    ("c13", "B13_handphone", 1.0, 22.35, 23.95, {}),
    ("c14", "B14_solo", 1.0, 26.55, 29.05, {}),
    ("c15", "B15_notesface", 1.0, 29.05, 30.55, {}),
    ("c16", "B16_notewall", 1.0, 30.55, 31.95, {}),
    ("c16b", "B15_notesface", 4.0, 31.95, 33.35, {}),
    ("c17", "B17_chart", 1.0, 33.35, 34.75, {}),
    ("c18", "B18_strategy", 1.0, 34.75, 36.85, {}),
    ("c19", "B19_typing", 1.0, 36.85, 38.95, {}),
    ("c20", "B20_editor", 1.0, 38.95, 40.65, {}),
    ("c21", "B21_plan", 1.0, 40.65, 42.95, {}),
    ("c22", "B22_app", 1.0, 42.95, 44.45, {}),
    ("c22b", "B06_ringphone", 4.0, 44.45, 46.25, {}),
    ("c23", "B23_selfie", 1.0, 47.55, 49.65, {}),
    ("c24", "B24_smile", 1.0, 49.65, 50.75, {}),
    ("c25", "B25_fashion", 1.0, 50.75, 52.95, {"grade": DULL}),
    ("c26", "B26_calendar", 1.0, 52.95, 55.95, {}),
    ("s1", "B27_runners", 1.0, 54.55, 57.95, {}),
    ("s2", "B28_chartlook", 1.0, 55.95, 57.95, {}),
    ("c29", "B29_demolish", 1.0, 58.0, 62.15, {}),
    ("c30", "B30_desktop", 1.0, 59.1, 62.15, {}),
    ("c31", "B31_gamer", 1.0, 60.7, 62.15, {}),
    ("c33", "B33_vlog", 1.0, 63.75, 65.75, {}),
]
FACE = {'P0': 0.3, 'c01': 0.4, 'c02': 0.45, 'c03': 0.35, 'c04': 0.52, 'c05': 0.38, 'c06': 0.58, 'c07': 0.52, 'c08': 0.3, 'c09': 0.33, 'c10': 0.45, 'c11': 0.32, 'c12': 0.42, 'c13': 0.62, 'c14': 0.42, 'c15': 0.45, 'c16': 0.45, 'c16b': 0.45, 'c17': 0.5, 'c18': 0.5, 'c19': 0.42, 'c20': 0.42, 'c21': 0.55, 'c22': 0.5, 'c22b': 0.62, 'c23': 0.3, 'c24': 0.4, 'c25': 0.45, 'c26': 0.4, 's1': 0.4, 's2': 0.55, 'c29': 0.55, 'c30': 0.5, 'c31': 0.33, 'c33': 0.55}
over = json.load(open(os.path.join(W, "clip_overrides.json"), encoding="utf-8")) if os.path.exists(os.path.join(W, "clip_overrides.json")) else {}
out = []
for n, src, ss, a, b, ex in ROT:
    o = over.get(n, {})
    e = {"t": a, "face": FACE.get(n, .45), "show": round(b - a - 0.01, 2), "grade": G, **ex, **{k: v for k, v in o.items() if k not in ("ss", "cx")}}
    out.append([n, os.path.join(B, src + ".mp4"), o.get("ss", ss), round(b - a, 2), o.get("cx", 0.5), "full", e])
json.dump(out, open(os.path.join(W, "clips.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print(len(out), "clipes")
