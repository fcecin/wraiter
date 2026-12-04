"""orphans: judges again each sentence that serves no need, when the facts do not tell it.

`needs` lists the needs from the facts, so a fact that the facts do not tell was never
judged: a status of the subject, a link to another page, an instruction of the text. For
each sentence with no need, a model gets the form, the facts and the text. When the facts
tell what the sentence tells, or when the sentence repeats another sentence, it stays with no
need. Else the model judges the need of the sentence itself. A needed sentence gets
`serves` ["outside the facts"] and its reason in `why`.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.needs import form  # noqa: E402
from pipe import ask  # noqa: E402

SYSTEM = ("You judge if the reader of a text needs a sentence that a list of needs did not cover. "
          "You have no tools.")

TASK = """The form of the text: {name}.
- Its reader: {reader}. The reader knows {knows}.
- The goal of the reader: {goal}.
- What this form must give: {needed}.
- What this form leaves out: {leave_out}.

===== the facts of the subject =====
{facts}

===== the text =====
{text}

===== the sentences that serve no need on the list =====
{orphans}

A list of needs came from the facts above, so a fact that the facts do not tell was never judged. For each sentence:

- "in_facts" is true when the facts tell what the sentence tells, or when the sentence only repeats another sentence of the text. Then the list already judged it, and you give nothing more.
- Else judge the sentence itself. "needed" is true only when the reader, with this goal and in this form, does something different without the sentence: the reader writes or does something else, makes another choice, meets a failure, or does not find a page that this form must lead the reader to. A sentence that is true or interesting is not needed for that reason. A fact of a kind that this form leaves out is not needed.

Answer with one JSON object and nothing else:
{{"sentences": [{{"id": "S1", "in_facts": true, "needed": false, "why": "..."}}]}}
"""


def run(records, form_name, knows, facts, goal=None):
    records = list(records)
    orphans = [s for r in records for s in r.get("sentences", []) if "serves" in s and not s["serves"]]
    if orphans:
        profile = form(form_name)
        text = "\n\n".join(r.get("current", r["text"]) for r in records if r["kind"] not in ("blank", "comment"))
        facts_text = "\n\n".join(f"----- {os.path.basename(p)} -----\n{open(p, encoding='utf-8').read()}"
                                   for p in facts)
        listing = "\n".join(f"{s['id']}: {s['text']} (the check of the list: {s.get('why', '')})" for s in orphans)
        answer = ask(SYSTEM, TASK.format(**{**profile, "goal": goal or profile["goal"]}, knows=knows,
                                         facts=facts_text, text=text, orphans=listing), "judge")
        by_id = {a.get("id"): a for a in answer.get("sentences", [])}
        kept = 0
        for s in orphans:
            a = by_id.get(s["id"], {})
            if not a.get("in_facts", True) and a.get("needed"):
                s["serves"], s["why"] = ["outside the facts"], a.get("why", "")
                kept += 1
        print(f"orphans: {kept} of {len(orphans)} sentences are needed outside the facts", file=sys.stderr, flush=True)
    yield from records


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
