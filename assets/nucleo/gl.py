import json
tr=json.load(open("transcript.json",encoding="utf-8")); W=[]
def walk(o):
    if isinstance(o,dict):
        if "word" in o and o.get("start") is not None: W.append((float(o["start"]),float(o["end"]),o["word"].strip()))
        elif {"w","s","e"}<=set(o): W.append((float(o["s"]),float(o["e"]),o["w"].strip()))
        else: [walk(v) for v in o.values()]
    elif isinstance(o,list):
        if len(o)==3 and isinstance(o[2],str): W.append((float(o[0]),float(o[1]),o[2].strip()))
        else: [walk(v) for v in o]
walk(tr); W.sort(key=lambda x:x[0])
