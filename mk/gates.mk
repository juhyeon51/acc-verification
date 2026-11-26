# mk/gates.mk — verification gates 1 and 2 (decisions 001, 003, 004)
#
# Rules shared by all mk/*.mk files (docs/interfaces.md section 0): prefix GATES_/gates-,
# build outputs outside build/ (gates build into build-gates/).
#
#   make gates BASE=<baseline scenario dir> AI=<AI scenario dir> [REQS=REQ-A,REQ-B] [TARGET=acc]
#   make gates-plot                      # results/summary.csv -> results/mutation_scores.png
#
# REQS defaults to gen/protocol.json requirement_ids (filled when the protocol is sealed).

GATES_PYTHON ?= python3
GATES_PYTEST := $(GATES_PYTHON) -m pytest -q -o addopts=""
GATES_TARGET := $(if $(TARGET),$(TARGET),acc)
GATES_OUT ?= results

.PHONY: gates gates-plot gates-test

gates:
	@if [ -z "$(BASE)$(AI)" ]; then echo "usage: make gates BASE=<dir> AI=<dir> [REQS=...] [TARGET=acc]" >&2; exit 2; fi
	$(GATES_PYTHON) -m traceability.gates --target $(GATES_TARGET) --out $(GATES_OUT) \
		$(if $(BASE),--base $(BASE)) $(if $(AI),--ai $(AI)) $(if $(REQS),--reqs $(REQS))

gates-plot:
	$(GATES_PYTHON) scripts/plot_scores.py $(GATES_OUT)/summary.csv -o $(GATES_OUT)/mutation_scores.png

# Toy target, tmp dirs only (parser, mutants, gate 1/2 breakage checks).
gates-test:
	$(GATES_PYTEST) traceability/tests/test_gates.py

CHECK_EXTRA += gates-test
