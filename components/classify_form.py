"""classify_form: picks the form of each page (a file of forms/), from the start of the page.

A model gets the forms, each with its reader and goal, and the title and the start of the
page, and names the form. It adds `form` to each plan record. A page whose answer is not a
form gets "reference".
"""
import json
import pathlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components import parse  # noqa: E402
from components.needs import FORMS, form  # noqa: E402
from pipe import ask  # noqa: E402

TASK = """These are the forms of technical text, each with its reader and the goal of that reader:
{forms}

Here is the start of a page:
{page}

Which form is this page? Answer with one JSON object and nothing else: {{"form": "NAME"}}"""


def start(path, limit=2500):
    if path.endswith(".html"):
        text = "\n\n".join(r["text"] for r in parse.run(path) if r["kind"] not in ("blank", "comment", "code"))
    else:
        text = pathlib.Path(path).read_text(encoding="utf-8")
    return text[:limit]


def run(records):
    names = sorted(p.stem for p in pathlib.Path(FORMS).glob("*.json"))
    listing = "\n".join(f"- {n}: for {form(n)['reader']}; goal: {form(n)['goal']}" for n in names)
    for r in records:
        if r.get("kind") == "page" and "form" not in r:
            answer = ask("You sort technical texts by form. You have no tools.",
                         TASK.format(forms=listing, page=start(r["path"])), "judge")
            r["form"] = answer.get("form") if answer.get("form") in names else "reference"
            print(f"classify_form: {r['id']} is {r['form']}", file=sys.stderr, flush=True)
        yield r
