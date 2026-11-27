"""Phase 1: reference model derived only from requirements/requirements.yaml.

Reads only in.* columns of the traces and the AI scenario expects.
Never reads out.* columns. Writes phase1.json.
"""
import csv
import json
import math
import sys

T = 0.05
V_LOW, V_OFF = 8.33, 5.56
K_V, K_D, K_R = 0.4, 0.2, 0.6
C_MIN, TTC_TH, NOTICE = 5.0, 2.5, 40
TOL = 1e-6
ACTIVE = ("ACTIVE_SPEED", "ACTIVE_FOLLOW")
GAP_NEXT = {1.5: 2.0, 2.0: 1.0, 1.0: 1.5}


def nan(x):
    return isinstance(x, float) and math.isnan(x)


def lin(v, y5, y20):
    if v <= 5:
        return y5
    if v >= 20:
        return y20
    return y5 + (y20 - y5) * (v - 5) / 15


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def f(x):
    return f"{x:.6g}"


def step(prev, i, cyc):
    """One cycle per requirements. Returns (out, new_prev, notes)."""
    n = {}
    pm, a_prev = prev["mode"], prev["a"]
    v = i["v_ego"]
    v_valid = (not nan(v)) and 0 <= v <= 70
    A = lin(v, 4.0, 2.0) if v_valid else 2.0
    D = lin(v, 5.0, 3.5) if v_valid else 5.0
    J = lin(v, 5.0, 2.5) if v_valid else 2.5
    da = J * T
    n["lim"] = f"A_max={f(A)}, D_max={f(D)}, da_max={f(da)} (v_ego={v})"
    lr = i["lead_detected"] and i["range_valid"]
    vs = i["v_set"]
    vs_in = (not nan(vs)) and 8.33 <= vs <= 41.67
    set_cycle = pm == "STANDBY" and i["btn_set"]
    plaus = v_valid
    if lr:
        c, dv = i["c"], i["dv"]
        plaus = plaus and not nan(c) and not nan(dv) and 0 <= c <= 250 and -70 <= dv <= 70
    if pm in ACTIVE:
        plaus = plaus and vs_in
    if set_cycle:
        plaus = plaus and not nan(vs)
    fault = (not i["sensor_valid"]) or i["engine_fault"] or i["brake_fault"] or not plaus
    self_ok = i["sensor_valid"] and not i["engine_fault"] and not i["brake_fault"] and plaus

    # --- mode transition (priority: OFF > fault > brake > CANCEL > low speed > SET > ON)
    via = None
    if pm == "OFF":
        if i["btn_off"]:
            mode, via = "OFF", "003(btn_off)"
        elif i["btn_on"] and self_ok:
            mode, via = "STANDBY", "001"
        elif i["btn_on"]:
            mode, via = "FAULT", "002"
        else:
            mode, via = "OFF", "003"
    elif pm == "FAULT":
        mode, via = ("OFF", "004") if i["btn_off"] else ("FAULT", "015")
    elif pm == "STANDBY":
        if i["btn_off"]:
            mode, via = "OFF", "004"
        elif fault:
            mode, via = "FAULT", "013"
        elif i["btn_set"] and not i["driver_brake"] and not i["btn_cancel"] and v > V_LOW and vs_in and a_prev >= 0:
            mode, via = "ACTIVE", "005"
        elif i["btn_set"]:
            mode, via = "STANDBY", "006"
        else:
            mode, via = "STANDBY", "016(hold)"
    else:  # ACTIVE
        if i["btn_off"]:
            mode, via = "OFF", "004"
        elif fault:
            mode, via = "FAULT", "013"
        elif i["driver_brake"]:
            mode, via = "STANDBY", "007"
        elif i["btn_cancel"]:
            mode, via = "STANDBY", "008"
        elif v < V_OFF:
            mode, via = "STANDBY", "010"
        else:
            mode, via = "ACTIVE", "016(hold)"

    # --- time gap (035 / 017)
    if pm == "OFF" and via == "001":
        tg = 1.5
    elif pm in ("STANDBY",) + ACTIVE and i["btn_gap"]:
        tg = GAP_NEXT[prev["tg"]]
    else:
        tg = prev["tg"]

    imminent = lr and i["dv"] < 0 and (i["c"] / -i["dv"]) < TTC_TH
    if mode == "ACTIVE":
        a_speed = K_V * (vs - v)
        if not i["lead_detected"]:
            a_gap = math.inf
        elif not i["range_valid"]:
            a_gap = 0.0
        else:
            d_des = max(C_MIN, tg * v)
            a_gap = K_D * (i["c"] - d_des) + K_R * i["dv"]
        if imminent or a_gap < a_speed:
            mode = "ACTIVE_FOLLOW"
        else:
            mode = "ACTIVE_SPEED"
        n["sub"] = (f"012: imminent={imminent}, a_speed=0.4*({vs}-{v})={f(a_speed)}, "
                    f"a_gap={f(a_gap)} -> {mode}")
        inhibit = (v <= V_LOW) or (i["lead_detected"] and not i["range_valid"]) or imminent
        a_ref = min(a_prev, 0.0) if inhibit else a_prev
        if i["accel_override"]:
            a = 0.0
            n["acc"] = "009: accel_override -> 0.0"
        elif imminent:
            a = clamp(min(a_prev, 0.0) - da, -D, A)
            n["acc"] = (f"034: imminent(TTC={f(i['c'] / -i['dv'])}<2.5), "
                        f"clamp(min(a_prev={f(a_prev)},0)-{f(da)}, -{f(D)}, {f(A)}) = {f(a)}")
        else:
            a_cmd = min(a_speed, a_gap)
            a_lim = min(a_cmd, 0.0) if inhibit else a_cmd
            a = clamp(clamp(a_lim, a_ref - da, a_ref + da), -D, A)
            n["acc"] = (f"022: a_cmd=min({f(a_speed)},{f(a_gap)})={f(a_cmd)}, inhibit={inhibit}, "
                        f"a_lim={f(a_lim)}, a_ref={f(a_ref)}, "
                        f"clamp(clamp(a_lim,{f(a_ref - da)},{f(a_ref + da)}),-{f(D)},{f(A)})={f(a)}")
    elif mode in ("STANDBY", "FAULT"):
        system_exit = pm in ACTIVE and via in ("010", "013")
        releasing = system_exit or (pm in ("STANDBY", "FAULT") and a_prev < 0)
        if not releasing:
            a = 0.0
            n["acc"] = f"026: mode={mode}, releasing=False (a_prev={f(a_prev)}) -> 0.0"
        elif i["driver_brake"] or i["accel_override"] or i["btn_cancel"]:
            a = 0.0
            n["acc"] = "028: releasing & driver intervention -> 0.0"
        elif mode == "FAULT" and i["brake_fault"]:
            a = 0.0
            n["acc"] = "029: FAULT & brake_fault -> 0.0"
        else:
            r = 0.0 if a_prev > 0 else min(0.0, a_prev + da)
            a = clamp(r, -D, A)
            n["acc"] = (f"027: releasing(system_exit={system_exit}), r=min(0, {f(a_prev)}+{f(da)})={f(r)}, "
                        f"clamp -> {f(a)}")
    else:
        a = 0.0
        n["acc"] = "026: mode=OFF -> 0.0"

    # --- deactivation notice (031)
    k = prev["k"]
    broken = prev["broken"]
    if via == "010":
        k, broken = cyc, False
    elif k is not None and mode in ("OFF",) + ACTIVE:
        broken = True
    notice = k is not None and (cyc - k) < NOTICE and not broken
    n["deactivation_notice"] = (f"031: last entry k={k}, n-k={None if k is None else cyc - k}, "
                   f"OFF/ACTIVE since k: {broken} -> {notice}")
    n["mode"] = f"prev.mode={pm}, rule REQ-ACC-{via} -> {mode}"
    out = {
        "mode": mode, "target_accel": a, "time_gap": tg,
        "fault_indicator": mode == "FAULT",
        "deactivation_notice": notice,
        "vehicle_detected": mode == "ACTIVE_FOLLOW",
        "takeover_request": mode in ACTIVE and imminent,
    }
    n["fault_indicator"] = f"030: mode={mode} -> {out['fault_indicator']}"
    n["vehicle_detected"] = f"032: mode={mode} -> {out['vehicle_detected']}"
    n["takeover_request"] = f"033: ACTIVE&imminent -> {out['takeover_request']}"
    n["time_gap"] = f"017/035 -> {tg}"
    return out, {"mode": mode, "a": a, "tg": tg, "k": k, "broken": broken}, n


def parse(val):
    if val in ("True", "true"):
        return True
    if val in ("False", "false"):
        return False
    return float(val)


def check(op, exp, x):
    if op == "eq":
        if isinstance(x, float):
            return abs(x - exp) <= TOL
        return x == exp
    if op == "le":
        return x <= exp + TOL
    if op == "lt":
        return x < exp + TOL
    if op == "ge":
        return x >= exp - TOL
    if op == "gt":
        return x > exp - TOL
    if op == "in":
        return exp[0] - TOL <= x <= exp[1] + TOL
    raise ValueError(op)


def main(scen_dir, trace_dir, ids, out_path):
    res = {}
    for sid in ids:
        sc = json.load(open(f"{scen_dir}/AI-20261126T152900Z-856565-{sid}.json"))
        rows = list(csv.DictReader(open(f"{trace_dir}/{sid}.csv")))
        prev = {"mode": "OFF", "a": 0.0, "tg": 1.5, "k": None, "broken": False}
        calc = []
        for r in rows:
            i = {k[3:]: parse(v) for k, v in r.items() if k.startswith("in.")}
            out, prev, notes = step(prev, i, int(r["cycle"]))
            calc.append({"cycle": int(r["cycle"]), "step": int(r["step"]), "in": i, "out": out, "notes": notes})
        items = []
        for si, s in enumerate(sc["steps"]):
            cycles = [c for c in calc if c["step"] == si]
            groups = [("expect", cycles)]
            if "expect_last" in s:
                groups.append(("expect_last", cycles[-1:]))
            if "expect_eventually" in s:
                groups.append(("expect_eventually", cycles))
            for kind, cs in groups:
                for e in s.get(kind, []):
                    op = next(k for k in ("eq", "ne", "lt", "le", "gt", "ge", "in") if k in e)
                    for c in cs:
                        x = c["out"][e["out"]]
                        key = "acc" if e["out"] == "target_accel" else e["out"]
                        why = c["notes"][key]
                        if e["out"] == "mode":
                            why = c["notes"]["mode"] + ("; " + c["notes"]["sub"] if "sub" in c["notes"] else "")
                        if e["out"] == "target_accel":
                            why += "; " + c["notes"]["lim"]
                        items.append({
                            "step": si, "cycle": c["cycle"], "kind": kind, "out": e["out"],
                            "op": op, "ai": e[op], "req": e.get("req"),
                            "correct": x, "verdict": "정답" if check(op, e[op], x) else "오답",
                            "why": why,
                        })
        res[sid] = {"id": sc["id"], "title": sc["title"], "verifies": sc["verifies"],
                    "calc": [{"cycle": c["cycle"], "out": c["out"]} for c in calc], "items": items}
    json.dump(res, open(out_path, "w"), ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3].split(","), sys.argv[4])
