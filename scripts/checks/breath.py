import json,re,numpy as np,wave,subprocess,sys
from scipy.signal import butter,sosfiltfilt
def rd(p):
    w=wave.open(p); n=w.getnchannels(); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768; return x.reshape(-1,n).mean(1),w.getframerate()
m,sr=rd("mix.wav"); p=json.load(open("plan.json",encoding="utf-8")); K=json.load(open("keep_raw.json"))
FPS=30; PA=sorted([[round(a[0]*FPS)/FPS,round(a[1]*FPS)/FPS] for a in p["pauses"]])
def mt(t,incl=True):
    o=0
    for a,b in K:
        if t>=b: o+=b-a
        elif t>a: o+=t-a
    return o+sum(s for q,s in PA if (q<t))
bands={"sub":(25,120),"mid":(150,900),"pres":(900,4000)}
F={k:sosfiltfilt(butter(3,v,"band",fs=sr,output="sos"),m).astype(np.float32) for k,v in bands.items()}
db=lambda x:10*np.log10((x*x).mean()+1e-12)
print("pausa(src) out dur | antes(sub mid pres) | respiro(sub mid pres)")
for q,s in PA:
    o=mt(q); a=int(o*sr); L=int(min(s,1.2)*sr); pr=slice(max(0,a-int(1.4*sr)),max(1,a-int(.4*sr))); br=slice(a+int(.2*sr),a+L)
    print(f"{q:7.2f} {int(o//60)}:{o%60:04.1f} {s:.1f} | "+" ".join(f"{db(F[k][pr]):5.0f}" for k in bands)+" | "+" ".join(f"{db(F[k][br]):5.0f}" for k in bands))
