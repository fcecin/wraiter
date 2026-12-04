"""retract: removes each sentence that serves no need, and writes its block again.

For a block with `sentences`, it adds `current`, the block with only the sentences that have
a need in `serves`, and `retracted`, the ids of the others. A list item with no sentence left
goes. A sentence with no `serves` field stays, because nothing judged it. A kept sentence
with `repaired` is written with that text. A sentence cut as a repeat of another sentence
(`repeats`) stays when that other sentence is cut too, so that a fact does not go with both. It writes again
only paragraphs and lists: the text of a table or a definition is not the form that the
source file has.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.sentences import items  # noqa: E402


def keep_one_of_each_repeat(records):
    """A sentence that is cut because another sentence tells it stays when that other sentence is cut too."""
    by_id = {s["id"]: s for r in records for s in r.get("sentences", [])}
    cut = lambda s: "serves" in s and not s["serves"]
    changed = True
    while changed:
        changed = False
        for s in by_id.values():
            other = by_id.get(s.get("repeats", ""))
            if cut(s) and other is not None and cut(other) and "restates" not in s:
                s["serves"], s["why"] = ["kept: the sentence that it repeats was cut"], s.get("why", "")
                changed = True


def run(records):
    records = list(records)
    keep_one_of_each_repeat(records)
    for r in records:
        gone = [s for s in r.get("sentences", []) if "serves" in s and not s["serves"]]
        if r["kind"] not in ("paragraph", "list"):
            gone = []
        mended = r["kind"] in ("paragraph", "list") and any("repaired" in x for x in r.get("sentences", []))
        if not gone and not mended:
            r.pop("current", None)
            r.pop("retracted", None)
        if gone or mended:
            ids = {s["id"] for s in gone}
            parts = []
            for i, (mark, _) in enumerate(items(r)):
                kept = [s.get("repaired", s["text"]) for s in r["sentences"] if s["item"] == i and s["id"] not in ids]
                if kept:
                    parts.append(mark + " ".join(kept))
            r["current"] = "\n".join(parts)
            r["retracted"] = sorted(ids, key=lambda x: int(x[1:]))
        yield r


if __name__ == "__main__":
    from pipe import cli
    cli(run)
