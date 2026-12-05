PYTHON ?= python3

.PHONY: demo serve test verify

demo:
	@$(PYTHON) -B factory.py demo

serve:
	$(PYTHON) -B factory.py serve

test:
	$(PYTHON) -B -m unittest -v

verify: test
	$(PYTHON) -B verify_claims.py
	$(PYTHON) -B blueprint_rehearsal.py
	$(MAKE) -C cloud_e2e cloud-e2e PYTHON="$(PYTHON)"
