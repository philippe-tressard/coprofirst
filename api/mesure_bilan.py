import collections, glob, json
t = collections.Counter(); n = collections.Counter(); f = collections.Counter()
for c in glob.glob("/tmp/mesure-gw*.json"):
    d = json.load(open(c)); t.update(d["t"]); n.update(d["n"]); f.update(d["f"])
for k, v in t.most_common(): print(f"MESURE {k:28s} {v:9.1f} s  {n[k]:7d}  {1000*v/max(n[k],1):8.1f} ms")
for k, v in f.most_common(25): print(f"FICHIER {v:7.1f} {k}")
