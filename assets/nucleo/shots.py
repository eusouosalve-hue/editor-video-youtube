import subprocess,os,tempfile
E=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"; import tempfile; B=tempfile.gettempdir()
L={"remotion":"https://github.com/remotion-dev/skills","ffmpeg":"https://ffmpeg.org/","browser-use":"https://github.com/browser-use/browser-use","video-use":"https://github.com/browser-use/video-use","frontend":"https://github.com/anthropics/skills/tree/main/skills/frontend-design","taste":"https://github.com/Leonxlnx/taste-skill","gallery-dl":"https://github.com/mikf/gallery-dl","claude":"https://claude.com/download","pexels":"https://www.pexels.com/videos/","pixabay":"https://pixabay.com/music/","artlist":"https://artlist.io/","higgsfield":"https://higgsfield.ai/","eleven":"https://elevenlabs.io/"}
for n,u in L.items():
    o=os.path.abspath(f"web/{n}.png")
    try: subprocess.run([E,"--headless=new","--disable-gpu","--no-first-run","--user-data-dir="+os.path.join(B,"ep_"+n),"--hide-scrollbars","--force-device-scale-factor=1.5","--window-size=1280,1700","--blink-settings=preferredColorScheme=0","--virtual-time-budget=9000",f"--screenshot={o}",u],timeout=60,capture_output=True)
    except subprocess.TimeoutExpired: print("timeout",n)
    print(n,os.path.exists(o) and os.path.getsize(o))
