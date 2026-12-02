import json,re
exec(open("gl.py").read())
K=json.load(open("keep_raw.json")); FPS=30
K=[[round(a*FPS)/FPS,round(b*FPS)/FPS] for a,b in K]; K=[k for k in K if k[1]-k[0]>=.1]
OFF=[];o=0
for a,b in K: OFF.append(o); o+=b-a
TOT=o
def mt(t):
    for (a,b),f in zip(K,OFF):
        if t<a: return f
        if t<=b: return f+t-a
    return TOT
def inside(s,e):
    d=max(e-s,.04); return sum(max(0,min(e,b)-max(s,a)) for a,b in K)/d
OW=[]
for s,e,w in W:
    if inside(s,e)<.45 or (e-s<.03 and inside(s-.1,e+.1)<.5): continue
    OW.append([mt(s),mt(e),w])
TX=" ".join(w for _,_,w in OW)
MAP=[(["IT,","DLP"],"yt-dlp"),(["Pixar","B,"],"Pixabay,"),(["Closer","Use"],"Browser Use"),(["5",".5."],"5.5."),(["5",".5,"],"5.5,"),(["5",".5"],"5.5"),(["5",".2,"],"5.2,"),(["Eleven","Labs,"],"ElevenLabs,"),(["Claudê,","no"],"Claude,|no"),(["pré","-moldada"],"pré-moldada")]
ONE={"Cloud":"Claude","cloud":"Claude","Claudê":"Claude","FrontDesign":"Frontend Design","GalleryDL,":"gallery-dl,","GalleryDL":"gallery-dl","Ipexels,":"Pexels,","Sedanse,":"Seedance,","Highfield":"Higgsfield","tem":"tem"}
R=[];i=0
while i<len(OW):
    for seq,rep in MAP:
        if [x[2] for x in OW[i:i+len(seq)]]==seq: R.append([OW[i][0],OW[i+len(seq)-1][1],rep.split("|")[0]]); i+=len(seq); break
    else: R.append([OW[i][0],OW[i][1],ONE.get(OW[i][2],OW[i][2])]); i+=1
OW=R
import unicodedata
def patch(old,new):
    """troca uma sequência de palavras (texto) por outra, repartindo o tempo."""
    o,n=old.split(),new.split(); L=[w for _,_,w in OW]
    for i in range(len(L)-len(o)+1):
        if L[i:i+len(o)]==o:
            t0,t1=OW[i][0],OW[i+len(o)-1][1]; tot=sum(len(x)+1 for x in n); c=t0; N=[]
            for x in n: d=(t1-t0)*(len(x)+1)/tot; N.append([c,c+d,x]); c+=d
            OW[i:i+len(o)]=N; return
    print("NAO ACHEI:",old)
patch("seu próprio Cloud,","seu próprio Claude,"); patch("sonoros, graphics, motion efeitos visuais,","sonoros, motion graphics, efeitos visuais,"); patch("referências entenda a","referências e entenda a"); patch("modele demonstração que","modele uma demonstração que"); patch("Depois ele você","Depois você"); patch("depois de a gente","depois a gente"); patch("arquivo todas as","arquivo com todas as"); patch("trazer ambientação muito","trazer uma ambientação muito"); patch("muito você renderizar","muito você a renderizar"); patch("cada uma desses vídeos,","cada um desses vídeos,"); patch("esses skills, para","essas skills, para"); patch("Depois você você vai","Depois você vai") if "você você" in " ".join(w for _,_,w in OW) else None
patch("interessante treinei o","interessante. Eu treinei o"); patch("você tem interesse","você tenha interesse"); patch("você tem um banco","você tenha um banco"); patch("edição importante também","edição, é importante também"); patch("perca tempo vim e ajustar.","perca tempo: vá ajustar."); patch("modelo, o Opus 5.5. na","modelo: o Opus 5.5. Na"); patch("5.5. no alto.","5.5 no alto."); patch("pasta e, vai instalar","pasta e vai instalar")
if __name__=="__main__":
    json.dump({"words":OW,"keep":K,"total":TOT},open("out_words.json","w",encoding="utf-8"),ensure_ascii=False); print(len(OW),TOT,len(K)); l=[];t=OW[0][0]
    for s,e,w in OW:
        if len(l)>=13: print(f"[{t:.2f}] "+" ".join(l)); l=[];t=s
        l.append(w)
    print(f"[{t:.2f}] "+" ".join(l))
