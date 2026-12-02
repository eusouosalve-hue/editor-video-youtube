import subprocess,sys,glob,os,cv2,numpy as np,shutil
ch,ts,out=sys.argv[1],sys.argv[2],sys.argv[3]; d=f"hf/c{int(ch):02d}"; shutil.rmtree(d+"/.hyperframes/artifacts/snapshots",ignore_errors=True)
r=subprocess.run(f'hyperframes snapshot "--at={ts}" --no-end',shell=True,cwd=d,capture_output=True,text=True,encoding="utf-8",errors="ignore")
f=sorted(glob.glob(d+"/.hyperframes/artifacts/snapshots/*/frame-*.png"))
if not f: print(r.stdout[-800:],r.stderr[-800:])
ims=[]
for p in f:
    im=cv2.resize(cv2.imread(p),(640,360),interpolation=cv2.INTER_AREA); cv2.putText(im,os.path.basename(p)[12:-4],(6,20),0,.55,(0,255,255),2); ims.append(im)
while len(ims)%3: ims.append(np.zeros_like(ims[0]))
cv2.imwrite(out,np.vstack([np.hstack(ims[i:i+3]) for i in range(0,len(ims),3)]),[1,88]); print(len(f),"quadros", [l for l in r.stdout.splitlines() if "rror" in l][:5])
