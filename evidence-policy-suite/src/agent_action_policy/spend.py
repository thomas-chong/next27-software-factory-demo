"""Gemini API spend ledger (results/spend.jsonl) with a hard stop before the demo cap.

Prices: Gemini API paid tier, standard, per 1M tokens, read from the official pricing page
on 2026-11-07. Output price includes thinking tokens (as the page states).
"""

from __future__ import annotations

import json
import time
from pathlib import Path

PRICE_SOURCE = "https://aistudio.google.com/docs/pricing (Gemini API pricing; read 2026-11-07)"
PRICES_PER_M = {  # model: (input USD / 1M tokens, output USD / 1M tokens incl. thinking)
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-3.5-flash-lite": (0.30, 2.50),
}
STOP_AT_USD = 2.00   # stop and report if spend would pass this (demo cap is USD 3)


class SpendCapReached(RuntimeError):
    pass


class SpendLedger:
    def __init__(self, path: Path, run_id: str):
        self.path = path
        self.run_id = run_id
        path.parent.mkdir(parents=True, exist_ok=True)

    def total_usd(self) -> float:
        if not self.path.exists():
            return 0.0
        return sum(json.loads(line)["usd"] for line in self.path.read_text().splitlines() if line.strip())

    def check(self, projected_next_usd: float = 0.002) -> None:
        total = self.total_usd()
        if total + projected_next_usd > STOP_AT_USD:
            raise SpendCapReached(f"spend {total:.4f} USD + next call would pass the {STOP_AT_USD} USD stop line")

    def record(self, model: str, usage, purpose: str) -> dict:
        in_price, out_price = PRICES_PER_M[model]
        prompt = getattr(usage, "prompt_token_count", 0) or 0
        cand = getattr(usage, "candidates_token_count", 0) or 0
        thoughts = getattr(usage, "thoughts_token_count", 0) or 0
        usd = prompt * in_price / 1e6 + (cand + thoughts) * out_price / 1e6
        row = {
            "ts": time.time(), "run_id": self.run_id, "purpose": purpose, "model": model,
            "prompt_tokens": prompt, "output_tokens": cand, "thinking_tokens": thoughts,
            "input_usd_per_1m": in_price, "output_usd_per_1m": out_price,
            "usd": round(usd, 8), "price_source": PRICE_SOURCE,
        }
        with self.path.open("a") as f:
            f.write(json.dumps(row) + "\n")
        return row
