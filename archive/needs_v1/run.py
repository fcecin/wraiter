#!/usr/bin/env python3
"""The first form of `wraiter.py needs` (commit 40580c0), kept so that the bench can compare
with it: map_needs with no rules for the structure of the text, and no orphans step.

    archive/needs_v1/run.py --in TEXT --out NEW_TEXT --form FORM --facts FILE ... [--reader-knows TEXT]
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
import agents  # noqa: E402
from archive.needs_v1 import map_needs  # noqa: E402
from components import apply, needs, needs_report, parse, retract, sentences  # noqa: E402
from pipe import pipeline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--form", required=True)
    ap.add_argument("--facts", action="append", required=True)
    ap.add_argument("--reader-knows", required=True)
    ap.add_argument("--effort", default="high")
    a = ap.parse_args()
    os.environ["WRAITER_EFFORT"] = a.effort
    html = a.input.endswith(".html")
    stages = [sentences.run, (needs.run, {"form_name": a.form, "knows": a.reader_knows, "facts": a.facts}),
              map_needs.run]
    if not html:
        stages += [retract.run, (apply.run, {"out": a.out})]
    stages.append((needs_report.run, {"out": a.out + ".needs.md", "form_name": a.form, "name": a.input}))
    for _ in pipeline(parse.run(a.input), *stages):
        pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed: {e}", file=sys.stderr)
        sys.exit(3)
