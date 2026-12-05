PYTHON ?= python3

.PHONY: verify sdk-smoke
# Requires locally available PyYAML. Never invokes gcloud, a model, or Docker.
verify:
	cd .. && $(PYTHON) -B -m unittest -v take_home.test_agents take_home.pipeline_checks

# Optional: point PYTHON at an environment that already has the pinned ADK.
# The temporary home and cleared environment are for the real SDK's in-memory run.
sdk-smoke:
	cd .. && $(PYTHON) -B -c 'import os,sys,tempfile,subprocess; env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","OTEL_SDK_DISABLED":"true"}; home=tempfile.TemporaryDirectory(); env["HOME"]=home.name; subprocess.run([sys.executable,"-B","-m","take_home.sdk_smoke"],env=env,check=True)'
