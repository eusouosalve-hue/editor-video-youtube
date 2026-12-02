import numpy as np, wave
from scipy.signal import butter, sosfiltfilt
def rd(p):
    w=wave.open(p); n=w.getnchannels(); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768
    return x.reshape(-1,n).mean(1), w.getframerate()
v,sr=rd("voice_norm.wav"); m,_=rd("mix_pre.wav"); n=min(len(v),len(m)); v,m=v[:n],m[:n]
so=butter(4,[500,4000],"band",fs=sr,output="sos"); vb=sosfiltfilt(so,v).astype(np.float32); mb=sosfiltfilt(so,m).astype(np.float32)
W=int(sr*.5); rows=[]
for i in range(0,n-W,W):
    a,b=vb[i:i+W],mb[i:i+W]; ev=(a*a).mean()
    g=(a*b).sum()/max((a*a).sum(),1e-9); r=b-g*a
    rows.append((i/sr,10*np.log10(ev*g*g+1e-12),10*np.log10((r*r).mean()+1e-12),g))
R=np.array(rows); sp=R[:,1]>-38; mar=R[:,1]-R[:,2]
print("ganho mediano",np.median(R[sp,3]).round(3),"margem mediana voz-cama (500-4k):",np.median(mar[sp]).round(1),"p10",np.percentile(mar[sp],10).round(1))
for t,a,b,g in R[sp&(mar<7)]: print(f"{int(t//60)}:{t%60:04.1f} voz {a:.0f} cama {b:.0f} margem {a-b:.1f}")
