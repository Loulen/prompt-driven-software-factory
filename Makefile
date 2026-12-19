# Verification levels of this repo (docs/agents/git-flow.md): one command, `make test SCOPE=...`.
#   UNIT         lint + unit tests of the skills' scripts (a few seconds)
#   INTEGRATION  UNIT + the tutorial's suite (under a minute)
#   FULL         INTEGRATION; runs in the CI of every PR to main
# Fail fast: the first red step stops the run.

SCOPE ?= UNIT
PYTHON ?= python3

.PHONY: test lint unit integration

test:
	@case "$(SCOPE)" in \
	  UNIT) $(MAKE) --no-print-directory lint unit ;; \
	  INTEGRATION|FULL) $(MAKE) --no-print-directory lint unit integration ;; \
	  *) echo "SCOPE must be UNIT, INTEGRATION or FULL (got: $(SCOPE))" >&2; exit 2 ;; \
	esac

lint:
	$(PYTHON) scripts/lint.py

unit:
	@set -e; for dir in test/*/; do \
	  echo "unittest $$dir"; PYTHONDONTWRITEBYTECODE=1 $(PYTHON) -m unittest discover -s "$$dir"; \
	done

integration:
	sh tutorial/test/run.sh
