import sys, os, json, subprocess, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts")); sys.argv = sys.argv[:1]
import sfx_design as SD
W = os.path.dirname(os.path.abspath(__file__)); cfg = json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"), encoding="utf-8")); FF = cfg["ffmpeg"]; SR = 48000
R = os.environ.get("SFX_DIR", r"C:\sfx").rstrip("\\") + "\\"   # pasta da sua biblioteca de efeitos; TOT = json.load(open("out_words.json", encoding="utf-8"))["total"]; END = TOT + 1.4; N = int(END * SR)
def rd(p, af=None, ss=0, t=None): return np.frombuffer(subprocess.run([FF, "-v", "error", "-ss", str(ss), "-i", p] + (["-t", str(t)] if t else []) + ["-vn", "-ac", "2", "-ar", "48000"] + (["-af", af] if af else []) + ["-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
def wr(p, x): subprocess.run([FF, "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", p], input=np.clip(x, -1, 1).astype(np.float32).tobytes(), check=True)
def lufs(p, peak=False):
    r = subprocess.run([FF, "-hide_banner", "-nostats", "-i", p, "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr; d = json.loads(r[r.rfind("{"):r.rfind("}") + 1]); return (float(d["input_i"]), float(d["input_tp"])) if peak else float(d["input_i"])
v = rd("voice_cut.wav", "highpass=f=75,equalizer=f=220:t=q:w=1.0:g=-3,equalizer=f=420:t=q:w=1.2:g=-2,equalizer=f=3000:t=q:w=1.0:g=4,highshelf=f=9500:g=2,deesser=i=.35,acompressor=threshold=-22dB:ratio=3.2:attack=6:release=120:makeup=2,acompressor=threshold=-14dB:ratio=2:attack=20:release=250")
voice = np.zeros((N, 2), np.float32); voice[:min(N, len(v))] = v[:N]; wr("_v.wav", voice); voice *= 10 ** ((-16 - lufs("_v.wav")) / 20); VL = SD.voice_level(voice); gate = SD.voice_gate(voice.mean(1)); print("voz", round(float(VL), 1))
mix = voice.copy(); bus = np.zeros((N, 2), np.float32); used = []
def put(y, i, dst):
    a = max(0, i); b = min(N, i + len(y))
    if b > a: dst[a:b] += y[a - i:b - i]
def P(*c): return [R + x for x in c]
W_ = lambda n: "Whooshes\\" + n
# tipo -> (arquivos alternados, LU em relação à voz, opções)
K = {"swallow": (P(W_("Swoosh.mp3"), W_("haz whoosh (15).wav"), W_("Whoosh 2.wav"), W_("WOOSH.mp3")), -25, dict(lp=1500, max=.55, speed=1.25, off=-.06)),
     "born": (P(W_("SFX- Swoosh20.mp3"), W_("haz whoosh (7).wav"), W_("Swooshes 8.wav"), W_("haz whoosh (10).wav"), W_("haz whoosh (12).wav")), -20, dict(lp=3200, max=.8)),
     "card": (P("Paper\\Paper (4).wav", W_("haz whoosh (18).wav")), -19, dict(lp=4500, max=.6)),
     "iris": (P(W_("woosh-building-109596.mp3"), W_("Fast_Whoosh.wav"), W_("haz audio mangler whoosh.mp3")), -16, dict(lp=3600, max=1.2, align="peak", off=.32)),
     "iris_s": (P(W_("Fast_Whoosh.wav"), W_("Swooshes 8.wav")), -16, dict(lp=3600, max=.7, align="peak", off=.2)), "iris_big": (P(W_("woosh-building-109596.mp3")), -13, dict(lp=3600, max=1.6, align="peak", off=.34)),
     "iris_out": (P(W_("Whoosh 2.wav"), W_("Whoosh_6.mp3"), W_("haz whoosh (15).wav")), -22, dict(lp=1400, max=.7)),
     "slot": (P("mechanical sfx\\low digital click.mp3", "Impacts\\Impact_Hits_21.mp3"), -15, dict(lp=3800, max=.5)), "tap": (P("video games\\game click.mp3"), -19, dict(lp=4200, max=.3)),
     "pop": ([os.path.join(cfg["assets"], "sfx_bubble_pop.mp3")] + P("mechanical sfx\\Cute Pop Sound Effects 4.mp3"), -18, dict(lp=4000, max=.35, take=0)),
     "click": (P("mechanical sfx\\mouse click.mp3"), -14, dict(lp=5000, max=.4)), "msg": ([os.path.join(cfg["assets"], "sfx_bubble_pop.mp3")], -15, dict(lp=4200, max=.35)),
     "whoosh": (P(W_("Rake Swing Whoosh Close.mp3"), W_("haz whoosh (12).wav"), W_("SFX- Swoosh20.mp3")), -19, dict(lp=3000, max=.9)),
     "hit": (P("Impacts\\Slam\\Slam_Deep_01.mp3", "Booms\\05 Evolve_Boom Shot.wav", "Impacts\\Slam\\Slam_Deep_02.mp3"), -13, dict(lp=900, max=2.2, fo=.9)),
     "slam": (P("Impacts\\Slam\\Slam_Deep_01.mp3"), -14, dict(lp=900, max=1.6)), "step": (P("Booms\\01 Boom.wav", "Booms\\06 Evolve_Boom Hint of Metal.wav", "Booms\\Cinematic boom.mp3"), -11, dict(lp=700, max=2.6, fo=1.1, off=.12)),
     "folder": (P("Doors\\Door Lock 5.wav"), -19, dict(lp=2600, max=.5)), "pulse": (P("Heartbeat\\NGTVST - Heartbeat 1.wav"), -17, dict(max=.7, fo=.2)), "ok": (P("mechanical sfx\\apple pay ding.mp3"), -18, dict(lp=3000, max=1.1)),
     "fader": (P("mechanical sfx\\low digital click.mp3"), -17, dict(lp=3600, max=.4)), "boom_s": (P("Booms\\12 Universe Boom B.wav"), -12, dict(lp=1200, max=2.4, fo=1)), "err": (P("Glitches\\FByte Glitch 4.mp3"), -15, dict(lp=3000, max=.5)),
     "servo": (P("Transformation\\Transformation (9).wav"), -15, dict(lp=2400, max=2.0, fo=.8)), "ignite": (P("Electric\\SFX- Electric5.mp3"), -14, dict(lp=2600, max=1.6, fo=.8)), "wipe": (P("Riser\\Short Risers\\haz - Smooth Approach Riser.wav"), -16, dict(lp=3400, max=2.2, align="peak", off=1.15)),
     "punch": (P("Fight\\Punch.wav"), -11, dict(lp=3000, max=.8)), "gears": (P("Clock\\NGTVST - Clock 2.wav"), -15, dict(lp=3200, max=2.6, fo=.6)), "scan": (P("camera\\SFX Camera Shutter 02.wav"), -16, dict(lp=4500, max=.5)), "tick": (P("mechanical sfx\\clock ticking.mp3"), -15, dict(lp=3000, max=1.6)),
     "stack": (P("Impacts\\Hit\\Impact_Hits_22.mp3"), -14, dict(lp=2600, max=.6)), "gap": (P(W_("Whoosh_6.mp3")), -16, dict(max=.8)), "pencil": (P("Paper\\Paper (1).wav"), -15, dict(lp=4000, max=1.2)), "chisel": (P("Impacts\\Impact_Hits_21.mp3"), -14, dict(lp=4000, max=.5)),
     "drawer": (P("Doors\\Door Lock 2.wav"), -11, dict(max=2, room="small")), "cardin": (P("camera\\-camera-shutter-hard-click-1430.wav"), -13, dict(lp=4500, max=.5)), "glitch": (P("Glitches\\Glitch Impact.mp3"), -15, dict(lp=2600, max=1.4)), "grow": (P("Riser\\Short Risers\\haz - Smooth Approach Riser.wav"), -20, dict(lp=2600, max=2.6)),
     "grow_s": (P("Riser\\Short Risers\\haz - Smooth Approach Riser.wav"), -20, dict(lp=2400, max=2.2)), "cash": (P("mechanical sfx\\cash register.wav"), -19, dict(lp=3600, max=1.4)), "rush": (P("Street Car\\Car Pass by 2.wav"), -13, dict(lp=2600, max=3.4, fo=1)), "tape": (P("Analog Sounds\\haz_Analog_Tape_Recording.wav"), -19, dict(lp=2400, max=2.4, fo=.8)),
     "clock": (P("Clock\\NGTVST - Clock 2.wav"), -13, dict(lp=3200, max=3.4, fo=.6)), "final": (P("Impacts\\Downer\\NGTVST - Downer 3.wav"), -15, dict(lp=900, max=2.0, fo=.6))}
S = json.load(open("sfx_out.json")); cnt = {}; last = {}; n = 0
for t, kind, g in S:
    if kind == "type":   # teclado real pelo tempo da digitação
        y = SD.shot(dict(st=(cnt.setdefault("type", 0) * .7) % 7, dur=max(.35, g), lp=4200, fo=.08), R + "mechanical sfx\\typing keyboard.mp3", VL - 17); cnt["type"] += 1
        if y: put(y[0], int(t * SR), bus); n += 1
        continue
    if kind not in K: print("sem som", kind); continue
    if t - last.get(kind, -9) < .10 or (kind in ("swallow", "iris_out") and t - last.get("_low", -9) < .22): continue     # não empilha
    last[kind] = t
    if kind in ("swallow", "iris_out"): last["_low"] = t
    F, lu, o = K[kind]; o = dict(o); off = o.pop("off", 0); i = cnt.get(kind, 0); cnt[kind] = i + 1; f = F[i % len(F)]
    if not os.path.exists(f): print("falta", f); continue
    if kind == "slot": o["speed"] = [1, 1.06, 1.12, 1.19, 1.26, 1.33][int(g) % 6]          # cada encaixe sobe um degrau
    y = SD.shot(o, f, VL + lu)
    if y: put(y[0], int((t + off) * SR) - y[1], bus); n += 1; used.append(f)
# camas: o som do lugar durante cada imagem cheia
AT = "Atmos\\"; AMB = [(35.1, 38.4, "Heartbeat\\NGTVST - Heartbeat 2.wav", -17), (40.2, 43.2, AT + "Water Movement Tub (1).mp3", -22), (84.0, 87.0, AT + "Underwater Ambience  (1).mp3", -17), (101.7, 113.0, "Electric\\Electric intro.mp3", -25), (115.8, 120.6, "Paper\\Paper (6).wav", -24), (127.8, 131.0, AT + "haz - House Night Ambience.mp3.mp3", -19), (143.8, 147.5, AT + "haz - House Night Ambience.mp3.mp3", -17), (157.1, 161.7, AT + "Restaurant Crowd.mp3", -30), (182.1, 185.3, "Analog Sounds\\haz_Camcorder_VHS_Vintage.wav", -27), (185.3, 189.0, AT + "haz - Nature Birds Ambience.mp3", -21), (226.2, 229.4, "Heartbeat\\NGTVST - Heartbeat 1.wav", -19), (243.3, 247.2, AT + "haz - House Night Ambience.mp3.mp3", -20), (247.2, 251.9, AT + "haz - Busy City Streets Ambience.mp3", -17), (283.1, 286.9, "Analog Sounds\\haz_Camcorder_VHS_Vintage.wav", -29), (352.0, 355.0, AT + "haz - Urban City Ambience 1.mp3", -21), (386.9, 390.6, AT + "haz - House Night Ambience.mp3.mp3", -20), (394.2, 399.2, "Electric\\Electric intro.mp3", -18), (399.7, 403.2, "Heartbeat\\NGTVST - Heartbeat 1.wav", -18)]
for a, b, f, lu in AMB:
    if not os.path.exists(R + f): print("falta cama", f); continue
    y = SD.bed(dict(lp=2600, fi=.35, fo=.7, **({"win": [0, 8]} if "Heartbeat" in f else {"win": [0, 9]} if "Electric" in f else {"win": [0, 3.9]} if "Tub" in f else {"win": [0, 9]} if "Paper" in f else {})), R + f, b - a + .6, VL + lu)
    if y is not None: i = int((a - .1) * SR); g = gate[max(0, i):max(0, i) + len(y)]; y = y[:len(g)] * (1 - .35 * g)[:, None]; put(y, i, bus); used.append(R + f)
# trilha por ato
MUS = [(0.0, 16.6, "m0", 30.0), (16.25, 97.6, "m4", 0.0), (97.1, 150.0, "m1", 18.0), (149.7, 199.0, "m4", 84.0), (198.2, 216.4, "m2", 0.0), (215.6, 265.9, "m5", 0.0), (265.6, 346.9, "m5", 84.0), (346.6, 404.0, "m6", 0.0), (403.2, END, "m6", 66.0)]
mus = np.zeros((N, 2), np.float32)
for a, b, f, ss in MUS:
    y = rd(f"mus/{f}.mp3", "highpass=f=32,equalizer=f=2200:t=q:w=.8:g=-4", ss, b - a + .2); wr("_m.wav", y); y *= 10 ** ((-16 - lufs("_m.wav")) / 20); L = len(y); fi, fo = int(.5 * SR), int(.9 * SR); y[:fi] *= np.sin(np.linspace(0, np.pi / 2, fi))[:, None]; y[-fo:] *= np.cos(np.linspace(0, np.pi / 2, fo))[:, None]
    if f == "m6" and b == END: q = int(1.6 * SR); y[-q:] *= np.linspace(1, 0, q)[:, None] ** 1.5
    put(y, int(a * SR), mus)
t = np.arange(N) / SR; g = -10.5 - 6.5 * gate
for s in S:   # recolhe antes do golpe e volta com a imagem
    if s[1] in ("step", "iris_big", "hit"):
        a = s[0]; m0 = int(max(0, a - .55) * SR); m1 = int((a + .02) * SR); g[m0:m1] -= 9 * np.clip(np.linspace(0, 2.2, m1 - m0), 0, 1)
env = 10 ** (np.interp(t, t[::240], g[::240]) / 20); mix += mus * env[:, None]; mix += bus * (1.12 - .16 * gate)[:, None]
wr("_pre.wav", mix); L = lufs("_pre.wav"); G = -14 - L
for _ in range(3):
    subprocess.run([FF, "-v", "error", "-y", "-i", "_pre.wav", "-af", f"volume={G:.2f}dB,alimiter=limit=0.77:attack=3:release=80:level=false", "-c:a", "pcm_s16le", "mix.wav"], check=True); l, tp = lufs("mix.wav", True); G += -14 - l
print("mix", l, tp, "sfx", n); json.dump(sorted(set(used)), open("sfx_used.json", "w", encoding="utf-8"), ensure_ascii=False)
# clareza
from scipy.signal import butter, sosfiltfilt
so = butter(4, [500, 4000], "band", fs=SR, output="sos"); vb = sosfiltfilt(so, voice.mean(1)); rb = sosfiltfilt(so, (mix - voice).mean(1)); w = SR // 2; M = []
for i in range(0, N - w, w):
    a, b = 10 * np.log10((vb[i:i + w] ** 2).mean() + 1e-12), 10 * np.log10((rb[i:i + w] ** 2).mean() + 1e-12)
    if a > -34: M.append((i / SR, a - b))
d = np.array([x[1] for x in M]); print("margem mediana %.1f p10 %.1f" % (np.median(d), np.percentile(d, 10))); print([(round(x, 1), round(y, 1)) for x, y in M if y < 3][:40])
