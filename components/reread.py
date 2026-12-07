"""reread: takes a proposal that `limit` passed as the text of the block, and reads it again.

The reader reads the new text with its knowledge before the block, and `reading` becomes the
reading of the new text. Each accepted proposal goes into the list `log` of the block.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components import read  # noqa: E402
from reading_compiler import DEFAULT_READER_KNOWS  # noqa: E402


def one(r, state, doc, knows=DEFAULT_READER_KNOWS, read_before=()):
    if r.get("limited") or r.get("unchanged"):
        return r
    p = r["proposal"]
    r.setdefault("log", []).append({"round": r.get("round", 0), "old": r.get("current", r["text"]),
                                    "new": p["block"], "stumbles": p["stumbles"], "changes": p["changes"]})
    r["current"] = p["block"]
    return read.one(r, r["reading"]["state_before"], doc, knows=knows, read_before=read_before)
