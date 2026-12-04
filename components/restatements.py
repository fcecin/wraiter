"""restatements: finds each sentence that tells again what another text already tells.

A model gets the sentences of the text and the texts of the option `against` (for example
the README, or the pages that the reader read before). For each sentence that tells a fact
that an earlier sentence of the same text, or one of those texts, already tells, in the same
or other words, it gives the place and a quote. The quote must be in that place, or the
match is dropped: a match is a claim of the model, and the check costs nothing. It adds
`restates` {"source", "quote"} to each sentence that restates.
"""
import json
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components import parse  # noqa: E402
from pipe import ask  # noqa: E402

THIS = "this text"

SYSTEM = ("You find the sentences of a text that tell again what the reader already got from another "
          "place. You have no tools.")

TASK = """===== the texts that the reader read before =====
{against}

===== the sentences of the text, in order =====
{sentences}

For each sentence of the text, find if one of the texts above, or an earlier sentence of this text, already tells the reader the same thing.

A sentence restates when a reader who read the other place learns nothing new from it: the same claim, rule, reason, example or list, in other words, in another order, or in a more general or a more specific form that adds no fact. A sentence that adds a fact that the other place does not tell (a name, a number, a condition, a consequence, a limit) does not restate, even when it is about the same subject. A heading and a link to the other place do not restate.

For each sentence that restates, give the place ("{this}" or the name of a text above) and a short quote of that place, copied exactly, that tells the same thing. Give nothing for the other sentences.

Answer with one JSON object and nothing else:
{{"restatements": [{{"id": "S1", "source": "...", "quote": "..."}}]}}
"""


def text_of(path):
    """The text of a file as the reader sees it: the blocks of an HTML page, or the file itself."""
    if path.endswith(".html"):
        return "\n\n".join(r["text"] for r in parse.run(path) if r["kind"] not in ("blank", "comment"))
    with open(path, encoding="utf-8") as f:
        return f.read()


def flat(text):
    return re.sub(r"\s+", " ", re.sub(r"[`*_]", "", text)).strip().lower()


def run(records, against=()):
    records = list(records)
    if not against:
        yield from records
        return
    sources = {os.path.basename(p): text_of(p) for p in against}
    sentences = [s for r in records for s in r.get("sentences", [])]
    own = " ".join(s["text"] for s in sentences)
    answer = ask(SYSTEM, TASK.format(
        against="\n\n".join(f"----- {name} -----\n{text}" for name, text in sources.items()),
        sentences="\n".join(f"{s['id']}: {s['text']}" for s in sentences), this=THIS), "judge")
    by_id = {s["id"]: s for s in sentences}
    found = dropped = 0
    for m in answer.get("restatements", []):
        s, quote = by_id.get(m.get("id")), m.get("quote", "")
        place = own if m.get("source") == THIS else sources.get(m.get("source"))
        if s is None or not quote or place is None or flat(quote) not in flat(place) or flat(quote) == flat(s["text"]) and m.get("source") == THIS:
            dropped += 1
            continue
        s["restates"] = {"source": m["source"], "quote": quote}
        found += 1
    print(f"restatements: {found} sentences restate, {dropped} matches dropped because the quote is not in its place",
          file=sys.stderr, flush=True)
    yield from records


if __name__ == "__main__":
    import argparse
    from pipe import cli
    ap = argparse.ArgumentParser()
    ap.add_argument("--against", action="append", required=True)
    a = ap.parse_args()
    cli(lambda rs: run(rs, a.against))
