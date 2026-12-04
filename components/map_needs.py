"""map_needs: finds the need that each sentence serves.

A model gets the list `needs` and each sentence of the text in order, with its section and
the kind of its block, and a mark for each code block, so that it sees the structure. For
each sentence it gives the needs that the sentence serves, and why. It adds `serves` and
`why` to each sentence. A need that no sentence serves is a gap. `gaps`, the list of the ids
of those needs, goes on each record.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import ask  # noqa: E402

SYSTEM = ("You check a text against a fixed list of what its reader needs. You do not add needs to "
          "the list and you do not change it. You have no tools.")

TASK = """===== what the reader needs =====
{needs}

===== the sentences of the text, in order =====
{sentences}

For each sentence, give the ids of the needs that it serves.

A sentence serves a need when it tells the reader that need or a part of it, or when the reader cannot understand a sentence that tells a need without it. A sentence that tells something that is not on the list serves no need, even when it is true and close to a need. Judge each sentence by what it adds to the other sentences. When all that a sentence tells of the needs is told by another sentence too, it serves no need, even when it also tells things that are not on the list: name the sentence that already tells it. Of two sentences that tell the same need, keep the one that tells it with less that is not on the list. A sentence that only says what the next sentences are about serves no need when its heading already says it. But a sentence that leads into the block after it (a list, a table or code), so that the reader knows what that block is or what to do with it, serves the needs of that block. A step of a list of steps serves the need of the task that the steps do, because the reader does the steps in order, and a missing step breaks the task.

Answer with one JSON object and nothing else:
{{"sentences": [{{"id": "S1", "serves": ["N1"], "why": "..."}}, {{"id": "S2", "serves": [], "repeats": "S1", "why": "..."}}]}}

Give "repeats" only for a sentence that serves no need because another sentence of the text already tells it.
"""


def run(records):
    records = list(records)
    needs = next((r["needs"] for r in records if "needs" in r), [])
    lines = []
    for r in records:
        if r["kind"] == "code":
            lines.append(f"    [a code block of {r['text'].count(chr(10)) - 1} lines]")
        for s in r.get("sentences", []):
            kind = {"list": "list item", "table": "table row"}.get(r["kind"], r["kind"])
            lines.append(f"{s['id']} ({kind}, section {r['place'].get('section') or 'top'}): {s['text']}")
    answer = ask(SYSTEM, TASK.format(needs=json.dumps(needs, indent=1), sentences="\n".join(lines)), "judge")
    by_id = {a.get("id"): a for a in answer.get("sentences", [])}
    served = set()
    for r in records:
        for s in r.get("sentences", []):
            a = by_id.get(s["id"], {})
            s["serves"], s["why"] = a.get("serves", []), a.get("why", "")
            if a.get("repeats") and not s["serves"]:
                s["repeats"] = a["repeats"]
            served.update(s["serves"])
    gaps = [n["id"] for n in needs if n["id"] not in served]
    print(f"map_needs: {sum(1 for r in records for s in r.get('sentences', []) if not s['serves'])} "
          f"sentences serve no need, {len(gaps)} gaps", file=sys.stderr, flush=True)
    for r in records:
        r["gaps"] = gaps
        yield r


if __name__ == "__main__":
    from pipe import cli
    cli(run)
