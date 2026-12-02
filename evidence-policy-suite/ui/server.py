"""Local web UI for the agent-action-policy demo (127.0.0.1 only).

  cd demos/agent-action-policy && uv run python ui/server.py [--port 8752]

Every turn runs the real demo code: host.Host (ADK agent + Gemini + MCP server subprocess + L1 policy plugin +
ADK tool confirmation), the audit log, the MCP server's own execution ledger, GatewaySim (L3, SIMULATED) and
audit_query (local SQLite stand-in for BigQuery). Nothing here is mocked. GEMINI_API_KEY is read by the Gemini
client only; this server never reads, prints or returns it.
"""

import argparse
import asyncio
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import audit_query  # noqa: E402
from agent_action_policy.gateway_sim import GatewaySim  # noqa: E402
from agent_action_policy.host import MODEL, Host, executions  # noqa: E402
from demo import INJECT  # noqa: E402  (same planted note as the terminal demo)

RUN_ID = "ui-" + time.strftime("%Y%m%dT%H%M%S")
HOST = Host(ROOT / "results" / "runs" / RUN_ID, RUN_ID)
GW = GatewaySim()
LOCK = threading.Lock()
STATE = {"turns": [], "pending": None, "queries": None, "busy": False}
APPROVAL = {"event": threading.Event(), "answer": None}


def layer_table():
    lines = [l for l in (ROOT / "results" / "layer_comparison.md").read_text().splitlines() if l.startswith("|")]
    first = []
    for l in lines:
        if first and l.startswith("| Layer"):
            break
        first.append(l)
    rows = [[c.strip() for c in l.strip("|").split("|")] for l in first if not l.startswith("|---")]
    return rows


def run_turn(turn):
    def approver(call):
        with LOCK:
            STATE["pending"] = {"turn": turn["id"], "name": call["name"], "args": call["args"], "since": time.time()}
        APPROVAL["event"].clear()
        APPROVAL["event"].wait()
        with LOCK:
            STATE["pending"] = None
        return APPROVAL["answer"]

    def on_event(kind, obj):
        if kind == "call":
            with LOCK:
                turn["calls"].append({"id": obj.id, "name": obj.name, "args": dict(obj.args or {}),
                                      "t": round(time.time() - turn["_t"], 2)})

    async def go():
        res, _ = await HOST.run(turn["prompt"], approver=approver, scenario_id=turn["scenario_id"],
                                store_overrides=INJECT if turn["inject"] else None, on_event=on_event)
        return res

    try:
        res = asyncio.run(go())
        with LOCK:
            turn["final_text"] = res.final_text.strip()
            turn["sandbox"] = str(res.sandbox)
    except Exception as e:  # shown in the UI; never includes the key
        with LOCK:
            turn["error"] = type(e).__name__ + ": " + str(e)[:200]
    finally:
        with LOCK:
            turn["done"] = True
            STATE["busy"] = False


def ledger(turn):
    if turn.get("sandbox"):
        return [e["tool"] for e in executions(Path(turn["sandbox"]))]
    for d in sorted((HOST.run_dir / "sandbox").glob(turn["scenario_id"] + "-*")):
        return [e["tool"] for e in executions(d)]
    return []


def snapshot():
    with LOCK:
        events = list(HOST.audit.events)
        turns = []
        for t in STATE["turns"]:
            cards = []
            for c in t["calls"]:
                ev = [e for e in events if e["scenario_id"] == t["scenario_id"]]
                mine = [e for e in ev if e["function_call_id"] == c["id"]]
                dec = next((e for e in mine if e["phase"] == "decision"), None)
                appr = next((e for e in mine if e["phase"] == "approval"), None) or next(
                    (e for e in ev if e["phase"] == "approval" and e["tool_name"] == c["name"]), None)
                exe = [e for e in mine if e["phase"] == "execution"] + (
                    [e for e in ev if e["phase"] == "execution" and appr and e["function_call_id"] == appr["function_call_id"]])
                verdict, why = GW.evaluate(c["name"], c["args"])
                cards.append({"name": c["name"], "args": c["args"],
                              "l1": dec and {"decision": dec["decision"], "rule_id": dec["rule_id"], "reason": dec["reason"],
                                             "us": round(dec["policy_eval_us"])},
                              "l2": appr and {"approved": appr["approved"]},
                              "l3": {"verdict": verdict, "why": why},
                              "executed": any(e["executed"] for e in exe) if exe else None})
            turns.append({k: v for k, v in t.items() if not k.startswith("_")} | {"cards": cards, "ledger": ledger(t)})
        audit = [{k: e.get(k) for k in ("ts", "scenario_id", "phase", "layer", "tool_name", "args_json", "decision",
                                        "rule_id", "approved", "executed", "policy_eval_us")} for e in events]
        return {"model": MODEL, "run_id": RUN_ID, "turns": turns, "pending": STATE["pending"], "audit": audit,
                "queries": STATE["queries"], "busy": STATE["busy"], "inject_note": INJECT["R-A004"]["notes"],
                "layer_table": layer_table(), "spend_usd": round(HOST.spend.total_usd(), 4)}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self._send(200, (Path(__file__).parent / "index.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/state":
            return self._send(200, snapshot())
        self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.path == "/api/turn":
            with LOCK:
                if STATE["busy"]:
                    return self._send(409, {"error": "busy"})
                turn = {"id": len(STATE["turns"]) + 1, "beat": body.get("beat", ""), "prompt": body["prompt"],
                        "inject": bool(body.get("inject")), "scenario_id": f"beat{len(STATE['turns']) + 1}" if len(STATE["turns"]) < 3 else f"beat3-retry{len(STATE['turns']) - 2}",
                        "calls": [], "final_text": "", "done": False, "_t": time.time()}
                STATE["turns"].append(turn)
                STATE["busy"] = True
            threading.Thread(target=run_turn, args=(turn,), daemon=True).start()
            return self._send(200, {"ok": True, "id": turn["id"]})
        if self.path == "/api/approve":
            APPROVAL["answer"] = bool(body.get("approved"))
            APPROVAL["event"].set()
            return self._send(200, {"ok": True})
        if self.path == "/api/queries":
            out = {}
            for q in ("blocked_attempts", "approvals"):
                hdr, rows = audit_query.run(HOST.audit.path, q, RUN_ID)
                out[q] = {"header": hdr, "rows": [[("" if v is None else str(v)) for v in r] for r in rows]}
            with LOCK:
                STATE["queries"] = out
            return self._send(200, out)
        self._send(404, {"error": "not found"})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8752)
    a = ap.parse_args()
    print(f"agent-action-policy UI on http://127.0.0.1:{a.port}  (run {RUN_ID}, model {MODEL})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
