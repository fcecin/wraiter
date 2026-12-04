"""recheck_cuts: repairs a kept sentence that a cut broke, or gives back the cut sentence.

A sentence can serve no need of the reader and still carry a kept sentence: the kept
sentence refers back to it ("it", "this", "these"), uses a term that it defined, or becomes
false or unclear without it. For each block that `retract` changed, a reader gets the old
block and the new block. For each break, it repairs the kept sentence with a change of a few
words that adds no fact (a connective that points back goes, a pronoun becomes its noun),
and the kept sentence gets `repaired`, its new text. When no such change fixes the block,
the cut sentence comes back: it gets `serves` ["needed by the text"]. Run `retract` again
after this component.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from premise import PREMISE  # noqa: E402
from pipe import ask  # noqa: E402

SYSTEM = (PREMISE + "You check that the removal of sentences from a text did not break the sentences that stay. "
          "You have no tools.")

TASK = """Each block below lost some sentences. A reader reads only the new block, and never sees the old one.

{blocks}

Find each break in the new blocks, and in the text just before and just after each block: a sentence that stays refers back to a removed sentence (by "it", "this", "they", "these", "so", "the same", or another word that points back), uses a term or a name that only a removed sentence introduced, or becomes false, unclear or out of place without it. A heading, or a sentence that leads into the block after it ("these rules:"), that is left with nothing to lead into is a break too: restore the removed sentences that it led into. A list that the reader takes as complete (the requirements, the steps, the options, the cases) is broken when one of its items is removed, because the list then tells the reader something false: restore the item. A removed sentence that is only true or useful is not a break.

Fix each break in one of two ways:
- "repair": give the new text of the sentence that stays, changed by a few words so that it stands alone: a word that points back goes, or becomes the noun that it stands for. The repair adds no fact, and keeps each mark of code.
- "restore": name the removed sentence that must come back, when no such small change fixes the break.
Prefer a repair.

Answer with one JSON object and nothing else:
{{"fixes": [{{"id": "S3", "fix": "repair", "text": "...", "why": "..."}}, {{"id": "S1", "fix": "restore", "why": "..."}}]}}
"""


def run(records):
    records = list(records)
    changed = [r for r in records if r.get("retracted")]
    if changed:
        text_of = lambda x: (x.get("current", x["text"]) if x.get("retracted") is not None else x["text"]) if x else "(nothing)"
        order = [x for x in records if x["kind"] not in ("blank", "comment")]
        parts = []
        for r in changed:
            i = order.index(r)
            before = text_of(order[i - 1]) if i > 0 else "(start of the text)"
            after = text_of(order[i + 1]) if i + 1 < len(order) else "(end of the text)"
            cut = [s for s in r["sentences"] if s["id"] in r["retracted"]]
            parts.append(f"----- block {r['id']} -----\njust before it:\n{before}\nold:\n{r['text']}\n"
                         f"new:\n{r['current'] or '(nothing)'}\njust after it:\n{after}\n"
                         "removed:\n" + "\n".join(f"{s['id']}: {s['text']}" for s in cut))
        answer = ask(SYSTEM, TASK.format(blocks="\n\n".join(parts)), "reader")
        fixes = {a.get("id"): a for a in answer.get("fixes", [])}
        back = mended = 0
        for r in changed:
            for s in r["sentences"]:
                f = fixes.get(s["id"])
                if not f:
                    continue
                if f.get("fix") == "restore" and s["id"] in r["retracted"]:
                    s["serves"], s["why"] = ["needed by the text"], f.get("why", "")
                    back += 1
                elif f.get("fix") == "repair" and s["id"] not in r["retracted"] and f.get("text"):
                    s["repaired"] = f["text"].strip()
                    mended += 1
        print(f"recheck_cuts: {mended} kept sentences repaired, {back} cut sentences given back", file=sys.stderr, flush=True)
    yield from records


if __name__ == "__main__":
    from pipe import cli
    cli(run)
