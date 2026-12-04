"""trim: cuts the parts of a kept sentence that serve none of its needs.

`map_needs` judges whole sentences, so a sentence that tells a need keeps each other part
that it has: the mechanism behind an effect that the reader sees, a part that tells again
what another sentence tells, a filler. A writer gets the needs, and each kept sentence with
the needs that it serves, and gives a shorter form that keeps all that tells those needs and
drops the rest. The short form adds no fact and keeps each mark of code. A form that is not
shorter is dropped. A kept sentence gets its short form in `repaired`, so `retract` and
`apply_html` write it. Run `retract` again after this component.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import ask  # noqa: E402
from premise import PREMISE  # noqa: E402

SYSTEM = PREMISE + "You cut the parts of sentences that their reader does not need. You have no tools."

TASK = """===== what the reader needs =====
{needs}

===== the kept sentences, each with the needs that it serves =====
{sentences}

For each sentence that has a part that serves none of its needs, give a shorter form of the sentence that keeps all that tells those needs, and drops that part. Such a part is, for example, the mechanism behind an effect that the reader sees but does not use, a part that tells again what another sentence tells, or a word or a clause that adds nothing.

The short form says the same thing to the reader: a reader of the short form believes all that a reader of the long form believes about what it serves, and nothing more. A word that sets the weight of a claim (that it is all that is needed, that it is the only way, that it holds always) is part of the claim. The short form adds no fact, keeps each mark of code, keeps each credit to a source, and reads as one plain sentence. Give nothing for a sentence whose each part serves a need.

Answer with one JSON object and nothing else:
{{"sentences": [{{"id": "S1", "short": "...", "dropped": "..."}}]}}
"""


def run(records):
    records = list(records)
    needs = next((r["needs"] for r in records if "needs" in r), [])
    kept = [s for r in records if r.get("kind") in ("paragraph", "list")
            for s in r.get("sentences", []) if s.get("serves") and s["serves"] != ["needed by the text"]]
    if kept and needs:
        listing = "\n".join(f"{s['id']} [{', '.join(s['serves'])}]: {s.get('repaired', s['text'])}" for s in kept)
        answer = ask(SYSTEM, TASK.format(needs=json.dumps(needs, indent=1), sentences=listing), "writer")
        by_id = {s["id"]: s for s in kept}
        n = 0
        for a in answer.get("sentences", []):
            s, short = by_id.get(a.get("id")), (a.get("short") or "").strip()
            old = s.get("repaired", s["text"]) if s else ""
            if s and short and len(short.split()) < len(old.split()) and old.count("`") == short.count("`"):
                s["repaired"], s["trimmed"] = short, a.get("dropped", "")
                n += 1
        print(f"trim: {n} sentences trimmed", file=sys.stderr, flush=True)
    yield from records


if __name__ == "__main__":
    from pipe import cli
    cli(run)
