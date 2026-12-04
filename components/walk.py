"""walk: runs steps on each text block in order, and carries the knowledge of the reader.

`run(records, steps)` gives each text block to each step, in order. A step is a function
`one(record, state, doc, **options)`, or a pair of such a function and its options. `doc` is
the list of all records, for a step that needs the whole text. After the steps, the knowledge
of the reader grows by the last `reading` of the block. walk has no command form, because its
options are other components.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import TEXT_KINDS  # noqa: E402
from reading_compiler import fold  # noqa: E402


def run(records, steps):
    doc = list(records)
    state = {"terms": {}, "facts": [], "open": [], "answered": []}
    for r in doc:
        if r["kind"] in TEXT_KINDS:
            for step in steps:
                one, options = step if isinstance(step, tuple) else (step, {})
                r = one(r, state, doc, **options)
            if "reading" in r:
                fold(state, r["reading"]["result"], r["reading"]["where"])
        yield r
