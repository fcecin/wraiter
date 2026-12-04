"""select: marks each block with a stumble that blocks the reader, with `selected`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import blocking  # noqa: E402


def one(r, state, doc):
    if "reading" in r and blocking(r["reading"]["result"]):
        r["selected"] = True
    return r
