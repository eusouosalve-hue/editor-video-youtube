import json,wave,numpy as np
from faster_whisper import WhisperModel
w=wave.open("audio16k.wav"); x=np.frombuffer(w.readframes(w.getnframes()),np.int16).astype(np.float32)/32768; K=json.load(open("keep_raw.json")); fd=np.linspace(0,1,160,dtype=np.float32); o=[]
for a,b in K:
    s=x[int(a*16000):int(b*16000)].copy(); s[:160]*=fd; s[-160:]*=fd[::-1]; o.append(s)
y=np.concatenate(o); wv=wave.open("cut16k.wav","wb"); wv.setparams((1,2,16000,0,"NONE","")); wv.writeframes((y*32767).astype(np.int16).tobytes()); wv.close()
m=WhisperModel("medium",device="cpu",compute_type="int8",cpu_threads=10); s,_=m.transcribe(y,language="pt",beam_size=3,initial_prompt="Vídeo sobre Claude Code e skills: Remotion, FFmpeg, Browser Use, Video Use, Frontend Design, Taste Skill, yt-dlp, gallery-dl, Artlist, Seedance, Higgsfield, ElevenLabs, Opus 5.5, Fable 5.2.")
for q in s: print(f"[{q.start:.1f}] {q.text}",flush=True)
