import json,subprocess,os
tr=json.load(open("transcript.json",encoding="utf-8")); W=[]
def walk(o):
    if isinstance(o,dict):
        if {"w","s","e"}<=set(o): W.append((float(o["s"]),float(o["e"]),o["w"].strip()))
        elif "word" in o and "start" in o and o["start"] is not None: W.append((float(o["start"]),float(o["end"]),o["word"].strip()))
        else:
            for v in o.values(): walk(v)
    elif isinstance(o,list):
        if len(o)==3 and isinstance(o[2],str) and isinstance(o[0],(int,float)): W.append((float(o[0]),float(o[1]),o[2].strip()))
        else:
            for v in o: walk(v)
walk(tr); W.sort()
if not W: print(str(tr)[:400]); raise SystemExit
p=json.load(open("plan.json",encoding="utf-8")); cfg=json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"),encoding="utf-8")); FP=cfg["ffprobe"]
def dur(c): return float(subprocess.run([FP,"-v","error","-show_entries","format=duration","-of","csv=p=0",c],capture_output=True,text=True).stdout or 0)
for s in p["scenes"]:
    if s["kind"]!="broll": continue
    a,b=s["src"]; d=dur(s["clip"])
    line=[]; pe=None
    for w in W:
        if a-2.0<=w[0]<a+2.2 or b-1.2<=w[0]<b+1.6:
            if pe is not None and w[0]-pe>=.12: line.append(f"<{pe:.2f}~{w[0]:.2f}>")
            line.append(w[2]); pe=w[1]
            if w[0]<b-1.2<=w[0]+.6 and b-a>3.4: line.append("//")
    print(f"{os.path.basename(s['clip'])[:-4]:13s} {a:.2f}-{b:.2f} clip {d:.1f}s de {s.get('clip_start')} :: {' '.join(line)}")
print([(round(a,2),round(b,2),c) for a,b,c in W if 86.5<a<101])
