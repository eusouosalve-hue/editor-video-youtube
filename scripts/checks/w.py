import sys; exec(open("gaps.py",encoding="utf-8").read().split("p=json.load")[0])
for r in sys.argv[1:]:
    a,b=map(float,r.split("-")); o=[]; pe=None
    for s,e,w in W:
        if a<=s<b:
            if pe is not None and s-pe>=.05: o.append(f"<{pe:.2f}~{s:.2f}>")
            o.append(w); pe=e
    print(r,"::"," ".join(o)); print()
