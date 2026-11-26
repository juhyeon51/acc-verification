"""pytest items for gate 1: one item per scenario file (decision 001 method B).

Passed to pytest explicitly (not collected by name). Scenario folders come from
GATE_SCENARIOS = JSON list of [group, folder], e.g. [["base", "..."], ["ai", "..."]].
Each item's param is (group, scenario); its id is "<group>:<scenario id>".
"""
import json
import os

import pytest

from runner.pytest_scenarios import check_scenario, scenario_params


def _params():
    out = []
    for group, folder in json.loads(os.environ.get("GATE_SCENARIOS", "[]")):
        for p in scenario_params(folder):
            out.append(pytest.param((group, p.values[0]), id=f"{group}:{p.id}", marks=p.marks))
    return out


@pytest.mark.parametrize("case", _params())
def test_scenario(case, record_property):
    check_scenario(case[1], record_property)
