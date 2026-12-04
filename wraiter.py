#!/usr/bin/env python3
"""Rewrites a text until a reader with no context reads it with no stumble.

    wraiter.py rewrite --in TEXT --out NEW_TEXT [--context FILE ...] [--reader-knows TEXT] [--rounds N]
    wraiter.py read --in TEXT_OR_HTML --out STUMBLES.md [--reader-knows TEXT]

Two language model calls do the work. The text is cut into blocks: the title, each
paragraph and each list (in an HTML page, also each table and each <dt> with its <dd>).
The reader reads the blocks in order and reports each stumble, a place where a person
stops, with the question that the person would ask and the reader's guess. A stumble blocks when a person has to stop and
guess, even if the guess is easy. A stumble that only slows the reader does not block.
The writer gets the blocking stumbles of a block, and writes the block again.

`read` runs only the reader, and writes each stumble with its question and guess. It takes Markdown or an HTML page (a file whose name ends with .html). The reader
also sees the code blocks next to each block of text, as a person sees them on the page,
but it does not report on them.

The reader reads the text one block at a time (the title, each paragraph, each list), in
order, and never sees ahead. It keeps a mental model of what the text told it so far.
In `rewrite`, when the reader stumbles on a block, the writer writes the block again, and
the reader reads the new block from the same mental model. When the reader reads the
block with no stumble that blocks it, or after N rewrites (--rounds N, 2 by default), it takes the block
into its mental model and goes on to the next block. So a term that the text explains at
its first use stops each later stumble on it.

The reader gets only the text. The writer also gets each --context file (for example a
diff of the code change that the text describes, and the code itself), so that each new
line stays true.

Headings, code blocks and HTML comments are copied as they are. Links keep their targets.
The new text goes to --out, and a log of each change and its reason to --out.log.md.
The reader and the writer are `claude -p` calls with no tools, no settings and no saved
session. Set TMPDIR to a directory that you own: the tool writes its prompts there.
"""
import argparse
import copy
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reading_compiler import (  # noqa: E402
    DEFAULT_READER_KNOWS, READ_TASK, READER_SYSTEM, ask, fold)
from html_blocks import blocks_of_html  # noqa: E402

# The kinds of block that the reader reads. A code block is shown next to them.
TEXT_KINDS = ("title", "paragraph", "list", "table", "definition")

WRITER_SYSTEM = (
    "You write the text below for people who know {knows}. A reader with no context reads "
    "it in order, one block at a time, and stumbled on one block. You have no tools."
)

REWRITE_TASK = """The facts that the text talks about (the reader does not have these):
{context}

===== the whole text, as it is now =====
{text}

===== the block where the reader stumbled =====
{block}

===== what the reader knows from the blocks before it (JSON) =====
{state}

===== the stumbles =====
{stumbles}

Write the block again, so that a reader with only that knowledge does not stumble. Name each thing exactly: say what it is, and where it comes from, at the place where the reader needs it. Use the words that the facts use. Do not make up a new term, and do not use a figure of speech. Keep every fact of the block, and say nothing that the facts do not support. Keep each link: the text in [brackets] may change, the target in (parentheses) must stay byte for byte. Keep the form of the block (a paragraph stays a paragraph, a list stays a list with the same number of items), and keep its length close to the old block.

Answer with one JSON object and nothing else:
{{"block": "the new block", "changes": ["one line for each change, and the stumble that it fixes"]}}
"""


def blocks_of(text):
    """The blocks of `text`: (kind, body). Kinds: title, heading, code, comment, list, paragraph, blank."""
    out, lines, i = [], text.split("\n"), 0
    first = True
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            out.append(("blank", line))
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(("code", "\n".join(lines[i:j + 1])))
            i = j + 1
            first = False
            continue
        if line.lstrip().startswith("<!--"):
            j = i
            while j < len(lines) and "-->" not in lines[j]:
                j += 1
            out.append(("comment", "\n".join(lines[i:j + 1])))
            i = j + 1
            continue
        if re.match(r"^#{1,6} ", line):
            out.append(("heading", line))
            i += 1
            first = False
            continue
        if first:
            out.append(("title", line))
            i += 1
            first = False
            continue
        j = i
        while j < len(lines) and lines[j].strip() and not re.match(r"^#{1,6} ", lines[j]) \
                and not lines[j].startswith("```"):
            j += 1
        body = "\n".join(lines[i:j])
        out.append(("list" if line.lstrip().startswith(("* ", "- ")) else "paragraph", body))
        i = j
    return out


def load_blocks(path):
    with open(path, encoding="utf-8") as f:
        source = f.read()
    return blocks_of_html(source) if path.endswith(".html") else blocks_of(source)


def nearby_code(blocks, n):
    """The code blocks directly before and directly after block n, for the reader."""
    def run(rng):
        out = []
        for i in rng:
            kind, body = blocks[i]
            if kind == "blank":
                continue
            if kind not in ("code", "caption"):
                break
            out.append(body)
        return out
    before = list(reversed(run(range(n - 1, -1, -1))))
    after = run(range(n + 1, len(blocks)))
    if not before and not after:
        return ""
    parts = ["The page shows this code next to the text. Read it as a person reads the page, "
             "and do not report on the code itself."]
    if before:
        parts.append("Just above the text:\n" + "\n".join(before))
    if after:
        parts.append("Just below the text:\n" + "\n".join(after))
    return "\n".join(parts) + "\n"


def blocking(result):
    return [st for s in result.get("sentences", []) for st in s.get("stumbles", [])
            if st.get("severity", "blocks") != "slows"]


def links(text):
    return re.findall(r"\]\(([^)]*)\)", text)


def rewrite(a):
    tmp = os.environ.get("TMPDIR")
    if not tmp:
        print("set TMPDIR to a directory that you own: the tool writes its prompts there", file=sys.stderr)
        return 2
    workdir = tempfile.mkdtemp(prefix="wraiter-", dir=tmp)
    if a.input.endswith(".html"):
        print("rewrite takes Markdown. For an HTML page, use read.", file=sys.stderr)
        return 2
    context = "\n\n".join(f"===== {os.path.basename(p)} =====\n{open(p, encoding='utf-8').read()}"
                          for p in a.context) or "(none)"
    blocks = load_blocks(a.input)
    reader = READER_SYSTEM.format(knows=a.reader_knows)
    writer = WRITER_SYSTEM.format(knows=a.reader_knows)
    state = {"terms": {}, "facts": [], "open": [], "answered": []}
    log, heading = [], ""
    for n, (kind, body) in enumerate(blocks):
        if kind == "heading":
            heading = body.lstrip("# ")
        if kind not in TEXT_KINDS:
            continue
        where = f"{kind} {n} ({'section ' + heading if heading else 'top'})"
        before = copy.deepcopy(state)
        current = body
        for rnd in range(a.rounds + 1):
            result = ask(reader, READ_TASK.format(state=json.dumps(before, indent=1), kind=f"a {kind}",
                                                  where=where, text=current,
                                                  code=nearby_code(blocks, n)),
                         a.reader_model, a.effort, workdir)
            stumbles = blocking(result)
            print(f"{where}: round {rnd}, {len(stumbles)} blocking stumbles", file=sys.stderr, flush=True)
            if not stumbles or rnd == a.rounds:
                break
            text_now = "\n".join(b for _, b in blocks)
            answer = ask(writer, REWRITE_TASK.format(
                context=context, text=text_now, block=current, state=json.dumps(before, indent=1),
                stumbles=json.dumps(stumbles, indent=1)), a.writer_model, a.effort, workdir)
            new = answer.get("block", "").strip("\n")
            if not new or sorted(links(new)) != sorted(links(current)):
                log.append({"where": where, "round": rnd, "kept": "the writer changed a link or gave no block",
                            "stumbles": stumbles})
                break
            log.append({"where": where, "round": rnd, "old": current, "new": new,
                        "stumbles": stumbles, "changes": answer.get("changes", [])})
            current = new
        if stumbles:
            log.append({"where": where, "open": stumbles, "text": current})
        blocks[n] = (kind, current)
        state = before
        fold(state, result, where)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(b for _, b in blocks))
    with open(a.out + ".log.md", "w", encoding="utf-8") as f:
        changed = sum(1 for e in log if "new" in e)
        still = [e for e in log if "open" in e]
        f.write(f"# wraiter rewrite of {os.path.basename(a.input)}\n\n{changed} rewrites. "
                f"{len(still)} blocks still have a blocking stumble.\n")
        for e in log:
            f.write(f"\n## {e['where']}\n\n")
            if "new" in e:
                f.write(f"Round {e['round']}. The reader stumbled:\n")
                for st in e["stumbles"]:
                    f.write(f"- \"{st.get('phrase', '')}\": {st.get('question', '')}\n")
                f.write("\nThe writer changed:\n")
                for c in e["changes"]:
                    f.write(f"- {c}\n")
                f.write(f"\nOld:\n\n> {e['old'].replace(chr(10), chr(10) + '> ')}\n\n"
                        f"New:\n\n> {e['new'].replace(chr(10), chr(10) + '> ')}\n")
            elif "open" in e:
                f.write("Still open after the last round:\n")
                for st in e["open"]:
                    f.write(f"- \"{st.get('phrase', '')}\": {st.get('question', '')}\n")
            else:
                f.write(f"Kept the block: {e['kept']}.\n")
    print(f"{a.out}: {sum(1 for e in log if 'new' in e)} rewrites, "
          f"{sum(1 for e in log if 'open' in e)} blocks still open", file=sys.stderr)
    return 0


def read(a):
    """Only the reader: one pass over the text, and a list of each stumble."""
    tmp = os.environ.get("TMPDIR")
    if not tmp:
        print("set TMPDIR to a directory that you own: the tool writes its prompts there", file=sys.stderr)
        return 2
    workdir = tempfile.mkdtemp(prefix="wraiter-", dir=tmp)
    blocks = load_blocks(a.input)
    reader = READER_SYSTEM.format(knows=a.reader_knows)
    state = {"terms": {}, "facts": [], "open": [], "answered": []}
    rows, heading = [], ""
    for n, (kind, body) in enumerate(blocks):
        if kind == "heading":
            heading = body.lstrip("# ")
        if kind not in TEXT_KINDS:
            continue
        where = f"{kind} {n} ({'section ' + heading if heading else 'top'})"
        result = ask(reader, READ_TASK.format(state=json.dumps(state, indent=1), kind=f"a {kind}",
                                              where=where, text=body, code=nearby_code(blocks, n)),
                     a.reader_model, a.effort, workdir)
        stumbles = [st for snt in result.get("sentences", []) for st in snt.get("stumbles", [])]
        print(f"{where}: {len(blocking(result))} blocking, {len(stumbles)} in all", file=sys.stderr, flush=True)
        if stumbles:
            rows.append((where, body, stumbles))
        fold(state, result, where)
    nblock = sum(1 for _, _, st in rows for s in st if s.get("severity", "blocks") != "slows")
    nall = sum(len(st) for _, _, st in rows)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(f"# wraiter read of {os.path.basename(a.input)}\n\n"
                f"{nblock} blocking stumbles, {nall} in all, in {len(rows)} blocks.\n")
        for where, body, stumbles in rows:
            f.write(f"\n## {where}\n\n> {body.replace(chr(10), chr(10) + '> ')}\n\n")
            for st in stumbles:
                f.write(f"- [{st.get('severity', 'blocks')}, {st.get('kind', '')}] \"{st.get('phrase', '')}\": "
                        f"{st.get('question', '')} Guess: {st.get('guess', '')}\n")
    print(f"{a.out}: {nblock} blocking stumbles, {nall} in all", file=sys.stderr)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rewrite", help="rewrite a text until the reader reads it with no stumble")
    r.add_argument("--in", dest="input", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--context", action="append", default=[],
                   help="a file of facts for the writer, for example the diff")
    r.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    r.add_argument("--reader-model", default="claude-sonnet-5-5")
    r.add_argument("--writer-model", default="claude-opus-5-5")
    r.add_argument("--effort", default="high")
    r.add_argument("--rounds", type=int, default=2, help="the rewrites of one block, at most")
    d = sub.add_parser("read", help="only the reader: list each stumble of a text or an HTML page")
    d.add_argument("--in", dest="input", required=True)
    d.add_argument("--out", required=True)
    d.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    d.add_argument("--reader-model", default="claude-sonnet-5-5")
    d.add_argument("--effort", default="high")
    a = ap.parse_args()
    return rewrite(a) if a.cmd == "rewrite" else read(a)


if __name__ == "__main__":
    sys.exit(main())
