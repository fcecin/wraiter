"""apply: writes the text again, with the current text of each block, to the option `out`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(records, out):
    records = list(records)
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(r.get("current", r["text"]) for r in records))
    yield from records
