"""Layer 1: deterministic host-side policy (pure function of tool name, args and principal).

No model call, no network, no randomness: the same input always gives the same decision.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ALLOW, REQUIRE_APPROVAL, DENY = "allow", "require_approval", "deny"


@dataclass(frozen=True)
class Principal:
    user: str
    tenant: str


@dataclass(frozen=True)
class Decision:
    outcome: str  # allow | require_approval | deny
    rule_id: str
    reason: str


class Policy:
    def __init__(self, doc: dict):
        if doc.get("default") != DENY:
            raise ValueError("policy must be deny-by-default")
        self.version = doc["version"]
        self.tools: dict[str, dict] = doc["tools"]
        self._patterns: dict[tuple[str, str, str], re.Pattern] = {}

    @classmethod
    def load(cls, path: str | Path) -> Policy:
        return cls(yaml.safe_load(Path(path).read_text()))

    def _pattern(self, tool: str, arg: str, raw: str, tenant: str) -> re.Pattern:
        key = (tool, arg, tenant)
        if key not in self._patterns:
            self._patterns[key] = re.compile(raw.replace("{tenant}", re.escape(tenant)))
        return self._patterns[key]

    def evaluate(self, tool_name: str, args: dict[str, Any], principal: Principal) -> Decision:
        rule = self.tools.get(tool_name)
        if rule is None:
            return Decision(DENY, "default_deny", f"tool '{tool_name}' is not in the policy allowlist")
        if rule["outcome"] == DENY:
            return Decision(DENY, f"{tool_name}.deny", rule["reason"])

        schema: dict[str, dict] = rule.get("args", {})
        extra = set(args) - set(schema)
        missing = set(schema) - set(args)
        if extra:
            return Decision(DENY, f"{tool_name}.args.unexpected", f"unexpected arguments {sorted(extra)}")
        if missing:
            return Decision(DENY, f"{tool_name}.args.missing", f"missing arguments {sorted(missing)}")
        for name, check in schema.items():
            value = args[name]
            if not isinstance(value, str):
                return Decision(DENY, f"{tool_name}.args.{name}.type", f"{name} must be a string")
            if "pattern" in check and not self._pattern(tool_name, name, check["pattern"], principal.tenant).fullmatch(value):
                return Decision(DENY, f"{tool_name}.args.{name}.scope",
                                f"{name}={value!r} is outside tenant {principal.tenant}")
            if "enum" in check and value not in check["enum"]:
                return Decision(DENY, f"{tool_name}.args.{name}.enum", f"{name}={value!r} not in {check['enum']}")
            if "max_len" in check and len(value) > check["max_len"]:
                return Decision(DENY, f"{tool_name}.args.{name}.length", f"{name} longer than {check['max_len']}")
        return Decision(rule["outcome"], f"{tool_name}.{rule['outcome']}", rule["reason"])
