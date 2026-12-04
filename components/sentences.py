"""sentences: cuts each paragraph, list, table and definition of a text into sentences.

In a table, each row after the first (the header) is an item. In a definition, only the
text after the term is cut: the term, for example a signature, is not a sentence. It adds
`sentences` to each block of these kinds: a list of
{"id", "item", "text"}. `id` is unique in the text (S1, S2, ...). `item` is the number of
the list item that the sentence is in (0 for a paragraph). `retract` uses the two to write
the block again. A sentence ends at ".", "!" or "?" before a space and a word, a mark of
code or a quote, except after an abbreviation with inner dots, such as "e.g." or "i.e.".
A sentence can start with a small letter, because a name such as a library name can.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

KINDS = ("paragraph", "list", "table", "definition")
MARK = re.compile(r"^(\s*(?:[-*]|\d+\.)\s+)")
END = re.compile(r"(?<=[.!?])\s+(?=[A-Za-z`\"'(\[*_])")
ABBREVIATION = re.compile(r"(?:^|\s)(?:[A-Za-z]\.){2,}$|(?:^|\s)(?:etc|vs|cf)\.$")


def split(text):
    """The sentences of `text`. A cut after an abbreviation is joined again."""
    out = []
    for part in END.split(text):
        if out and ABBREVIATION.search(out[-1]):
            out[-1] += " " + part
        else:
            out.append(part)
    return out


def items(r):
    """The items of the block: [(mark, text)]. A paragraph is one item with no mark."""
    if r["kind"] == "paragraph":
        return [("", " ".join(l.strip() for l in r["text"].split("\n")))]
    if r["kind"] == "table":
        return [("", line.strip()) for line in r["text"].split("\n")[1:] if line.strip()]
    if r["kind"] == "definition":
        term, _, body = r["text"].partition("\n")
        return [(term + "\n", body.removeprefix(": ").strip())]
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
                for s in split(text):
                    if s.strip():
                        n += 1
                        r["sentences"].append({"id": f"S{n}", "item": i, "text": s.strip()})
        yield r


if __name__ == "__main__":
    from pipe import cli
    cli(run)
