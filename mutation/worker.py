"""Run scenario files against one library build; one JSON line per scenario on stdout.

    python -m mutation.worker --lib <.so>  < paths.json

Runs in its own process so a crashing or looping mutant cannot take down the
caller; lines are flushed one by one so the caller knows which scenario crashed.
"""
import argparse
import json
import sys

from runner.scenario_runner import ScenarioError, load_scenario, run_scenario


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", required=True)
    args = ap.parse_args()
    for path in json.load(sys.stdin):
        try:
            res = run_scenario(load_scenario(path), library=args.lib)
            line = {"path": path, "outcome": res.outcome, "error": res.error}
        except (ScenarioError, ValueError) as e:
            line = {"path": path, "outcome": "error", "error": str(e)}
        sys.stdout.write(json.dumps(line) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
