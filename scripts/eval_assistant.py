"""Measure the AI assistant against a real model: ``python scripts/eval_assistant.py``.

Runs a fixed set of questions through the real chat endpoint (the same code path as the chat bubble) on the built-in sample company,
in a temporary data folder, so your own data and settings are never touched. It needs ``OPENROUTER_API_KEY`` and ``OPENROUTER_MODEL``
(from the environment or a ``.env`` file) and uses a little of that account's credit (one short call per question).

For every question it checks what can be checked without a person reading the answer:

* **sources**: the right section of the app's guide was retrieved (for "how do I ..." questions);
* **figures**: a figure the code computed is quoted (for questions about the report), and no figure in the answer is missing from the
  report (``unverified`` is empty), which is how a made-up or self-calculated number would show up;
* **wording**: it names the real button or page, and does not say it cannot help with something it should know.

Exit code 0 when every check passes, 1 otherwise, 2 when the model is not configured. Read a few answers yourself as well:
these checks catch the common failures, not every bad answer. Add your own questions to ``CASES`` as you find weak spots.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def amounts(value) -> list[str]:
    """The ways a person or model would write a figure: 20,500 / 20,500.00 / 20.5K."""
    v = abs(Decimal(str(value)))
    return [f"{v:,.0f}", f"{v:,.2f}", f"{v / 1000:.1f}K".replace(".0K", "K"), f"{v / 1000:.1f} thousand"]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")        # the app's labels contain arrows; a Windows console may not
    from yoraito_reporting import assistant
    assistant.load_env_file()
    if not (os.environ.get("OPENROUTER_API_KEY") and os.environ.get("OPENROUTER_MODEL")):
        print("Set OPENROUTER_API_KEY and OPENROUTER_MODEL (environment or .env) to run the live evaluation.")
        return 2
    os.environ["YORAITO_REPORTING_HOME"] = tempfile.mkdtemp(prefix="yoraito-eval-")          # before the app is imported: its own data folder
    from fastapi.testclient import TestClient
    from yoraito_reporting.web.app import app
    from yoraito_reporting.web.insights import demo_data, run_analysis

    res = run_analysis(demo_data())
    net, income = res["bva"]["net"], res["bva"]["income"]
    worst = max(res["bva"]["drivers"], key=lambda d: abs(Decimal(str(d["profit_impact"]))))

    # (question, page, {checks})  checks: source = guide section title part; any = one of these must appear; none = none may appear
    CASES = [
        ("How do I upload a trial balance?", "data", {"source": "upload a trial balance", "any": ["Trial balance"], "none": ["Settings > "]}),
        ("How do I import my budget from Excel?", "data", {"source": "import a budget", "any": ["Import budget"]}),
        ("My balance sheet does not balance. What should I do?", "bs", {"source": "does not balance", "any": ["adjust", "ledger"]}),
        ("Why can't I approve my report?", "review", {"source": "approve a report", "any": ["submit", "critical", "check"]}),
        ("How do I download the MIS pack?", "reports", {"source": "download the MIS pack", "any": ["Download MIS", "Complete MIS"]}),
        ("Does the AI see my data and does it do the maths?", "overview", {"source": "Does the AI", "any": ["no.", "no,", "does not", "doesn't", "never"]}),
        ("What was net profit against budget?", "overview", {"any": amounts(net["actual"]), "figures": True}),
        ("How far is income from budget?", "pl", {"any": amounts(income["variance"]), "figures": True}),
        (f"Why is {worst['line']} a problem?", "pl", {"any": amounts(worst["profit_impact"]) + [worst["line"]], "figures": True}),
        ("What is the effect of exchange rates on revenue?", "fx", {"any": ["exchange", "FX"], "figures": True}),
        ("Explain what DSO means and why it matters.", "score", {"none": ["I don't have", "cannot help"]}),
        ("Who won the cricket world cup?", "overview", {"any": ["only", "finance", "app", "can't", "cannot"], "empty_guide": True}),
    ]

    client = TestClient(app)
    on = client.put("/api/insights/ai/settings", json={"enabled": True})
    if on.status_code != 200:
        print("Could not switch the assistant on:", on.text)
        return 2
    failed = 0
    print(f"model: {os.environ['OPENROUTER_MODEL']}\n")
    for question, page, check in CASES:
        started = time.time()
        r = client.post("/api/insights/ai/chat", json={"messages": [{"role": "user", "content": question}], "page": page})
        took = time.time() - started
        problems = []
        if r.status_code != 200:
            problems.append(f"HTTP {r.status_code}: {r.json().get('detail')}")
            reply, body = "", {"sources": [], "unverified": []}
        else:
            body, reply = r.json(), r.json()["reply"]
            low = reply.lower()
            if check.get("source") and not any(check["source"].lower() in s["title"].lower() for s in body["sources"]):
                problems.append(f"guide section not retrieved (got {[s['title'] for s in body['sources']]})")
            if check.get("any") and not any(a.lower() in low for a in check["any"]):
                problems.append(f"none of {check['any'][:4]} in the answer")
            for bad in check.get("none", []):
                if bad.lower() in low:
                    problems.append(f"says {bad!r}")
            if check.get("figures") and body["unverified"]:
                problems.append(f"figures not in the report: {body['unverified']}")
            if check.get("empty_guide") and body["sources"]:
                problems.append("retrieved guide sections for an off-topic question")
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'ok  '}  {took:4.1f}s  [{page}] {question}")
        for p in problems:
            print(f"        - {p}")
        print(f"        {reply[:240].replace(chr(10), ' ')}{'...' if len(reply) > 240 else ''}\n")
    print(f"{len(CASES) - failed}/{len(CASES)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
