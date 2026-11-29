"""Classify M0161's arbitrary-state output differences by (prev mode, sign of a_prev).

    python tools/explore/u1/probe_m0161.py

Supplementary to diff_equivalence.py (same probe, same seed): checks whether every
difference starts from a state that the random/designated runs never reached.
"""
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diff_equivalence as d  # noqa: E402
from common import BUILD  # noqa: E402

orig = d.load_target("acc", BUILD / "orig" / "libacc.so")
mut = d.load_target("acc", BUILD / "M0161" / "libacc.so")
r = random.Random(20261130 + 1)
specials = [0.0, -0.0, 1e-9, -1e-9, 0.001, -0.001, 0.125, -0.125, 0.5, 1.0, 1.5, -0.2, -1.0, -3.0]
cnt, tot = Counter(), Counter()
for _ in range(200_000):
    st = (r.randint(0, 4), r.choice(specials) if r.random() < 0.6 else r.uniform(-6.0, 5.0),
          r.choice([1.0, 1.5, 2.0]), r.choice([-1, 0, 1, 2, 39, 40, 41, r.randint(0, 40)]))
    pol = d.Policy(r)
    pol.h["v_ego"] = r.choice([r.uniform(0, 40), 5.0, 5.5, 8.33, 20.0])
    x = d.as_tuple(pol.next(st[0], st[1]))
    oo, _ = orig.step(orig.State(*st), orig.Input(*x))
    om, _ = mut.step(mut.State(*st), mut.Input(*x))
    key = (["OFF", "STANDBY", "SPEED", "FOLLOW", "FAULT"][st[0]],
           "a_prev<0" if st[1] < 0 else "a_prev=0" if st[1] == 0 else "a_prev>0",
           ["OFF", "STANDBY", "SPEED", "FOLLOW", "FAULT"][oo.mode])
    tot[key] += 1
    if any(not d.same(a, b) for a, b in zip(d.tup(oo, d.OUT_FIELDS), d.tup(om, d.OUT_FIELDS))):
        cnt[key] += 1
print("diffs (prev mode, a_prev sign, mode):")
for k, v in sorted(cnt.items()):
    print(" ", k, v, "/", tot[k])
