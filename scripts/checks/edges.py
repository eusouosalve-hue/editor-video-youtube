exec(open("breath.py",encoding="utf-8").read().split("m,sr=rd")[0])
v,sr=rd("voice_norm.wav"); p=json.load(open("plan.json",encoding="utf-8")); K=json.load(open("keep_raw.json")); FPS=30
PA=sorted([[round(a[0]*FPS)/FPS,round(a[1]*FPS)/FPS] for a in p["pauses"]])
def mt(t):
    o=0
    for a,b in K:
        if t>=b: o+=b-a
        elif t>a: o+=t-a
    return o+sum(s for q,s in PA if q<t)
db=lambda x:10*np.log10((x*x).mean()+1e-12)
for q,s in PA:
    o=mt(q); seg=lambda a,b: db(v[int(max(0,a)*sr):int(b*sr)])
    print(f"{q:7.2f} {int(o//60)}:{o%60:05.2f} {s:.1f} antes200 {seg(o-.25,o-.06):4.0f} antes60 {seg(o-.06,o):4.0f} | dentro {seg(o+.1,o+s-.1):4.0f} | depois60 {seg(o+s,o+s+.06):4.0f} depois200 {seg(o+s+.06,o+s+.25):4.0f}")
