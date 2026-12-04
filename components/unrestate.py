"""unrestate: takes the need from each sentence that restates, when the form does not allow it.

A form with "repeats": "allowed" (a reference, whose items must each be complete) keeps its
restatements. In each other form, a sentence with `restates` gets `serves` [] and a `why`
that names the place that it repeats, so `retract` removes it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.needs import form  # noqa: E402


def run(records, form_name):
    allowed = form(form_name).get("repeats") == "allowed"
    for r in records:
        for s in r.get("sentences", []):
            if "restates" in s and not allowed:
                s["serves"] = []
                s["why"] = f"restates {s['restates']['source']}: \"{s['restates']['quote']}\""
        yield r


if __name__ == "__main__":
    import argparse
    from pipe import cli
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", required=True)
    a = ap.parse_args()
    cli(lambda rs: run(rs, a.form))
