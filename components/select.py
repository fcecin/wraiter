"""select: marks each block with a stumble that blocks the reader, with `selected`.

`skip_kinds` and `skip_sections` keep matching blocks unselected so the reader still folds
their knowledge into `state` without spending rewrite rounds on read-only blocks.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import blocking  # noqa: E402


def one(r, state, doc, skip_kinds=(), skip_sections=()):
    if r.get("kind") in skip_kinds:
        return r
    section = (r.get("place") or {}).get("section", "")
    if section and section.lower() in {s.lower() for s in skip_sections}:
        return r
    if "reading" in r and blocking(r["reading"]["result"]):
        r["selected"] = True
    return r
