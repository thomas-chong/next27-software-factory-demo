PYTHON ?= python3

# The repository root Makefile is intentionally left untouched.
.PHONY: cloud-e2e test
cloud-e2e: test
	cd .. && $(PYTHON) -B -m cloud_e2e --dry-run
	cd .. && $(PYTHON) -B -m cloud_e2e --dry-run --simulate-approval

test:
	cd .. && $(PYTHON) -B -m unittest discover -s cloud_e2e -t . -p 'test_*.py' -v
	cd .. && $(PYTHON) -B -m unittest test_cloud_primitives -v
