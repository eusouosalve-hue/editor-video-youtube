import os
import json,sys,io,re
sys.stdout=io.TextIOWrapper(sys.stdout.buffer,encoding="utf-8")
d=json.load(open(os.path.expandvars(r'%LOCALAPPDATA%\yt-video-editor\assets\sfx_library.json'),encoding='utf-8')); it=d if isinstance(d,list) else d.get('items',d.get('files')); it=list(it.values()) if isinstance(it,dict) else it
for pat in sys.argv[1:]:
    pat,_,mx=pat.partition("@"); mx=float(mx or 999)
    r=[]
    for x in it:
        h=max([c[1] for c in (x['heard'] or []) if re.search(pat,c[0],re.I)] or [0]); n=1 if re.search(pat,x['rel'],re.I) else 0
        if (h>.25 or n) and x['dur']<=mx: r.append((n+h,x))
    r.sort(key=lambda z:-z[0]); print("##",pat,len(r))
    for s,x in r[:9]: print("  ",x['rel'][-70:],"d",round(x['dur'],1),"hi",x['high'],"lo",x['low'],"pk",x['peak'],"L",x['loud'],"rise",x['rise'],(x['heard'] or [])[:2])
