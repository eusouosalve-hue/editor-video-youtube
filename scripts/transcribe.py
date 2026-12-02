"""Transcreve <work>/audio16k.wav com faster-whisper (timestamps por palavra).
Gera transcript.json, words.txt (palavra a palavra com tempo) e transcricao.txt (por frase).

uso: python transcribe.py --work "<pasta>" [--model medium] [--lang pt]
Tempo típico em CPU (Ryzen 7 mobile): modelo medium ≈ 2x a duração do vídeo; small ≈ 0,7x.
"""
import argparse, json, os, sys, time, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import save_json

ap = argparse.ArgumentParser()
ap.add_argument("--work", required=True)
ap.add_argument("--model", default="medium")
ap.add_argument("--lang", default="pt")
a = ap.parse_args()
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
from faster_whisper import WhisperModel

t0 = time.time()
with wave.open(os.path.join(a.work, "audio16k.wav")) as wf:
    pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=max(2, (os.cpu_count() or 4) // 2))
segs, info = model.transcribe(pcm, language=a.lang or None, word_timestamps=True, beam_size=5,
                              vad_filter=False, condition_on_previous_text=True)
res = []
for s in segs:
    res.append({"start": s.start, "end": s.end, "text": s.text.strip(),
                "words": [{"w": w.word, "s": w.start, "e": w.end, "p": w.probability} for w in s.words]})
    print(f"[{s.start:7.2f}] {s.text.strip()}", flush=True)
save_json(os.path.join(a.work, "transcript.json"), res)
with open(os.path.join(a.work, "words.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(" ".join("%.1f %s" % (w["s"], w["w"].strip()) for w in s["words"]) for s in res))
with open(os.path.join(a.work, "transcricao.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join("[%06.2f] %s" % (s["start"], s["text"]) for s in res))
print("done in", round(time.time() - t0), "s")
