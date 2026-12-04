"""rounds: runs a writer and the reader on a block with `selected`, until the reader reads it.

It runs its steps (for example propose, limit and reread) again while the reading of the
block has a blocking stumble, at most WRAITER_ROUNDS times (2 by default). It stops when
`limit` refuses a proposal. It adds to `log` the stumbles that stay open. rounds has no
command form, because its options are other components.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import blocking  # noqa: E402
from pipe import setting  # noqa: E402


def one(r, state, doc, steps):
    if not r.get("selected"):
        return r
    log = r.setdefault("log", [])
    for n in range(int(setting("WRAITER_ROUNDS", "2"))):
        r["round"] = n
        for step in steps:
            run, options = step if isinstance(step, tuple) else (step, {})
            r = run(r, state, doc, **options)
        if r.get("limited"):
            log.append({"round": n, "kept": r["limited"], "stumbles": r["proposal"]["stumbles"]})
            break
        if not blocking(r["reading"]["result"]):
            break
    still = blocking(r["reading"]["result"])
    if still:
        log.append({"open": still, "text": r.get("current", r["text"])})
    return r
