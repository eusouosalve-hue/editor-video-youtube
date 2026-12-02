import subprocess,json,os,numpy as np
exec(open("outw.py",encoding="utf-8").read().split("OW=[]")[0])
cfg=json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"),encoding="utf-8")); FF=cfg["ffmpeg"]
def cutv(src,out,maxf=None):
    kf=set(); [kf.update(range(round(a*30),round(b*30))) for a,b in K]; last=max(kf); S=1920*1080*3//2
    rd=subprocess.Popen([FF,"-nostdin","-v","error","-i",src,"-an","-f","rawvideo","-pix_fmt","yuv420p","-"],stdout=subprocess.PIPE,bufsize=S)
    wr=subprocess.Popen([FF,"-v","error","-y","-f","rawvideo","-pix_fmt","yuv420p","-s","1920x1080","-r","30","-color_range","tv","-colorspace","bt709","-i","-","-c:v","libx264","-preset","veryfast","-crf","15","-g","15","-x264-params","aq-mode=3","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709",out],stdin=subprocess.PIPE); n=k=0
    while n<=last and (maxf is None or k<maxf):
        b=rd.stdout.read(S)
        if len(b)<S: break
        if n in kf: wr.stdin.write(b); k+=1
        n+=1
    rd.kill(); wr.stdin.close(); wr.wait(); print(out,k,flush=True)
cutv("source_locked.mov","base.mp4"); cutv("source_normalized.mov","raw_hook.mp4",300)
# voz
D=os.path.join(os.path.dirname(cfg["assets"]),"bin","deep-filter.exe"); subprocess.run([FF,"-nostdin","-v","error","-y","-i","source_normalized.mov","-vn","-ac","1","-ar","48000","voice_raw48.wav"],check=True); os.makedirs("_df",exist_ok=True)
print(subprocess.run([D,"-D","-a","24","-o","_df","voice_raw48.wav"],capture_output=True,text=True).stderr[-200:]); x=np.frombuffer(subprocess.run([FF,"-v","error","-i","_df/voice_raw48.wav","-f","f32le","-ac","1","-ar","48000","-"],capture_output=True).stdout,np.float32)
n=round(sum(b-a for a,b in K)*48000); out=np.zeros(n+9600,np.float32); xf=int(.012*48000); p=0
for a,b in K:
    i,j=int(a*48000),int(b*48000); L=round((b-a)*48000); s=x[max(0,i-xf):j+xf].copy(); pre=i-max(0,i-xf); w=np.ones(len(s),np.float32); r=np.sin(np.linspace(0,np.pi/2,2*xf)); w[:2*xf]=r if pre else w[:2*xf]; w[-2*xf:]*=r[::-1]; s*=w; q=max(0,p-pre); m=min(len(s),len(out)-q); out[q:q+m]+=s[:m]; p+=L
out[:n].astype(np.float32).tofile("voice_cut.f32"); subprocess.run([FF,"-v","error","-y","-f","f32le","-ar","48000","-ac","1","-i","voice_cut.f32","-c:a","pcm_s16le","voice_cut.wav"],check=True); print(n/48000)
