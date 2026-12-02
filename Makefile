PYTHON ?= python3

.PHONY: demo serve test

demo:
	@$(PYTHON) -B factory.py demo

serve:
	$(PYTHON) -B factory.py serve

test:
	$(PYTHON) -B -m unittest -v
