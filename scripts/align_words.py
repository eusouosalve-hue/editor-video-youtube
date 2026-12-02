r"""Refina os tempos de cada palavra com o alinhamento forçado do WhisperX (wav2vec2) sobre a transcrição do faster-whisper.

Por quê: cortes de pausa, encaixe do B-roll entre palavras (broll_snap), vício de vogal e punch-ins dependem do início/fim
exato de cada palavra. O faster-whisper erra 100–300 ms nas bordas; o alinhamento forçado erra ~20–50 ms.

uso (com o Python do venv-align, NÃO o venv principal):
  & $CFG.python_align "$SK\scripts\align_words.py" --work $W [--lang pt]
Lê transcript.json + audio16k.wav, grava transcript.json refinado (backup em transcript_whisper.json) e refaz words.txt.
Palavras que o alinhador não consegue posicionar (números, siglas) mantêm o tempo original.
Rode ANTES de analyze_cuts.py / fix_fillers.py / plan_camera.py.
"""
import argparse, json, os, shutil, sys, time, wave
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True); ap.add_argument("--lang", default="pt")
a = ap.parse_args()
S = a.work
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
import whisperx

t0 = time.time()
tp = os.path.join(S, "transcript.json"); bk = os.path.join(S, "transcript_whisper.json")
if not os.path.exists(bk): shutil.copy(tp, bk)
segs = json.load(open(bk, encoding="utf-8-sig"))
with wave.open(os.path.join(S, "audio16k.wav")) as wf:
    audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
model, meta = whisperx.load_align_model(language_code=a.lang, device="cpu")
out = []; moved = []; kept = 0
for s in segs:
    # um segmento por vez: o WhisperX divide frases em vários segmentos, e emparelhar as listas desloca tudo (bug que apagava fala)
    r = whisperx.align([{"start": s["start"], "end": s["end"], "text": s["text"]}], model, meta, audio, "cpu", return_char_alignments=False)
    aw = [w for w in r.get("word_segments", []) if w.get("word", "").strip()]
    ow = s["words"]
    if len(aw) != len(ow):   # tokenização diferente: mantém o segmento original (seguro)
        out.append(s); kept += len(ow); continue
    nw = []
    import re as _re
    for k, (o, w) in enumerate(zip(ow, aw)):
        tok = o["w"].strip(" ,.!?;:")
        # o wav2vec2 não "lê" números nem siglas (GTA, 6, R$): mantém o tempo do Whisper nelas e na vizinha anterior
        risky = bool(_re.search(r"\d|\$|%", tok)) or (tok.isupper() and 1 < len(tok) <= 5)
        nxt_risky = k + 1 < len(ow) and bool(_re.search(r"\d|\$|%", ow[k + 1]["w"]))
        far = w.get("start") is not None and abs(float(w["start"]) - o["s"]) > .6   # trava: alinhamento não pode mover a palavra para longe
        if w.get("start") is None or w.get("end") is None or risky or nxt_risky or far:
            nw.append(o); kept += 1; continue
        nw.append({"w": o["w"], "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3), "p": o.get("p"),
                   "align": round(float(w.get("score", 0)), 3)})
        moved.append(abs(nw[-1]["s"] - o["s"]) + abs(nw[-1]["e"] - o["e"]))
    out.append({**s, "words": nw})
json.dump(out, open(tp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(os.path.join(S, "words.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(" ".join("%.1f %s" % (w["s"], w["w"].strip()) for w in s["words"]) for s in out))
m = np.median(moved) * 1000 / 2 if moved else 0
print(f"alinhadas {len(moved)} palavras (ajuste mediano {m:.0f} ms por borda), {kept} mantidas | {time.time() - t0:.0f}s")
