"""limit: refuses a proposal that changes a link, that is empty, or that grows too much.

It sets `limited` to the reason, or removes it when the proposal passes. With
WRAITER_MAX_GROWTH, a proposal longer than that factor times its block is refused. With no
WRAITER_MAX_GROWTH, the length has no limit.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import setting  # noqa: E402


def links(text):
    return sorted(re.findall(r"\]\(([^)]*)\)", text))


def one(r, state, doc):
    new, old = r["proposal"]["block"], r.get("current", r["text"])
    growth = setting("WRAITER_MAX_GROWTH")
    if not new or links(new) != links(old):
        r["limited"] = "the writer changed a link or gave no block"
    elif growth and len(new) > float(growth) * len(old):
        r["limited"] = f"the new block is more than {growth} times as long as the old block"
    else:
        r.pop("limited", None)
    return r
