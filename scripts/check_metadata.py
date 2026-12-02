"""Valida título (<= 60 caracteres) e tags (<= 500 pela contagem do YouTube: +2 por tag com espaço, + vírgulas).

uso: python check_metadata.py --title "..." --tags "tag 1, tag 2, ..."
"""
import argparse
ap = argparse.ArgumentParser()
ap.add_argument("--title", default=""); ap.add_argument("--tags", default="")
a = ap.parse_args()
ok = True
if a.title:
    n = len(a.title); print(f"título: {n} caracteres {'OK' if n <= 60 else '— PASSOU DE 60'}"); ok &= n <= 60
if a.tags:
    tags = [t.strip() for t in a.tags.split(",") if t.strip()]
    yt = sum(len(t) + (2 if " " in t else 0) for t in tags) + len(tags) - 1
    print(f"tags: {len(tags)} | contagem YouTube {yt}/500 {'OK' if yt <= 500 else '— PASSOU DE 500'}"); ok &= yt <= 500
    long = [t for t in tags if len(t) > 30]
    if long: print("tags longas demais (>30):", long)
print("OK" if ok else "AJUSTAR")
