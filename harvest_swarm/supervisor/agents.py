"""language-model adapters for the strategic supervisor.

both adapters send the same prompt and return raw text that `parse_reply`
turns into a directive; the supervisor validates it before applying it.
this file only matters for the llm modes, so it is hashed into the cache keys
of those runs alone (harvest_swarm/experiments.py).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time


PROMPT = """You are the harvest supervisor for a wheat field in Sonora. Fast control (collision avoidance,
paths, cart dispatch) is automatic; you only make strategic decisions every 15 minutes.
Choose exactly ONE tool and reply with ONLY a JSON object:
{{"tool": "<name>", "args": {{...}}, "why": "<one sentence>"}}
Tools (argument types are strict):
- reassign_zone: move the last part of one combine's remaining route to another combine.
  args: {{"from": one of {hids}, "to": a different one of {hids}, "fraction": number between 0.1 and 1.0}}
  example: {{"tool": "reassign_zone", "args": {{"from": "{h0}", "to": "{h1}", "fraction": 0.5}}, "why": "..."}}
- set_policy: change how carts are dispatched. args: {{"name": one of {policies}}}
- add_cart: call one standby grain cart (arrives in about 20 minutes). args: {{}}
- noop: change nothing. args: {{}}
Only combines (ids starting with H) harvest; carts (ids starting with C) only haul grain.
Goal: minimise total cost J in MXN (machine time, combine idle time, fuel, labour, soil compaction,
lost crop) and finish before the weather deadline if there is one. Never exceed the budget.
Current telemetry: {state}"""


def parse_reply(text: str) -> dict | None:
    """pull the first json object with a 'tool' key out of an agent reply."""
    try:
        obj = json.loads(text)
        if isinstance(obj, dict) and isinstance(obj.get("result"), dict):
            obj = obj["result"]                  # openclaw agent --json envelope
        payloads = obj.get("payloads") if isinstance(obj, dict) else None
        if payloads:
            text = " ".join(str(p.get("text", p)) if isinstance(p, dict) else str(p) for p in payloads)
        elif isinstance(obj, dict) and "tool" in obj:
            return obj
    except (json.JSONDecodeError, AttributeError):
        pass
    depth, start = 0, -1
    for i, ch in enumerate(text):
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth:
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                    if isinstance(obj, dict) and "tool" in obj:
                        return obj
                except json.JSONDecodeError:
                    continue
    return None


class NemoClawAgent:
    """one scripted turn of an openclaw agent inside a nemoclaw sandbox."""

    def __init__(self, sandbox: str | None = None, timeout_s: int = 300):
        self.sandbox = sandbox or os.environ.get("NEMOCLAW_SANDBOX_NAME", "harvest-supervisor")
        self.timeout = timeout_s
        self.binary = shutil.which("nemoclaw") or shutil.which("nemoclaw", path=os.path.expanduser("~/.local/bin"))
        self.turn = 0

    def available(self) -> bool:
        return self.binary is not None

    def ask(self, prompt: str) -> tuple[str, float]:
        # a fresh session per turn: each turn carries the full state, so history only fills the context
        self.turn += 1
        session = f"harvest-{os.getpid()}-{time.time_ns()}-{self.turn}"
        t0 = time.perf_counter()
        out = subprocess.run([self.binary, self.sandbox, "agent", "--session-id", session, "--json",
                              "--timeout", str(self.timeout), "-m", prompt],
                             capture_output=True, text=True, timeout=self.timeout + 30)
        if out.returncode != 0 and '"payloads"' not in out.stdout:
            raise RuntimeError(f"nemoclaw exit {out.returncode}: {out.stderr[-300:]}")
        return out.stdout, time.perf_counter() - t0


class LocalLLMAgent:
    """development harness: the same prompt, parser and validator against a local
    ollama model, without the openshell sandbox. not the bonus integration; it
    measures what an llm supervisor changes while the sandbox is not set up."""

    def __init__(self, model: str | None = None, url: str = "http://127.0.0.1:11434/api/chat", timeout_s: int = 120):
        self.model = model or os.environ.get("SUPERVISOR_MODEL", "qwen2.5:7b-instruct")
        self.url = url
        self.timeout = timeout_s

    def available(self) -> bool:
        import urllib.request
        try:
            with urllib.request.urlopen(self.url.replace("/api/chat", "/api/tags"), timeout=3) as r:
                return self.model in r.read().decode()
        except Exception:
            return False

    def ask(self, prompt: str) -> tuple[str, float]:
        import urllib.request
        body = json.dumps({"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False,
                           "format": "json", "options": {"temperature": 0, "seed": 0}}).encode()
        t0 = time.perf_counter()
        req = urllib.request.Request(self.url, data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            out = json.loads(r.read().decode())
        return out["message"]["content"], time.perf_counter() - t0
