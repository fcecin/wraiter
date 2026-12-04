"""sentences: cuts each paragraph and each list of a text into sentences.

It adds `sentences` to each block of the kinds paragraph and list: a list of
{"id", "item", "text"}. `id` is unique in the text (S1, S2, ...). `item` is the number of
the list item that the sentence is in (0 for a paragraph). `retract` uses the two to write
the block again. A sentence ends at ".", "!" or "?" before a space and a capital letter,
a mark of code or a quote.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

KINDS = ("paragraph", "list")
MARK = re.compile(r"^(\s*(?:[-*]|\d+\.)\s+)")
END = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"'(\[*_])")


def items(r):
    """The items of the block: [(mark, text)]. A paragraph is one item with no mark."""
    if r["kind"] == "paragraph":
        return [("", " ".join(l.strip() for l in r["text"].split("\n")))]
    out = []
    for line in r["text"].split("\n"):
        m = MARK.match(line)
        if m or not out:
            out.append((m.group(1) if m else "", line[m.end():].strip() if m else line.strip()))
        else:
            out[-1] = (out[-1][0], out[-1][1] + " " + line.strip())
    return out


def run(records):
    n = 0
    for r in records:
        if r["kind"] in KINDS:
            r["sentences"] = []
            for i, (_, text) in enumerate(items(r)):
                for s in END.split(text):
                    if s.strip():
                        n += 1
                        r["sentences"].append({"id": f"S{n}", "item": i, "text": s.strip()})
        yield r


if __name__ == "__main__":
    from pipe import cli
    cli(run)
