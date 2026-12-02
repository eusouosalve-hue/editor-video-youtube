"""Prepara um bundle ESM do HyperMotion (cdn.hypermotion.tech/<slug>@<versão>/bundle.esm.js) para gravação
determinística no HyperFrames: troca as fontes de tempo do componente pelas do relógio virtual (assets/hypermotion/vclock.js).

uso: python vclockify.py --slug globe --version 0.17.1 --out "<projeto HyperFrames>/assets/globe.js"
     python vclockify.py --src bundle.esm.js --out ...      (arquivo já baixado)
Também copia vclock.js para a mesma pasta do --out.
"""
import argparse, os, re, shutil, sys, urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--slug"); ap.add_argument("--version", default="0.17.1"); ap.add_argument("--src"); ap.add_argument("--out", required=True)
a = ap.parse_args()
if a.src:
    code = open(a.src, encoding="utf-8").read()
else:
    url = f"https://cdn.hypermotion.tech/{a.slug}@{a.version}/bundle.esm.js"
    code = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8")
n0 = len(code)
REPL = [(r"\bperformance\.now\b", "__vcPerf.now"), (r"\bDate\.now\b", "__vcDate.now"),
        (r"\brequestAnimationFrame\b", "__vcRAF"), (r"\bcancelAnimationFrame\b", "__vcCAF"),
        (r"\bsetTimeout\b", "__vcSetTimeout"), (r"\bsetInterval\b", "__vcSetInterval"),
        (r"\bclearTimeout\b", "__vcClearTimer"), (r"\bclearInterval\b", "__vcClearTimer")]
counts = {}
for pat, rep in REPL:
    code, k = re.subn(pat, rep, code); counts[rep] = k
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
open(a.out, "w", encoding="utf-8").write(code)
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "hypermotion", "vclock.js"),
            os.path.join(os.path.dirname(os.path.abspath(a.out)), "vclock.js"))
print("ok", a.out, n0, "bytes |", ", ".join(f"{k}x{v}" for k, v in counts.items() if v))
