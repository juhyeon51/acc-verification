"""AI test generation (W4): requirements -> C1 scenarios via the Claude API, then judge them.

Independence (CLAUDE.md): the prompt contains only the requirements file (via the
C3 loader, plus its `definitions` section verbatim) and the generation format doc
(gen/prompts/c1_for_generation.md). No product code, no baseline tests.

Sealed settings come from gen/protocol.json. Command-line overrides (--requirements,
--target, --req, --n) exist for tool checks on the toy target; a run that uses any
override is marked as such and must write outside gen/runs/.

Per run, <out>/ holds:
  run.json            hashes (protocol, prompt files, requirements), model/effort/temperature,
                      git state, per-requirement response model, request_id, stop_reason, usage
  prompts/<REQ>.*.md  the rendered system/user prompt sent for each requirement
  responses/<REQ>.json  the full raw API response
  scenarios/<id>.json valid scenarios (id assigned here: AI-<run id>-NNNN)
  invalid/<REQ>-<k>.json  scenarios that failed format validation, kept with reasons (RQ2 E3)
  results.json        runner outcome per valid scenario
and a per-requirement CSV (default results/generation/<run id>.csv).

Usage:
  python gen/generate_tests.py                      # sealed protocol, real run (student)
  python gen/generate_tests.py --requirements toy/requirements.yaml --target toy_thermo \
      --req REQ-TOY-001 --n 2 --out gen/runs-toy/<name> --csv gen/runs-toy/<name>/summary.csv
"""
from __future__ import annotations

import argparse
import copy
import csv
import datetime as dt
import hashlib
import json
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402

from contracts import SCHEMA_DIR  # noqa: E402
from runner.scenario_runner import run_scenario  # noqa: E402
from traceability.requirements_loader import load_requirements  # noqa: E402

TOOL = "gen/0.1"
DEFAULT_PROTOCOL = "gen/protocol.json"
REAL_RUNS = ROOT / "gen" / "runs"
CSV_FIELDS = ["run_id", "req_id", "requested", "received", "valid", "e3_invalid",
              "e3_unparsed_response", "missing", "extra", "pass", "fail", "error",
              "stop_reason", "api_error"]


class GenError(Exception):
    pass


# ---- helpers ---------------------------------------------------------------

def _abs(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def _rel(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(p: Path) -> str:
    return sha256(p.read_bytes())


def new_run_id() -> str:
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{now}-{secrets.token_hex(3)}"


def git_state() -> dict:
    def g(*a):
        r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    status = g("status", "--porcelain")
    return {"commit": g("rev-parse", "HEAD"), "dirty": bool(status) if status is not None else None}


# ---- prompt ----------------------------------------------------------------

def load_definitions(req_path: Path) -> str:
    """The `definitions` section verbatim (inputs, outputs, initial state, terms)."""
    doc = yaml.safe_load(req_path.read_text(encoding="utf-8")) or {}
    defs = doc.get("definitions")
    if not defs:
        raise GenError(f"{_rel(req_path)} has no definitions section (field names for the prompt)")
    return yaml.safe_dump(defs, allow_unicode=True, sort_keys=False).rstrip()


def render_prompt(proto: dict, reqset, definitions: str, req, n: int, target: str) -> tuple[str, str]:
    pf = proto["prompt_files"]
    system = _abs(pf["system"]).read_text(encoding="utf-8").strip()
    template = _abs(pf["user_template"]).read_text(encoding="utf-8")
    format_doc = _abs(pf["format_doc"]).read_text(encoding="utf-8").strip()
    req_list = "\n".join(f"- **{r.id}** {r.title}: {' '.join(r.text.split())}" for r in reqset.items)
    user = template.format(format_doc=format_doc, definitions=definitions, requirements=req_list,
                           req_id=req.id, req_title=req.title, req_text=" ".join(req.text.split()),
                           n=n, target=target)
    return system, user


# ---- API -------------------------------------------------------------------

def call_model(client, proto: dict, system: str, user: str):
    kwargs = {"model": proto["model"], "max_tokens": proto["max_tokens"], "system": system,
              "messages": [{"role": "user", "content": user}]}
    if proto.get("effort"):
        kwargs["output_config"] = {"effort": proto["effort"]}
    if proto.get("temperature") is not None:  # null = not sent (model default)
        kwargs["temperature"] = proto["temperature"]
    with client.messages.stream(**kwargs) as stream:
        msg = stream.get_final_message()
        # get_final_message() leaves msg._request_id empty; the stream has the header
        return msg, getattr(stream, "request_id", None) or getattr(msg, "_request_id", None)


def response_text(msg) -> str:
    return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")


# ---- validation ------------------------------------------------------------

def _validator():
    import jsonschema
    schema = json.loads((SCHEMA_DIR / "scenario-1.schema.json").read_text(encoding="utf-8"))
    return jsonschema.validators.validator_for(schema)(schema)


def parse_response(text: str):
    """Return (list of scenario objects, None) or (None, reason)."""
    s = text.strip()
    if s.startswith("```"):  # tolerate a code fence around the JSON
        s = s.split("\n", 1)[1] if "\n" in s else ""
        s = s.rsplit("```", 1)[0]
    try:
        obj = json.loads(s)
    except json.JSONDecodeError as e:
        return None, f"response is not JSON: {e}"
    if not isinstance(obj, dict) or not isinstance(obj.get("scenarios"), list):
        return None, 'response is not an object with a "scenarios" array'
    return obj["scenarios"], None


def format_problems(scn, validator, target: str, req_id: str, assigned_id: str) -> list[str]:
    """Schema problems plus generation rules. The id is ours, so it is replaced before checking."""
    if not isinstance(scn, dict):
        return ["scenario is not a JSON object"]
    probe = dict(scn, id=assigned_id)
    probs = [f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
             for e in sorted(validator.iter_errors(probe), key=lambda e: list(map(str, e.absolute_path)))]
    if scn.get("target") != target:
        probs.append(f"target must be {target!r}, got {scn.get('target')!r}")
    if scn.get("origin") != "ai":
        probs.append(f"origin must be 'ai', got {scn.get('origin')!r}")
    if not isinstance(scn.get("verifies"), list) or req_id not in scn["verifies"]:
        probs.append(f"verifies must include {req_id}")
    if "initial_state" in scn:
        probs.append("initial_state is not allowed in AI scenarios (C1-6)")
    return probs


# ---- main ------------------------------------------------------------------

def _write_json(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _settings(args) -> tuple[dict, dict]:
    proto_path = _abs(args.protocol)
    proto = json.loads(proto_path.read_text(encoding="utf-8"))
    overrides = {k: v for k, v in (("requirements", args.requirements), ("target", args.target),
                                   ("requirement_ids", args.req or None), ("per_requirement", args.n))
                 if v is not None}
    eff = {**proto, **overrides}
    if not overrides and not proto.get("sealed"):
        raise GenError("protocol is not sealed (gen/protocol.json sealed=false); "
                       "seal it, or use overrides for a tool check")
    if not eff.get("requirement_ids"):
        raise GenError("no requirement IDs (protocol requirement_ids or --req)")
    if not isinstance(eff.get("per_requirement"), int) or eff["per_requirement"] < 1:
        raise GenError("per_requirement must be an integer >= 1")
    return eff, {"path": _rel(proto_path), "sha256": sha256_file(proto_path), "overrides": overrides}


def main(argv=None, client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--protocol", default=DEFAULT_PROTOCOL)
    ap.add_argument("--out", help="output dir (default gen/runs/<run id>/)")
    ap.add_argument("--csv", help="per-requirement CSV (default results/generation/<run id>.csv)")
    ap.add_argument("--requirements", help="override: requirements YAML")
    ap.add_argument("--target", help="override: target name")
    ap.add_argument("--req", action="append", help="override: requirement ID (repeatable)")
    ap.add_argument("--n", type=int, help="override: scenarios per requirement")
    args = ap.parse_args(argv)

    try:
        proto, proto_rec = _settings(args)
        run_id = new_run_id()
        out = _abs(args.out) if args.out else REAL_RUNS / run_id
        if proto_rec["overrides"] and (out == REAL_RUNS or REAL_RUNS in out.resolve().parents):
            raise GenError("a run with overrides is not an experiment run; use --out outside gen/runs/")
        if out.exists():
            raise GenError(f"{_rel(out)} already exists")
        req_path = _abs(proto["requirements"])
        reqset = load_requirements(req_path)
        by_id = {r.id: r for r in reqset.items}
        unknown = [r for r in proto["requirement_ids"] if r not in by_id]
        if unknown:
            raise GenError(f"requirement IDs not in {_rel(req_path)}: {unknown}")
        definitions = load_definitions(req_path)
        validator = _validator()
    except GenError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if client is None:
        import anthropic
        from dotenv import load_dotenv
        load_dotenv()  # API key from .env at run time
        client = anthropic.Anthropic()

    n, target = proto["per_requirement"], proto["target"]
    run = {
        "format": "genrun/1", "run_id": run_id, "tool": TOOL,
        "created": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git": git_state(), "protocol": proto_rec, "settings": proto,
        "model": proto["model"], "temperature": proto.get("temperature"),
        "temperature_note": "null = not sent (model default)", "effort": proto.get("effort"),
        "prompt_files": {k: {"path": v, "sha256": sha256_file(_abs(v))}
                         for k, v in proto["prompt_files"].items()},
        "requirements": {"path": _rel(req_path), "sha256": sha256_file(req_path),
                         "version": reqset.version},
        "per_requirement": {},
    }
    rows, results, seq = [], [], 0
    for req_id in proto["requirement_ids"]:
        req = by_id[req_id]
        system, user = render_prompt(proto, reqset, definitions, req, n, target)
        (out / "prompts").mkdir(parents=True, exist_ok=True)
        (out / "prompts" / f"{req_id}.system.md").write_text(system + "\n", encoding="utf-8")
        (out / "prompts" / f"{req_id}.user.md").write_text(user + "\n", encoding="utf-8")
        rec = {"prompt_sha256": {"system": sha256(system.encode()), "user": sha256(user.encode())}}
        row = dict.fromkeys(CSV_FIELDS, 0)
        row.update(run_id=run_id, req_id=req_id, requested=n, stop_reason="", api_error="")

        try:
            msg, request_id = call_model(client, proto, system, user)
        except Exception as e:  # recorded, the run continues with the next requirement
            rec["api_error"] = f"{type(e).__name__}: {e}"
            row["api_error"], row["missing"] = type(e).__name__, n
            run["per_requirement"][req_id] = rec
            rows.append(row)
            continue
        _write_json(out / "responses" / f"{req_id}.json", json.loads(msg.to_json()))
        rec.update(response_model=getattr(msg, "model", None),
                   request_id=request_id, message_id=getattr(msg, "id", None),
                   stop_reason=getattr(msg, "stop_reason", None),
                   usage=json.loads(msg.usage.to_json()) if getattr(msg, "usage", None) else None)
        row["stop_reason"] = rec["stop_reason"] or ""

        scenarios, perr = parse_response(response_text(msg))
        if scenarios is None:
            row["e3_unparsed_response"], row["missing"] = 1, n
            _write_json(out / "invalid" / f"{req_id}-response.json",
                        {"req_id": req_id, "problems": [perr], "raw_text": response_text(msg)})
        else:
            row["received"] = len(scenarios)
            row["missing"], row["extra"] = max(0, n - len(scenarios)), max(0, len(scenarios) - n)
            for k, scn in enumerate(scenarios):
                sid = f"AI-{run_id}-{seq + 1:04d}"
                probs = format_problems(scn, validator, target, req_id, sid)
                if probs:
                    row["e3_invalid"] += 1
                    _write_json(out / "invalid" / f"{req_id}-{k}.json",
                                {"req_id": req_id, "index": k, "problems": probs, "scenario": scn})
                    continue
                seq += 1
                scn = copy.deepcopy(scn)
                ai_id = scn.get("id")
                scn["id"] = sid
                scn["meta"] = {**(scn.get("meta") or {}),
                               "generation": {"run_id": run_id, "req_id": req_id, "index": k,
                                              "ai_id": ai_id}}
                _write_json(out / "scenarios" / f"{sid}.json", scn)
                row["valid"] += 1
                res = run_scenario(scn)
                row[res.outcome] += 1
                results.append({"test_id": sid, "req_id": req_id, "verifies": res.verifies,
                                "outcome": res.outcome, "cycles": res.cycles, "error": res.error,
                                "failures": [f.__dict__ for f in res.failures]})
        rec["counts"] = {k: row[k] for k in CSV_FIELDS[2:12]}
        run["per_requirement"][req_id] = rec
        rows.append(row)

    _write_json(out / "run.json", run)
    _write_json(out / "results.json", {"run_id": run_id, "records": results})
    csv_path = _abs(args.csv) if args.csv else ROOT / "results" / "generation" / f"{run_id}.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"run {run_id}: {_rel(out)}  csv: {_rel(csv_path)}")
    for r in rows:
        print("  " + ", ".join(f"{k}={r[k]}" for k in CSV_FIELDS[1:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
