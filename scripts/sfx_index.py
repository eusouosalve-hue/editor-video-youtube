r"""Índice da biblioteca de SFX: mede cada arquivo, ouve o conteúdo com a YAMNet e diz para que ele serve.

uso: & $PY sfx_index.py --lib "<pasta>" [--lib ...] [--rebuild]      -> $assets\sfx_library.json (incremental)
     & $PY sfx_index.py --report                                     -> resumo por papel e por problema
Campos por arquivo: papel (ambience, whoosh, hit, riser, glitch, foley, voice_like...), tags em português, duração útil, início real
(sem silêncio), pico, ataque, corpo, brilho, grave/médio/agudo %, loudness do golpe, estabilidade (dá loop?), fala e música detectadas,
eventos internos (arquivo com vários golpes vira vários recortes), melhor janela de ambiente, duplicatas e motivos de veto.
"""
import argparse, glob, hashlib, json, os, re, subprocess, sys, unicodedata, zipfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
C = cfg(); FF = C["ffmpeg"]; A = C["assets"]; OUT = os.path.join(A, "sfx_library.json"); SR = 44100; MAXS = 150

# palavra no nome/pasta -> tags (o que se vê/sente quando esse som cabe)
NAME = {"traffic": "trânsito rua cidade carro", "street": "rua cidade", "city": "cidade urbano", "urban": "cidade urbano rua", "new york": "cidade metrópole", "rooftop": "cidade alto terraço", "subway": "metrô estação trem", "tunnel": "túnel eco subterrâneo",
 "construction": "obra construção máquina", "market": "mercado feira multidão", "siren": "sirene polícia emergência", "police": "polícia sirene", "airport": "aeroporto avião viagem", "airplane": "avião aeroporto viagem", "office": "escritório trabalho conversa", "coffee shop": "café cafeteria conversa", "coffee": "café", "restaurant": "restaurante multidão conversa",
 "kitchen": "cozinha casa", "house night": "casa noite interior", "room": "sala interior silêncio quarto", "storage": "depósito galpão interior", "night": "noite", "cricket": "grilo noite natureza", "forest": "floresta mata natureza", "bird": "pássaro natureza manhã", "park": "parque natureza cidade", "playground": "parquinho criança", "festival": "festival show multidão plateia",
 "crowd": "multidão plateia", "ocean": "mar praia onda", "beach": "praia mar onda", "wave": "mar onda", "lake": "lago água", "river": "rio água natureza", "stream": "riacho água", "waterfall": "cachoeira água", "fountain": "fonte água praça", "water": "água", "underwater": "submerso água fundo abafado", "splash": "água respingo mergulho", "shower": "chuveiro banho água", "pour": "despejar líquido copo", "boil": "ferver bolha",
 "drip": "gota água goteira", "pool": "piscina água", "boat": "barco água", "champagne": "brinde champanhe comemoração", "wine": "vinho taça", "whiskey": "bebida copo", "spray": "spray", "rain": "chuva tempestade", "thunder": "trovão tempestade chuva", "wind": "vento", "scary": "medo tensão terror suspense", "dark": "tensão sombrio suspense", "battle": "guerra batalha tiro", "gunfire": "tiro guerra", "bullet": "bala cápsula tiro",
 "dogs barking": "cachorro vizinhança", "wolf": "lobo noite", "bear": "urso fera", "cat": "gato", "cow": "vaca fazenda", "dog": "cachorro", "goat": "cabra fazenda", "horse": "cavalo", "leopard": "fera onça", "lion": "leão fera", "monkey": "macaco", "whale": "baleia mar", "sheep": "ovelha fazenda", "snake": "cobra perigo", "tiger": "tigre fera", "pigeon": "pombo asas voo",
 "analog": "analógico vhs retrô", "static": "chiado estática tv", "tape": "fita vhs retrô", "camcorder": "filmadora vhs retrô memória", "film burn": "película queima transição memória", "vhs": "vhs retrô", "camera": "câmera foto clique", "paper": "papel carta nota dinheiro documento", "plastic": "plástico embalagem", "crunchy": "papel amassado", "zipup": "zíper", "lighter": "isqueiro fogo fumaça", "fire": "fogo chama", "firework": "fogos comemoração", "heartbeat": "coração tensão medo", "door": "porta", "lock": "fechadura trancar cadeado bloqueio", "slam": "batida porta", "squeak": "rangido",
 "sword": "espada luta corte", "slice": "corte lâmina", "electric": "elétrico energia choque", "electricity": "elétrico choque energia", "zap": "choque elétrico", "plasma": "energia futurista", "magic": "magia mágico", "shine": "brilho", "transformation": "transformação mudança revelação", "glitch": "glitch falha digital erro", "swipe": "deslize transição", "whoosh": "passagem movimento", "woosh": "passagem movimento", "swoosh": "passagem movimento", "haz air": "ar passagem", "fly by": "passagem rápida", "gust": "rajada vento", "howling": "uivo vento", "low": "grave", "deep": "grave profundo", "spinning": "giro rotação",
 "impact": "impacto golpe", "hit": "impacto golpe", "bass": "grave golpe", "riser": "subida tensão expectativa", "build": "subida expectativa", "rise": "subida tensão", "car pass": "carro passagem rua", "wheelie": "moto rua", "bike": "moto rua", "organic": "orgânico textura", "boom": "estrondo impacto grave", "clock": "relógio tempo prazo", "tick": "relógio tempo", "cloth": "tecido roupa movimento", "snow": "neve frio vento", "horror": "terror medo suspense", "leaves": "folhas vento natureza", "shatter": "quebrar vidro", "glass": "vidro quebrar", "explosion": "explosão", "braam": "revelação cinema grave", "downer": "queda derrota grave", "pulse": "pulso tensão", "slam": "batida impacto", "punch": "soco luta", "fight": "luta soco", "bone": "osso quebrar", "gun": "arma tiro", "glock": "arma tiro", "cock": "arma engatilhar", "sci": "futurista tecnologia", "data": "dados tecnologia computador", "hud": "interface tecnologia", "ui": "interface clique", "click": "clique interface", "typing": "digitação teclado texto", "keyboard": "teclado digitação", "mouse": "mouse clique computador", "cash": "dinheiro caixa venda", "slot": "dinheiro jackpot sorte", "gear": "engrenagem máquina", "ratchet": "catraca máquina", "radio": "rádio comunicação", "pop": "aparecer interface", "applause": "aplauso plateia vitória", "clapping": "aplauso plateia", "cheering": "torcida comemoração", "crowd boo": "vaia plateia derrota", "train": "trem", "helicopter": "helicóptero", "motorcycle": "moto rua", "porsche": "carro motor velocidade", "skid": "carro freada derrapagem", "jet ski": "mar velocidade", "seagull": "praia mar gaivota", "crow": "corvo sombrio", "bubble": "bolha água", "pages": "página livro papel", "chain": "corrente metal preso", "breath": "respiração corrida cansaço", "collapse": "desabamento queda destruição", "soccer": "futebol torcida estádio", "ding": "acerto notificação", "ringtone": "celular telefone", "phone": "celular telefone", "rewind": "rebobinar voltar passado", "record": "vinil parar", "flashback": "memória passado", "drum roll": "suspense rufar", "fail": "erro falha derrota", "scream": "grito", "level up": "vitória progresso videogame", "erased": "apagar dados", "loading": "carregando dados", "shutter": "câmera foto clique", "paparazzi": "câmera fama multidão", "alien": "alienígena futurista", "curse": "maldição tensão", "siren (distant)": "sirene distante polícia cidade"}
# rótulos da YAMNet que viram tag (o que o modelo realmente "ouve")
YAM = {"Rain": "chuva", "Thunder": "trovão", "Wind": "vento", "Ocean": "mar", "Waves, surf": "onda mar", "Stream": "água rio", "Waterfall": "cachoeira", "Water": "água", "Vehicle": "carro", "Car passing by": "carro passagem", "Traffic noise, roadway noise": "trânsito", "Motorcycle": "moto", "Siren": "sirene", "Police car (siren)": "polícia", "Emergency vehicle": "emergência", "Crowd": "multidão", "Cheering": "torcida comemoração", "Applause": "aplauso", "Hubbub, speech noise, speech babble": "conversa multidão", "Chatter": "conversa",
 "Bird": "pássaro", "Cricket": "grilo", "Insect": "inseto", "Dog": "cachorro", "Horse": "cavalo", "Gunshot, gunfire": "tiro", "Explosion": "explosão", "Fireworks": "fogos", "Boom": "estrondo", "Door": "porta", "Slam": "batida", "Typing": "digitação", "Computer keyboard": "teclado", "Camera": "câmera", "Single-lens reflex camera": "câmera", "Clock": "relógio", "Tick-tock": "relógio", "Heart sounds, heartbeat": "coração", "Fire": "fogo", "Crackle": "estalo fogo", "Glass": "vidro", "Coin (dropping)": "moeda", "Cash register": "caixa dinheiro", "Subway, metro, underground": "metrô", "Train": "trem", "Aircraft": "avião", "Airplane": "avião", "Bus": "ônibus", "Static": "estática", "White noise": "ruído", "Radio": "rádio", "Echo": "eco", "Inside, small room": "interior", "Inside, public space": "interior público", "Outside, urban or manmade": "cidade", "Outside, rural or natural": "natureza", "Whoosh, swoosh, swish": "passagem", "Electricity": "elétrico", "Video game sound": "videogame"}
FOLDER = {"atmos": "ambience", "analog sounds": "texture", "animals": "foley", "build up": "riser", "riser": "riser", "doors": "foley", "film burn": "transition", "glitches": "glitch", "swipe glitch": "glitch", "hits": "hit", "impacts": "hit", "magic": "magic", "transformation": "magic", "organic": "texture", "paper": "foley", "camera": "foley", "street car": "foley", "whooshes": "whoosh", "random": "foley", "something more": "foley",
          "booms": "hit", "buildups": "riser", "clock": "foley", "cloth": "foley", "electric": "texture", "enviroment": "ambience", "fight": "foley", "fire": "foley", "guns": "foley", "heartbeat": "foley", "sci-fi": "ui", "sword": "foley", "mechanical sfx": "ui",
          "memes": "meme", "mix": "meme", "video games": "game", "wooshes, risers, and hits": ""}
SKIP = re.compile(r"anime voice pack|_duplicados", re.I)   # vozes de personagens: nunca entram na escolha automática
RISK = re.compile(r"dragon ball|anime|waaahooo|shiivastuff|finessem|y2mate|epidemic|\\bES_|spongebob|minecr|pokemon|creeper|nether|eshop|apple pay|villager|naruto|lightsaber|sharingan|bye bye mog|hes bac|cant stop|lonely|vine boom|enen-no|jaegar|getmp3|ezmp3|onlymp3|MP3_160K|youtube", re.I)   # provável trecho de obra/pack de terceiros

def norm(s): return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode()
def decode(p, sr, ch=1, t=MAXS):
    r = subprocess.run([FF, "-nostdin", "-v", "error", "-i", p, "-t", str(t), "-vn", "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.float32).reshape(-1, ch)
_it = None
def yam(x16):
    global _it
    if _it is None:
        from ai_edge_litert.interpreter import Interpreter
        m = os.path.join(A, "yamnet.tflite"); _it = Interpreter(m, num_threads=2); _it.allocate_tensors(); yam.L = zipfile.ZipFile(m).read("yamnet_label_list.txt").decode().splitlines()[:521]
    W = 15600; x = np.pad(x16, (0, max(0, W - len(x16)))); hop = W if len(x) < 16000 * 40 else 16000 * 2; R = []
    for p in range(0, len(x) - W + 1, hop):
        _it.set_tensor(_it.get_input_details()[0]["index"], x[p:p + W].astype(np.float32)); _it.invoke(); R.append(_it.get_tensor(_it.get_output_details()[0]["index"])[0].copy())
    return np.array(R), hop / 16000
def kweight(x, sr):   # aproximação da ponderação K: corta < 60 Hz e realça acima de 1,7 kHz
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / sr); g = (f ** 2 / (f ** 2 + 60 ** 2)) * (1 + .58 * (f ** 2 / (f ** 2 + 1700 ** 2))); return np.fft.irfft(X * g, len(x)).astype(np.float32)

def tags_of(rel, role, top, dur):
    """Tags do nome + do que a rede ouviu. A rede só opina em ambiente e foley: ela chama whoosh de 'carro' e golpe de 'tiro'."""
    name = re.sub(r"[_\-\.\/]+", " ", norm(rel)); name = re.sub(r"([a-z])(\d)", r" ", name); T = set()
    for k_, v in NAME.items():
        if re.search(r"(?<![a-z])" + re.escape(k_) + (r"(?:s|es|ing|ed)?(?![a-z])" if len(k_) <= 5 else ""), name): T.update(v.split())
    if role in ("ambience", "foley"):
        for lb, v in top:
            if lb in YAM and v > (.15 if dur > 8 else .3): T.update(YAM[lb].split())
    return sorted(T)

def analyze(p, root):
    st = decode(p, SR, 2)
    if len(st) < 400: return None
    x = st.mean(1); side = (st[:, 0] - st[:, 1]) / 2; dur = len(x) / SR; h = 441; n = len(x) // h
    e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9; pk = int(np.convolve(e, np.ones(3) / 3, "same").argmax()); peak = e[pk]; on = int(np.argmax(e > peak * .04)); off = n - int(np.argmax(e[::-1] > peak * .02))
    body = float((e > peak * .25).sum() * h / SR); att = (pk - int(np.argmax(e > peak * .1))) * h / SR * 1000
    N, H = 2048, 1024 if dur > 20 else 512; idx = np.arange(0, max(1, len(x) - N), H)
    if len(idx) > 4000: idx = idx[:: len(idx) // 4000 + 1]
    fq = np.fft.rfftfreq(N, 1 / SR); win = np.hanning(N); pw = np.zeros(len(fq)); 
    for i in idx:
        S = np.abs(np.fft.rfft(np.pad(x[i:i + N], (0, max(0, N - len(x[i:i + N])))) * win)); pw += S ** 2
    pw += 1e-12; tot = pw.sum(); band = lambda a, b: float(pw[(fq >= a) & (fq < b)].sum() / tot * 100); cen = float((fq * pw).sum() / tot)
    k = kweight(x[:SR * 60], SR); m = max(1, int(.4 * SR)); cs = np.cumsum(np.r_[0.0, k.astype(np.float64) ** 2]); kk = ((cs[m:] - cs[:-m]) / m)[::441] if len(k) > m else np.array([(k ** 2).mean()]); loud = float(10 * np.log10(kk.max() + 1e-9)); loud_med = float(10 * np.log10(np.median(kk) + 1e-9))
    b = int(.5 * SR); q = len(x) // b; bl = 10 * np.log10((x[:q * b].reshape(q, b) ** 2).mean(1) + 1e-9) if q >= 4 else np.array([0.]); core = bl[2:-2] if len(bl) > 12 else bl; stat = float(np.std(core))
    # eventos: ilhas de energia separadas por >= 0,18 s de quase silêncio
    ev = []; act = e > peak * .06; i = 0
    while i < n:
        if act[i]:
            j = i; gap = 0
            while j < n and gap < 18: gap = 0 if act[j] else gap + 1; j += 1
            j -= gap
            if (j - i) * h / SR > .04 and e[i:j].max() > peak * .18: ev.append([round(i * h / SR, 3), round(j * h / SR, 3), round(float(20 * np.log10(e[i:j].max() / peak)), 1)])
            i = j + gap
        else: i += 1
    x16 = decode(p, 16000)[:, 0]; Y, hop = yam(x16); L = yam.L; mean = Y.mean(0); mx = Y.max(0); sc = mean if dur > 8 else mx; top = [(L[i], round(float(sc[i]), 2)) for i in sc.argsort()[::-1][:6] if sc[i] > .08]
    sp = [L.index(v) for v in ("Speech", "Conversation", "Narration, monologue", "Shout", "Yell", "Singing")]; spw = Y[:, sp].max(1); speech = float(spw.mean()); mus = float(mean[L.index("Music")])
    # melhor janela de ambiente: 12 a 24 s estáveis, com menos fala e menos picos
    best = None
    if dur >= 10:
        wl = min(24, max(8, int(dur - 2))); cand = []
        for s in np.arange(1.0, max(1.1, dur - wl - 1), 2.0):
            seg = bl[int(s * 2):int((s + wl) * 2)]; ys = spw[int(s / hop):int((s + wl) / hop) + 1]
            if len(seg) > 6: cand.append((float(np.std(seg)) + 1.2 * float(seg.max() - np.median(seg)) * .5 + 10 * float(ys.mean() if len(ys) else 0), float(s)))
        if cand: best = [round(min(cand)[1], 1), wl]
    rel = os.path.relpath(p, root); folder = norm(rel.split(os.sep)[0]) if os.sep in rel else ""; name = re.sub(r"[_\-\.]+", " ", norm(rel.replace(os.sep, " ")))
    role = FOLDER.get(folder, ""); fn = norm(os.path.basename(p))
    if folder in ("sci-fi", "electric") and re.search("impact|slam", fn): role = "hit"
    if folder == "wooshes, risers, and hits" or not role:
        role = "whoosh" if re.search("whoosh|woosh|swoosh|swish|sling|transition", fn) else "riser" if "riser" in fn else "hit" if re.search("hit|impact|boom|bass|thud|burst", fn) else "foley"
    if role == "ambience" and dur < 8: role = "foley"
    if role == "foley" and dur >= 20 and stat < 6: role = "ambience"
    tags = set(tags_of(rel, role, top, dur)); rise = pk * h / SR / max(.1, off * h / SR); flags = []
    if role == "riser" and rise < .35: flags.append("pico no começo: use como golpe, não como subida")
    if role in ("whoosh", "hit", "foley", "glitch", "transition", "magic", "riser") and (cen > 3000 or band(6000, 22050) > 20): flags.append("brilhante")
    if role == "ambience" and (cen > 4200 or band(6000, 22050) > 35): flags.append("ambiente agudo: passe-baixa")
    if speech > .35: flags.append("fala/canto perceptível")
    if role == "ambience" and stat > 5.5: flags.append("ambiente irregular: use só a melhor janela")
    if mus > .3 and role not in ("riser", "magic", "hit", "whoosh", "transition"): flags.append("parece música")
    if RISK.search(rel): flags.append("origem incerta (obra de terceiros)")
    if len(ev) >= 4 and role in ("whoosh", "hit", "riser") and dur > 6: flags.append("compilação: use um recorte")
    if 20 * np.log10(peak) < -42: flags.append("muito baixo")
    if float(np.mean(np.abs(st) > .995)) > .02: flags.append("estourado")
    fp = np.concatenate([np.interp(np.linspace(0, n - 1, 32), np.arange(n), e / peak), np.log10(np.array([pw[(fq >= a) & (fq < a * 1.6)].sum() + 1e-9 for a in 60 * 1.6 ** np.arange(12)]) / tot + 1e-6)])
    return dict(path=p, rel=rel, role=role, tags=sorted(tags), heard=top, dur=round(dur, 2), on=round(on * h / SR, 3), off=round(off * h / SR, 2), peak=round(pk * h / SR, 3), attack_ms=int(att), body=round(body, 2), rise=round(rise, 2),
                centroid=int(cen), low=round(band(0, 150), 1), mid=round(band(1000, 4000), 1), high=round(band(6000, 22050), 1), loud=round(loud, 1), loud_med=round(loud_med, 1), stat=round(stat, 1), width=round(float(10 * np.log10((side ** 2).mean() / ((x ** 2).mean() + 1e-12) + 1e-9)), 1),
                speech=round(speech, 2), music=round(mus, 2), events=ev[:24], loop=best, flags=flags, fp=[round(float(v), 3) for v in fp], size=os.path.getsize(p), mtime=int(os.path.getmtime(p)))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lib", action="append", default=[]); ap.add_argument("--rebuild", action="store_true"); ap.add_argument("--report", action="store_true"); a = ap.parse_args()
    D = {"libs": [], "items": []} if a.rebuild or not os.path.exists(OUT) else json.load(open(OUT, encoding="utf-8")); old = {i["path"]: i for i in D["items"]}
    if a.lib:
        items = [i for i in D["items"] if not any(i["path"].startswith(os.path.abspath(l)) for l in a.lib)]; new = 0
        for l in a.lib:
            l = os.path.abspath(l); D["libs"] = sorted(set(D["libs"]) | {l}); fs = [f for f in glob.glob(os.path.join(glob.escape(l), "**", "*"), recursive=True) if f.lower().endswith((".mp3", ".wav", ".ogg", ".m4a", ".flac", ".mp4")) and not SKIP.search(f)]
            for q, f in enumerate(sorted(fs)):
                o = old.get(f)
                if o and o["size"] == os.path.getsize(f) and o["mtime"] == int(os.path.getmtime(f)): items.append(o); continue
                try: r = analyze(f, l)
                except Exception as ex: print("falhou", f, ex); continue
                if r: items.append(r); new += 1
                if new % 40 == 0: print(f"{q + 1}/{len(fs)}", flush=True)
        X = np.array([i["fp"] for i in items]) if items else np.zeros((0, 44)); seen = []
        for k, it in enumerate(items):
            it.pop("dup", None); d = next((j for j in seen if abs(items[j]["dur"] - it["dur"]) < .06 and np.abs(X[j] - X[k]).mean() < .02), None)
            if d is not None: it["dup"] = items[d]["rel"]
            else: seen.append(k)
        D["items"] = items; json.dump(D, open(OUT, "w", encoding="utf-8"), ensure_ascii=False); print(f"{len(items)} sons no índice ({new} medidos agora) -> {OUT}")
    I = D["items"]; from collections import Counter
    if I:
        for i in I: i["tags"] = tags_of(i["rel"], i["role"], i["heard"], i["dur"])
        json.dump(D, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("por papel:", dict(Counter(i["role"] for i in I))); print("problemas:", dict(Counter(f for i in I for f in i["flags"]))); print("duplicados:", sum("dup" in i for i in I), "| limpos:", sum(not i["flags"] and "dup" not in i for i in I))
    print("tags:", ", ".join(f"{t}×{n}" for t, n in Counter(t for i in I for t in i["tags"]).most_common(60)))
if __name__ == "__main__": main()
