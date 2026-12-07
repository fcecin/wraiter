"""propose: the writer writes a new form of a block that the reader stumbled on.

For a block with `selected`, it gives the writer the whole text as it is now, the block, the
knowledge of the reader before the block, the lines of its code links, the blocking stumbles,
and each file of the option `context`. It adds `proposal`: {"block", "changes", "stumbles"}.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import blocking, link_view  # noqa: E402
from premise import PREMISE  # noqa: E402
from pipe import ask  # noqa: E402
from reading_compiler import DEFAULT_READER_KNOWS  # noqa: E402

WRITER_SYSTEM = (
    "You write the text below for people who know {knows}. A reader with no context reads "
    "it in order, one block at a time, and stumbled on one block. You have no tools."
)

REWRITE_TASK = """The facts that the text talks about (the reader does not have these):
{context}
{style_section}
===== the whole text, as it is now =====
{text}

===== the block where the reader stumbled =====
{block}

===== what the reader knows from the blocks before it (JSON) =====
{state}

===== the lines that the code links of the block open (the reader sees these too) =====
{links}

===== the stumbles =====
{stumbles}
{feedback_section}
Write the block again, so that a reader with only that knowledge does not stumble. Name each thing exactly: say what it is, and where it comes from, at the place where the reader needs it. Use the words that the facts use. Do not make up a new term, and do not use a figure of speech. Do not fix a stumble by introducing a new undefined type, field, or term; explain with plain words or terms already in the reader's knowledge. Keep every fact of the block, and say nothing that the facts do not support. Keep each link: the text in [brackets] may change, the target in (parentheses) must stay byte for byte. The text of a link must name what its lines show. Keep the form of the block (a paragraph stays a paragraph, a list stays a list with the same number of items), and keep its length close to the old block.

Answer with one JSON object and nothing else:
{{"block": "the new block", "changes": ["one line for each change, and the stumble that it fixes"]}}
"""


def _load_style(style):
    if not style:
        return ""
    if os.path.isfile(style):
        with open(style, encoding="utf-8") as f:
            text = f.read()
    else:
        text = style
    return f"\n===== style rules (follow strictly) =====\n{text.strip()}\n"


def one(r, state, doc, knows=DEFAULT_READER_KNOWS, context=(), style=""):
    facts = "\n\n".join(f"===== {os.path.basename(p)} =====\n{open(p, encoding='utf-8').read()}"
                         for p in context) or "(none)"
    stumbles = blocking(r["reading"]["result"])
    feedback = r.get("limit_feedback")
    feedback_section = (
        f"\n===== previous proposal was rejected (fix this too) =====\n{feedback}\n"
        if feedback else ""
    )
    answer = ask(PREMISE + WRITER_SYSTEM.format(knows=knows), REWRITE_TASK.format(
        context=facts, style_section=_load_style(style),
        text="\n".join(x.get("current", x["text"]) for x in doc),
        block=r.get("current", r["text"]), state=json.dumps(r["reading"]["state_before"], indent=1),
        links=link_view(r) or "(none)", stumbles=json.dumps(stumbles, indent=1),
        feedback_section=feedback_section), "writer")
    r["proposal"] = {"block": answer.get("block", "").strip("\n"), "changes": answer.get("changes", []),
                     "stumbles": stumbles}
    return r
