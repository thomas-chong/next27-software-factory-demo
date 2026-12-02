"""agents-cli / `adk web` entry point (layout from `agents-cli create -p -d none`).

Exposes `app` with the host-policy plugin attached, so the ADK playground runs the
same Layer 1 + Layer 2 path as scripts/demo.py. Synthetic sandbox: results/runs/playground.
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from google.adk.agents import LlmAgent  # noqa: E402
from google.adk.apps import App  # noqa: E402
from google.adk.models import Gemini  # noqa: E402

from agent_action_policy import store  # noqa: E402
from agent_action_policy.host import INSTRUCTION, MODEL, Host, PolicyEnforcementPlugin  # noqa: E402

_run_id = "playground-" + time.strftime("%Y%m%dT%H%M%S")
_host = Host(ROOT / "results" / "runs" / _run_id, _run_id)
_sandbox = _host.run_dir / "sandbox" / "playground"
store.seed(_sandbox)
plugin = PolicyEnforcementPlugin(_host.policy, _host.audit, _host.spend, _host.principal,
                                 {"run_id": _run_id, "scenario_id": "playground", "session_id": "playground"})

root_agent = LlmAgent(name="records_agent", model=Gemini(model=MODEL), instruction=INSTRUCTION,
                      tools=[_host._toolset(plugin, _sandbox)])
app = App(name="app", root_agent=root_agent, plugins=[plugin])
