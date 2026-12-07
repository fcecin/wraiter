"""limit: refuses a proposal that changes a link, is empty, grows too much, or matches a forbidden pattern.

It sets `limited` to the reason, or removes it when the proposal passes. When the proposal
is identical to the current block, it sets `unchanged` so `reread` and `rounds` stop without
spending another model call. With WRAITER_MAX_GROWTH, a proposal longer than that factor
times its block is refused. With WRAITER_FORBID_REGEX, a proposal matching that pattern
outside link targets is refused.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import setting  # noqa: E402


def links(text):
    return sorted(re.findall(r"\]\(([^)]*)\)", text))


def strip_link_targets(text):
    return re.sub(r"\]\([^)]*\)", "]()", text)


def one(r, state, doc):
    new, old = r["proposal"]["block"], r.get("current", r["text"])
    r.pop("unchanged", None)
    if new == old:
        r.pop("limited", None)
        r["unchanged"] = True
        return r
    growth = setting("WRAITER_MAX_GROWTH")
    forbid = setting("WRAITER_FORBID_REGEX")
    if not new:
        r["limited"] = "the writer gave an empty block"
    elif links(new) != links(old):
        r["limited"] = (
            f"the writer changed a link target (must keep exact targets: {links(old)}; got: {links(new)})"
        )
    elif growth and len(new) > float(growth) * len(old):
        ratio = len(new) / max(1, len(old))
        r["limited"] = (
            f"the new block is {ratio:.2f}x as long as the old block (limit {growth}x); "
            "simplify instead of adding inline definitions"
        )
    elif forbid and re.search(forbid, strip_link_targets(new)):
        m = re.search(forbid, strip_link_targets(new))
        r["limited"] = f"the new block matched forbidden pattern {forbid!r} at {m.group(0)!r}"
    else:
        r.pop("limited", None)
    return r
