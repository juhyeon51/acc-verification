"""Phase 2: compare phase-1 computed outputs with trace out.* columns (all 7 outputs, all cycles)."""
import csv, json, sys
sp, tdir = sys.argv[1], sys.argv[2]
d = json.load(open(f"{sp}/phase1.json"))
def norm(v):
    if v in ("True", "true"): return True
    if v in ("False", "false"): return False
    try: return float(v)
    except ValueError: return v
for sid, v in d.items():
    rows = {int(r["cycle"]): r for r in csv.DictReader(open(f"{tdir}/{sid}.csv"))}
    mism = []
    for c in v["calc"]:
        r = rows[c["cycle"]]
        for k, x in c["out"].items():
            y = norm(r["out." + k])
            ok = abs(x - y) <= 1e-6 if isinstance(x, float) and not isinstance(x, bool) else x == y
            if not ok: mism.append((c["cycle"], k, x, y))
    v["impl_mismatch"] = mism
    for it in v["items"]:
        y = norm(rows[it["cycle"]]["out." + it["out"]])
        x = it["correct"]
        it["impl"] = y
        it["impl_match"] = (abs(x - y) <= 1e-6) if isinstance(x, float) and not isinstance(x, bool) else x == y
    print(sid, "output mismatches:", mism[:5], len(mism))
json.dump(d, open(f"{sp}/phase2.json", "w"), ensure_ascii=False, indent=1)
