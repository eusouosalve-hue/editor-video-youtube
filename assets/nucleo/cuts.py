import json,wave,numpy as np
exec(open("gl.py").read())
DROP=[(0.0,1.55),(10.0,10.66),(38.3,39.78),(48.75,49.44),(62.95,64.18),(95.10,96.50),(160.5,161.2),(167.95,172.95),(177.75,178.32),(180.70,181.55),(182.85,188.0),(191.27,198.1),(209.0,210.52),(255.22,256.66),(260.8,261.22),(264.1,266.74),(270.48,271.50),(273.6,277.32),(286.6,287.44),(292.05,294.02),(308.45,309.8),(314.3,321.34),(332.7,341.94),(364.4,368.0),(383.0,383.50),(396.4,402.58),(408.9,411.38),(418.72,419.50),(426.98,429.28),(442.7,452.06),(485.1,491.48),(500.5,501.53),(519.6,519.70),(526.15,533.85),(534.78,534.94),(535.72,536.14),(540.75,600)]
w=wave.open("audio16k.wav"); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768; X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x),1/16000); X[f<150]=0; xh=np.fft.irfft(X,n=len(x)); n=len(xh)//160; db=10*np.log10(np.convolve((xh[:n*160].reshape(n,160)**2).mean(1),np.ones(3)/3,"same")+1e-12)
def snap(t,r=.07):
    i0,i1=int(max(0,t-r)*100),int((t+r)*100); return (i0+int(np.argmin(db[i0:i1+1])))/100
D=[(0 if a==0 else snap(a),snap(b) if b<540 else b) for a,b in DROP]
K=[];p=0.0
for a,b in D:
    if a>p: K.append([p,a])
    p=b
fl,sp=np.percentile(db,12),np.percentile(db,75); TH=fl+.33*(sp-fl); q=db<TH; print("piso",fl.round(1),"fala",sp.round(1),"limiar",TH.round(1))
out=[]
for a,b in K:
    i=int(a*100); e=min(int(b*100),n-1); seg=[a,b]; j=i; cuts=[]
    while j<e:
        if q[j]:
            k=j
            while k<e and q[k]: k+=1
            if k-j>=30: cuts.append((j/100+(.10 if j>i else .0)+0.0,k/100-.10))     # pausa vira ~0,20 s
            j=k
        else: j+=1
    s=a
    for c0,c1 in cuts:
        if c1-c0<.10: continue
        if c0-s>.12: out.append([round(s,3),round(c0,3)])
        s=c1
    if b-s>.12: out.append([round(s,3),round(b,3)])
json.dump(out,open("keep_raw.json","w")); print(len(out),"segmentos, %.1f s"%sum(b-a for a,b in out), "min %.2f"%min(b-a for a,b in out))
