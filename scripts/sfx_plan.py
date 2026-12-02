r"""Rascunho de sound design a partir do plano: camas de ambiente, sons do que aparece na tela e pontuação da fala.

uso: & $PY sfx_plan.py --work $W [--foley-per-min 4] [--lu -23]   -> $W\sound.json + $W\sound_plan.md (LEIA e edite o sound.json)
Regras: 1) só soa o que se vê (ou o que a tela está dizendo); 2) ambiente entra antes da imagem e sai depois (J/L-cut);
3) planos vizinhos do mesmo lugar dividem a mesma cama; 4) poucos sons, espaçados e variados; 5) rosto falando fica limpo.
"""
import argparse, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfx_design as SD
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--foley-per-min", type=float, default=4); ap.add_argument("--lu", type=float, default=-23); a = ap.parse_args(); W = a.work
def J(f, d=None): p = os.path.join(W, f); return json.load(open(p, encoding="utf-8-sig")) if os.path.exists(p) else d
PL = J("plan.json"); TR = [w for s in J("transcript.json", []) for w in s["words"]]; KEEP = J("keep_raw.json", [[0, 1e9]]); CR = {os.path.basename(m.get("file", "")): m for m in J("media_credits.json", []) or []}
kept = lambda t: any(x - .05 <= t <= y + .05 for x, y in KEEP); minutes = max(.5, sum(min(y, 1e5) - x for x, y in KEEP) / 60)
# o que o CLIPE mostra (nome do arquivo + título) -> lugar (cama) e objeto (foley)
PLACE = [(r"crowd|concert|festival|audience|stadium|plateia|show\b", "multidão show plateia festival"), (r"restaurant|bar\b|cafe|coffee", "cafeteria restaurante conversa"), (r"office|desk|escrit", "escritório"), (r"beach|ocean|sea\b|wave|jetski|surf|praia|sunset|miami", "mar praia onda"), (r"underwater|dive", "submerso"),
         (r"rain|storm|chuva", "chuva"), (r"forest|wood|jungle|nature|mata", "floresta natureza"), (r"river|lake|waterfall", "rio água"), (r"subway|metro|train", "metrô trem"), (r"airport|plane", "aeroporto"), (r"construction|obra", "obra"), (r"market|mall|feira", "mercado"), (r"tunnel", "túnel"),
         (r"highway|traffic|race|drive|car\b|street|rp\b|police", "trânsito rua cidade"), (r"night ?city|skyline|neon|city|urban|vice|club|downtown|rooftop", "cidade urbano noite"), (r"war|battle", "guerra"), (r"horror|scary|dark room", "terror suspense"), (r"room|home|house|bedroom", "sala interior"), (r"wind|desert|mountain|snow", "vento")]
OBJ = [(r"race|highway|drive|car\b|supercar", "carro passagem", .5, -13), (r"motor|bike", "moto", .4, -13), (r"money|cash|bill|dinheiro|stacks", "papel dinheiro", .25, -14), (r"clock|hourglass|watch", "relógio tempo", .2, -17), (r"camera|photo|paparazzi", "câmera foto", .2, -12), (r"typing|keyboard|code", "digitação teclado", .2, -17), (r"door", "porta", .3, -12),
       (r"gun|shoot", "arma tiro", .3, -13), (r"fire\b|flame", "fogo", .1, -16), (r"crowd|concert", "torcida comemoração plateia", .3, -18), (r"firework", "fogos", .2, -14), (r"thunder|storm", "trovão", .6, -13), (r"helicopter", "helicóptero", .1, -16), (r"soccer|football", "futebol torcida", .2, -15)]
# o que a FALA diz (só quando há tela cobrindo ou texto na tela) -> som
SAY = [(r"^(bloque|tranc|proib|exclusiv)", "fechadura trancar", -13), (r"^(dinheiro|grana|notas?$|cedula)", "papel dinheiro", -14), (r"^(foto|print|camera|grav)", "câmera foto", -14), (r"^(erro|bug|falh|travou|crash)", "glitch falha", -14), (r"^(prazo|horas$|relog|cronometr)", "relógio tempo", -18), (r"^(polic|crime|pres[oa]$)", "sirene polícia", -19),
       (r"^(coraca|medo|tens[ao]|nervos)", "coração tensão", -14), (r"^(antig|epoca|lembr|passad|nostal|infanc)", "fita retrô memória", -19), (r"^(torcid|vitori|campe)", "torcida comemoração aplauso", -19), (r"^(escrev|digit|coment)", "digitação teclado", -18), (r"^(carro|corrida|veloc)", "carro passagem", -15), (r"^portas?$", "porta", -14), (r"^(chuva|tempestad)", "chuva trovão", -18), (r"^(soco|socos)$", "soco luta", -14), (r"^espadas?$", "espada corte", -15)]
WIN = [s for s in PL.get("scenes", []) if s["kind"] in ("broll", "text", "ui", "chapter", "keyword", "full", "split", "stinger")]; used = []; amb = []; fol = []; cache = {}; notes = []
def pick(tags, role, **k):
    r = SD.search(tags, role, avoid=used, n=4, **k); return r[0] if r else None
for s in sorted((s for s in PL.get("scenes", []) if s["kind"] == "broll" and not s.get("card")), key=lambda s: s["src"][0]):
    f = os.path.basename(s.get("clip", "")); txt = SD.norm(f + " " + str(CR.get(f, {}).get("title", ""))).replace("_", " "); t0, t1 = s["src"]
    pl = None if re.search(r"hourglass|clock|money|cash|phone|controller|paper|logo|hands?\b", txt) else next((v for rx, v in PLACE if re.search(rx, txt)), None)   # close de objeto não é lugar
    if pl and s.get("amb") is not False and t1 - t0 > 1.4:
        if pl not in cache: r = SD.search(pl, "ambience", n=3); cache[pl] = [x for x in r if x[0] > r[0][0] - .9]
        if cache[pl]:
            prev = amb[-1] if amb else None; same = [x for x in cache[pl] if prev and x[1]["path"] == prev["file"] and t0 - prev["src"][1] < 12]   # perto: mesmo lugar, mesma cama; longe: alterna
            sc, it = same[0] if same else cache[pl][sum(x.get("pl") == pl for x in amb) % len(cache[pl])]
            if prev and prev["file"] == it["path"] and t0 - prev["src"][1] < .8: prev["src"][1] = t1; prev["why"] += f" + {f}"
            else: amb.append({"src": [t0, t1], "file": it["path"], "lu": a.lu, "lead": .35, "tail": .6, "pl": pl, "why": f"{f}: {pl}"})
    ob = next((o for o in OBJ if re.search(o[0], txt)), None)
    if ob: fol.append([t0 + ob[2], ob[1], ob[3], f"aparece em {f}", 2])
NEG = {"nao", "ninguem", "nenhum", "nenhuma", "nunca", "sem", "nem"}
for wi, w in enumerate(TR):   # verbo figurado ("explodiu de views") e frase negada não ganham som literal
    if NEG & {SD.norm(q["w"]).strip(" ,.!?") for q in TR[max(0, wi - 4):wi]}: continue
    k = re.sub(r"[^a-z0-9]", "", SD.norm(w["w"]))
    hit = next((x for x in SAY if re.search(x[0], k)), None)
    if hit and kept(w["s"]) and any(s["src"][0] <= w["s"] <= s["src"][1] for s in WIN): fol.append([w["s"], hit[1], hit[2], f"fala “{w['w'].strip()}” com tela", 1])
# orçamento: espaçado, sem repetir o mesmo assunto em 40 s, o que se vê vale mais que o que se fala
fol.sort(key=lambda x: (-x[4], x[0])); chosen = []; cap = int(round(a.foley_per_min * minutes))
for c in fol:
    if len(chosen) >= cap: break
    if any(abs(c[0] - d[0]) < 4 or (c[1] == d[1] and abs(c[0] - d[0]) < 40) for d in chosen): continue
    if any(s["kind"] in ("stinger", "chapter") and abs(s["src"][0] - c[0]) < 1.5 for s in WIN): continue   # já tem som próprio
    r = SD.search(c[1], ("foley", "ui", "glitch", "texture", "hit"), avoid=used, n=3, dur=1.4, need=2 if len(c[1].split()) >= 2 else 1) or SD.search(c[1].split()[0], ("foley", "ui", "glitch", "texture", "hit"), avoid=used, n=3, dur=1.4)
    if not r: notes.append(f"sem som limpo para “{c[1]}” em {c[0]:.1f}s"); continue
    it = r[0][1]; used.append(it["path"]); chosen.append(c + [it])
foley = []
for n, (t, tags, lu, why, pr, it) in enumerate(sorted(chosen, key=lambda c: c[0])):
    ev = {"t": round(t, 2), "file": it["path"], "role": it["role"], "lu": lu, "align": "onset", "max": 2.2 if it["role"] != "ambience" else 4, "why": f"{why}: {tags}"}
    if len(it["events"]) > 1: ev["take"] = n
    if "passagem" in tags: ev["pan"] = -.45 if n % 2 else .45; ev["align"] = "peak"; ev["max"] = 3.5
    foley.append(ev)
D = {"smart": True, "ambience": amb, "foley": foley}; old = J("sound.json")
if old: shutil.copy(os.path.join(W, "sound.json"), os.path.join(W, "sound_anterior.json"))
json.dump(D, open(os.path.join(W, "sound.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1); L = ["# Sound design (rascunho automático: revise e edite `sound.json`)", "", f"{len(amb)} camas de ambiente, {len(foley)} sons de cena ({len(foley) / minutes:.1f}/min).", "", "## Camas", "| trecho (cru) | arquivo | por quê |", "|---|---|---|"]
L += [f"| {x['src'][0]:.1f}–{x['src'][1]:.1f} | {os.path.basename(x['file'])} | {x['why']} |" for x in amb] + ["", "## Sons de cena", "| t (cru) | arquivo | LU | por quê |", "|---|---|---|---|"] + [f"| {x['t']:.1f} | {os.path.basename(x['file'])} | {x['lu']} | {x['why']} |" for x in foley] + [""] + [f"- {x}" for x in notes]
open(os.path.join(W, "sound_plan.md"), "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L))
