"""Reordena o vídeo cru para retenção (cold open + blocos fora de ordem) ANTES do pipeline, e remapeia a transcrição.

O pipeline só entende uma linha do tempo crescente. Para abrir com o trecho mais forte (cold open) ou tirar um CTA longo
do começo, monte uma fonte nova com os trechos na ordem desejada. O resto (analyze_cuts, plano, câmera, render) roda
igual sobre ela.

uso: python reorder_source.py --work W --segs segs.json
segs.json: [["nome", tempo_da_1a_palavra, tempo_da_ultima_palavra], ...]   (tempos do vídeo CRU, de words.txt)
- Rode DEPOIS de transcribe + align_words, e ANTES de analyze_cuts.
- Os cortes encaixam no meio da pausa entre palavras (nunca cortam sílaba). Cada trecho é extraído sozinho
  (-ss/-t) e depois concatenado. NÃO use filter_complex com trim fora de ordem: ele segura os quadros na memória
  (passou de 5 GB num vídeo de 5 min) e derrubou o WhisperX que rodava ao lado.
- Gera composite.mp4, audio16k.wav, transcript.json/words.txt/transcricao.txt nos tempos novos e segments.json
  (de-para). Os originais ficam em *_orig.* e o meta.json passa a apontar para o composite.
- Confira o `first`/`last` de cada trecho na saída: se a 1ª palavra não for a esperada, ajuste o tempo no segs.json
  (os tempos do WhisperX mudam ~50 ms em relação ao words.txt antigo).
"""
import argparse, json, os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg
ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--segs", required=True)
a = ap.parse_args(); W = a.work; FF = cfg()["ffmpeg"]; P = lambda *x: os.path.join(W, *x)
if not os.path.exists(P("transcript_orig.json")):
    shutil.copy(P("transcript.json"), P("transcript_orig.json")); shutil.copy(P("meta.json"), P("meta_orig.json"))
    shutil.copy(P("audio16k.wav"), P("audio16k_orig.wav"))
META = json.load(open(P("meta_orig.json"), encoding="utf-8")); SRC = META.get("src_used") or META["src"]
words = [w for s in json.load(open(P("transcript_orig.json"), encoding="utf-8")) for w in s["words"]]
SEG = json.load(open(a.segs, encoding="utf-8"))

def cut_points(t0, t1):
    i = min(range(len(words)), key=lambda k: abs(words[k]["s"] - t0)); j = min(range(len(words)), key=lambda k: abs(words[k]["s"] - t1))
    s = words[i]["s"] - 0.12; e = words[j]["e"] + 0.16
    if i > 0: s = max(s, (words[i - 1]["e"] + words[i]["s"]) / 2)
    if j + 1 < len(words): e = min(e, (words[j]["e"] + words[j + 1]["s"]) / 2)
    return round(s, 3), round(e, 3), i, j

os.makedirs(P("_seg"), exist_ok=True); lst, out, info, off = [], [], [], 0.0
for k, (name, t0, t1) in enumerate(SEG):
    s, e, i, j = cut_points(t0, t1); d = e - s; f = P("_seg", f"{k:02d}_{name}.mp4")
    subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-ss", f"{s:.3f}", "-i", SRC, "-t", f"{d:.3f}",
                    "-af", f"afade=t=in:d=0.012,afade=t=out:st={d - 0.015:.3f}:d=0.015", "-c:v", "libx264", "-preset", "fast", "-crf", "15",
                    "-pix_fmt", "yuv420p", "-r", str(META.get("fps", 30)), "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", f], check=True)
    lst.append("file '" + f.replace("\\", "/") + "'")
    ws = [dict(w, s=round(off + w["s"] - s, 3), e=round(off + min(w["e"], e) - s, 3)) for w in words[i:j + 1]]
    out.append({"start": ws[0]["s"], "end": ws[-1]["e"], "text": "".join(w["w"] for w in ws), "words": ws})
    info.append({"name": name, "src": [s, e], "at": round(off, 3), "dur": round(d, 3), "first": ws[0]["w"].strip(), "last": ws[-1]["w"].strip()}); off += d
open(P("_seg", "list.txt"), "w", encoding="utf-8").write("\n".join(lst))
subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", P("_seg", "list.txt"), "-c", "copy", P("composite.mp4")], check=True)
subprocess.run([FF, "-nostdin", "-v", "error", "-y", "-i", P("composite.mp4"), "-ac", "1", "-ar", "16000", P("audio16k.wav")], check=True)
json.dump(out, open(P("transcript.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump(info, open(P("segments.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(P("words.txt"), "w", encoding="utf-8") as f:
    for s_ in out: f.write(" ".join(f"{w['s']:.2f} {w['w'].strip()}" for w in s_["words"]) + "\n")
with open(P("transcricao.txt"), "w", encoding="utf-8") as f:
    for s_ in out: f.write(f"[{s_['start']:06.2f}] {s_['text'].strip()}\n")
META["src_used"] = P("composite.mp4"); META["duration"] = round(off, 3); META["reordered"] = True
json.dump(META, open(P("meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for x in info: print(f"{x['name']:10s} cru {x['src'][0]:7.2f}-{x['src'][1]:7.2f} -> novo {x['at']:7.2f} ({x['dur']:5.1f}s)  {x['first']} … {x['last']}")
print("duração:", round(off, 2))
