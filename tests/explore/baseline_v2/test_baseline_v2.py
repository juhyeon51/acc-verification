import pytest
from runner.pytest_scenarios import scenario_params, check_scenario

@pytest.mark.parametrize("scenario", scenario_params("tests/explore/baseline_v2/scenarios"))
def test_scenario(scenario, record_property):
    check_scenario(scenario, record_property)
