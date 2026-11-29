"""U14: build expectation-free copies of two AI scenarios that verify REQ-ACC-010.

Selection rule (fixed before running): the first two AI scenarios in ID order whose
`verifies` contains REQ-ACC-010. Every expect / expect_last / expect_eventually is removed;
inputs, pulses, repeats, ids and verifies are kept unchanged. gen/runs is read only.

    python3 tools/explore/u1314/u14_make_sabotage.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
AI_DIR = ROOT / "gen" / "runs" / "20261126T152900Z-856565" / "scenarios"
OUT_DIR = ROOT / "build-explore" / "u1314" / "sabotage"
MANIFEST = ROOT / "results" / "explore" / "u1314" / "u14_sabotage_scenarios.json"
REQ = "REQ-ACC-010"
WHERES = ("expect", "expect_last", "expect_eventually")


def main() -> int:
    picked = [p for p in sorted(AI_DIR.glob("*.json"))
              if REQ in json.loads(p.read_text(encoding="utf-8")).get("verifies", [])][:2]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.json"):
        old.unlink()
    info = []
    for p in picked:
        s = json.loads(p.read_text(encoding="utf-8"))
        removed = {w: 0 for w in WHERES}
        for st in s["steps"]:
            for w in WHERES:
                if w in st:
                    removed[w] += len(st.pop(w) or [])
        left = sum(w in st for st in s["steps"] for w in WHERES)
        dst = OUT_DIR / p.name
        dst.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        info.append({"source": str(p.relative_to(ROOT)), "copy": str(dst.relative_to(ROOT)),
                     "id": s["id"], "verifies": s["verifies"], "steps": len(s["steps"]),
                     "cycles": sum(st.get("repeat", 1) for st in s["steps"]),
                     "removed_checks": removed, "expect_keys_left": left})
        print(info[-1])
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps({"rule": f"first two AI scenarios (ID order) with {REQ} in verifies",
                                    "scenarios": info}, indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
