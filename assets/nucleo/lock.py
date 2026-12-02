import cv2,numpy as np,subprocess,json,os
from scipy.ndimage import gaussian_filter1d as G
cfg=json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"),encoding="utf-8")); FF=cfg["ffmpeg"]; W,H=1920,1080
T=np.load("track.npy"); n=len(T); cx=(T[:,4]+T[:,0])/2; cy=T[:,1]; d=T[:,1]-T[:,3]                      # queixo e distância olhos-queixo
med=lambda a:np.array([np.median(a[max(0,i-4):i+5]) for i in range(n)]); cx,cy,d=G(med(cx),7),G(med(cy),7),G(med(d),45)
S=np.clip(1.16*np.median(d)/d,1.10,1.24); CX,CY=960,752
json.dump({"anchor":[960,872],"chin":[CX,CY]},open("anchor.json","w"))
rd=subprocess.Popen([FF,"-nostdin","-v","error","-i","source_normalized.mov","-vf","scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=gbrp10le,lut3d=file='look.cube':interp=tetrahedral,hqdn3d=1.5:1.5:5:5,format=rgb24","-f","rawvideo","-"],stdout=subprocess.PIPE,bufsize=W*H*6)
wr=subprocess.Popen([FF,"-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","1920x1080","-r","30","-i","-","-i","source_normalized.mov","-map","0:v","-map","1:a","-c:a","copy","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,unsharp=5:5:0.45:5:5:0","-c:v","libx264","-preset","veryfast","-crf","14","-g","30","-x264-params","aq-mode=3","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","source_locked.mov"],stdin=subprocess.PIPE)
for i in range(n):
    b=rd.stdout.read(W*H*3)
    if len(b)<W*H*3: break
    s=S[i]; M=np.float32([[s,0,CX-cx[i]*s],[0,s,CY-cy[i]*s]]); wr.stdin.write(cv2.warpAffine(np.frombuffer(b,np.uint8).reshape(H,W,3),M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT).tobytes())
    if i%1500==0: print(i,n,flush=True)
wr.stdin.close(); wr.wait(); print("ok")
