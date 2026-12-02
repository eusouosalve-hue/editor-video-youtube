import cv2,numpy as np,subprocess,json,os
cfg=json.load(open(os.path.expandvars(r"%LOCALAPPDATA%\yt-video-editor\config.json"),encoding="utf-8")); FF=cfg["ffmpeg"]; w,h=640,360
det=cv2.FaceDetectorYN.create(os.path.join(cfg["assets"],"face_detection_yunet_2023mar.onnx"),"",(w,h),.6); p=subprocess.Popen([FF,"-nostdin","-v","error","-i","source_normalized.mov","-vf",f"scale={w}:{h},format=bgr24","-f","rawvideo","-"],stdout=subprocess.PIPE,bufsize=w*h*12); R=[]
while True:
    b=p.stdout.read(w*h*3)
    if len(b)<w*h*3: break
    _,f=det.detect(np.frombuffer(b,np.uint8).reshape(h,w,3))
    if f is None: R.append([np.nan]*6); continue
    f=max(f,key=lambda q:q[2]*q[3])*3.0; R.append([f[0]+f[2]/2,f[1]+f[3],(f[4]+f[6])/2,(f[5]+f[7])/2,(f[10]+f[12])/2,(f[11]+f[13])/2])   # centro x, base (queixo), olhos, boca
R=np.array(R,np.float32); np.save("track.npy",R); print(R.shape,"sem rosto:",int(np.isnan(R[:,0]).sum())); print(np.nanpercentile(R,[2,50,98],axis=0).round())
