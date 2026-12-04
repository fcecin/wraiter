"""needs: lists what the reader of the text must be told, with no look at the draft.

A model gets the form of the text (a file of forms/), the goal and the knowledge of the
reader, the facts of the subject (the option `facts`: files such as a spec, the code or the
diff), and the headings of the text, which give its scope. It does not get the sentences of
the draft, so the choices of the draft do not steer it. It adds `needs`, the same list, to
each record: [{"id", "need", "why"}]. With WRAITER_NEEDS_SAMPLES=N, it asks N times and
keeps each need of each answer, so that a need that one answer misses does not cost a
sentence that serves it.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import ask, setting  # noqa: E402

FORMS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "forms")

SYSTEM = ("You decide what a text must tell its reader. You get the form of the text, its reader, "
          "the facts of its subject and its scope. You do not see the text. You have no tools.")

TASK = """The form of the text: {name}.
- Its reader: {reader}. The reader knows {knows}.
- The goal of the reader: {goal}.
- Its level of detail: {detail}.
- Its teaching: {teaching}.
- What this form must give: {needed}.
- What this form leaves out: {leave_out}.

The scope of the text, from its headings:
{scope}

===== the facts of the subject =====
{facts}

List the needs of this reader: each thing that this text must tell the reader, in this form and in this scope.

A fact is a need only when the reader, with this goal and in this form, does something different without it: the reader writes or does something else, makes another choice, or meets a failure. A fact that is true, or interesting, or that the author knows, is not a need for that reason. A fact that the reader already knows is not a need. A fact that follows from another need is not a separate need. A fact of a kind that this form leaves out is not a need, even when it is in the facts.

For each need, say the fact itself, and what the reader does with it or what goes wrong without it.

Answer with one JSON object and nothing else:
{{"needs": [{{"id": "N1", "need": "...", "why": "..."}}]}}
"""


def form(name):
    """The profile of the form `name`, from forms/NAME.json."""
    with open(os.path.join(FORMS, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)


READ_BEFORE = """

===== the texts that the reader read before this text =====
{texts}

The reader knows what these texts tell. A fact that they tell is not a need of this text, unless this form must give it again: a reference item must be complete on its own."""


def run(records, form_name, knows, facts, goal=None, read_before=()):
    records = list(records)
    profile = form(form_name)
    scope = "\n".join(r["text"] for r in records if r["kind"] in ("title", "heading")) or "(no headings)"
    text = "\n\n".join(f"----- {os.path.basename(p)} -----\n{open(p, encoding='utf-8').read()}" for p in facts)
    task = TASK.format(**{**profile, "goal": goal or profile["goal"]}, knows=knows, scope=scope, facts=text)
    if read_before:
        from components.restatements import text_of
        task = task.replace("\n\nList the needs of this reader", READ_BEFORE.format(texts="\n\n".join(
            f"----- {os.path.basename(p)} -----\n{text_of(p)}" for p in read_before)) + "\n\nList the needs of this reader", 1)
    needs = []
    for n in range(int(setting("WRAITER_NEEDS_SAMPLES", "1"))):  # more samples: fewer needs missed
        sample = task if n == 0 else task + f"\n\n(sample {n + 1})"
        for x in ask(SYSTEM, sample, "judge").get("needs", []):
            needs.append({**x, "id": f"N{len(needs) + 1}"})
    print(f"needs: {len(needs)} for the form {form_name}", file=sys.stderr, flush=True)
    for r in records:
        r["needs"] = needs
        yield r


if __name__ == "__main__":
    import argparse
    from pipe import cli
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", required=True)
    ap.add_argument("--knows", required=True)
    ap.add_argument("--facts", action="append", required=True)
    ap.add_argument("--goal")
    a = ap.parse_args()
    cli(lambda rs: run(rs, a.form, a.knows, a.facts, a.goal))
