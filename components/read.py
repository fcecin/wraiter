"""read: the reader reads one text block with its knowledge so far, and adds `reading`.

`one(record, state, doc, knows)` reads the block. `walk` calls it for each block in order and
carries the knowledge of the reader from block to block. The field `reading` has `where`, the
knowledge before the block (`state_before`), the answer of the reader (`result`) and its
stumbles. The text that it reads is `current` if a writer gave one, else `text`.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipe import ask  # noqa: E402
from reading_compiler import DEFAULT_READER_KNOWS, READ_TASK, READER_SYSTEM  # noqa: E402

TEXT_KINDS = ("title", "paragraph", "list", "table", "definition")


def where(r):
    section = r["place"].get("section", "")
    return f"{r['kind']} {r['place']['n']} ({'section ' + section if section else 'top'})"


def code_view(r):
    """The code next to the block, as the reader gets it."""
    code = r.get("code")
    if not code:
        return ""
    parts = ["The page shows this code next to the text. Read it as a person reads the page, "
             "and do not report on the code itself."]
    if code["before"]:
        parts.append("Just above the text:\n" + "\n".join(code["before"]))
    if code["after"]:
        parts.append("Just below the text:\n" + "\n".join(code["after"]))
    return "\n".join(parts) + "\n"


def link_view(r):
    """The lines that each code link of the block opens, as a person sees them after a click."""
    pairs = r.get("links")
    if not pairs:
        return ""
    parts = ["The code links of this text open these lines, as a person sees them after a click. "
             "If the text of a link does not name what its lines show, that is a stumble that "
             "blocks, of kind \"link\"."]
    for p in pairs:
        lines = "\n".join("    " + l for l in p["line"].splitlines())
        parts.append(f"[{p['text']}] opens {p['target']}:\n{lines}")
    return "\n".join(parts) + "\n"


def blocking(result):
    """The stumbles of an answer of the reader that block it."""
    return [st for s in result.get("sentences", []) for st in s.get("stumbles", [])
            if st.get("severity", "blocks") != "slows"]


def prior_view(read_before):
    """Texts the reader already read before this one (empty when none are given)."""
    if not read_before:
        return ""
    parts = ["Texts the reader already read before this one. Treat terms and facts defined in them as known:"]
    for p in read_before:
        with open(p, encoding="utf-8") as f:
            parts.append(f"===== {os.path.basename(p)} =====\n{f.read().strip()}")
    return "\n\n".join(parts) + "\n\n"


def one(r, state, doc, knows=DEFAULT_READER_KNOWS, read_before=()):
    """Reads the block of `r` with the knowledge `state`. Does not change `state`."""
    if r["kind"] not in TEXT_KINDS:
        return r
    before = copy.deepcopy(state)
    text = r.get("current", r["text"])
    result = ask(READER_SYSTEM.format(knows=knows),
                 prior_view(read_before) + READ_TASK.format(
                     state=json.dumps(before, indent=1), kind=f"a {r['kind']}",
                     where=where(r), text=text, code=code_view(r) + link_view(r)),
                 "reader")
    stumbles = [st for s in result.get("sentences", []) for st in s.get("stumbles", [])]
    r["reading"] = {"where": where(r), "state_before": before, "result": result, "stumbles": stumbles}
    print(f"{where(r)}: {len(blocking(result))} blocking, {len(stumbles)} in all", file=sys.stderr, flush=True)
    return r
