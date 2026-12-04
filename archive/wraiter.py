#!/usr/bin/env python3
"""Rewrites a text until a reader with no context can read it with no blocking stumble.

    wraiter.py rewrite --in TEXT --out NEW_TEXT [--context FILE ...] [--repo REPO]
                       [--reader-knows TEXT] [--rounds N]
    wraiter.py read --in TEXT_OR_HTML --out STUMBLES.md [--repo REPO] [--reader-knows TEXT]

Two kinds of `claude -p` call do the work, the reader and the writer. The text is cut into
blocks: the title, each paragraph and each list (in an HTML page, also each table, and each
<dt> with its <dd>). The reader reads the blocks in order, never sees ahead, and keeps a
mental model of what the text told it so far. It reports each stumble, a place where a
person stops, with the question that the person would ask and the reader's guess.
A stumble blocks when a person has to stop and guess, even if the guess is easy.
A stumble that the same sentence answers at once only slows the reader.

The reader also sees what a person sees next to the text. It gets the code blocks just
above and just below each block. With --repo, the path of a local clone that has the
commits of the links, it also gets the lines that each code link of the block opens (a
GitHub `blob/<commit>/<path>#L<n>` link, read with `git show` from the clone). A link
whose text does not name what those lines show is a stumble that blocks.

`read` runs only the reader, and writes each stumble with its question and guess. It takes
Markdown or an HTML page (a file whose name ends with .html).

`rewrite` takes Markdown. When the reader stumbles on a block, the writer writes the block
again, and the reader reads the new block from the same mental model. After a block reads
with no blocking stumble, or after --rounds rewrites (2 by default), the reader takes the
block into its mental model and goes on. So a term that the text explains at its first use
stops each later stumble on it. The writer also gets each --context file (for example the
diff that the text describes), so that each new line stays true, and it keeps the target of
each link byte for byte. The new text goes to the --out file, and a log of each change and its
reason goes to a file with the same name and `.log.md` added.

The calls start the same kind of agent as the one that runs the tool (`claude -p` under
Claude Code, `codex exec` under Codex, see agents.py), with no settings and no saved session. Set TMPDIR to a directory that
you own: the tool writes its prompts there.
"""
import argparse
import copy
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # archive/: the modules are one level up
from reading_compiler import (  # noqa: E402
    DEFAULT_READER_KNOWS, READ_TASK, READER_SYSTEM, ask, fold)
import agents  # noqa: E402
from html_blocks import blocks_of_html  # noqa: E402
from link_targets import pairs_of  # noqa: E402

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

===== the lines that the code links of the block open (the reader sees these too) =====
{links}

===== the stumbles =====
{stumbles}

Write the block again, so that a reader with only that knowledge does not stumble. Name each thing exactly: say what it is, and where it comes from, at the place where the reader needs it. Use the words that the facts use. Do not make up a new term, and do not use a figure of speech. Keep every fact of the block, and say nothing that the facts do not support. Keep each link: the text in [brackets] may change, the target in (parentheses) must stay byte for byte. The text of a link must name what its lines show. Keep the form of the block (a paragraph stays a paragraph, a list stays a list with the same number of items), and keep its length close to the old block.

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


def link_view(body, repo):
    """The lines that each code link of `body` opens, as a person sees them after a click."""
    if not repo:
        return ""
    pairs = pairs_of(body, repo)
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
                                                  code=nearby_code(blocks, n) + link_view(current, a.repo)),
                         a.reader_model, a.effort, workdir, a.agent)
            stumbles = blocking(result)
            print(f"{where}: round {rnd}, {len(stumbles)} blocking stumbles", file=sys.stderr, flush=True)
            if not stumbles or rnd == a.rounds:
                break
            text_now = "\n".join(b for _, b in blocks)
            answer = ask(writer, REWRITE_TASK.format(
                context=context, text=text_now, block=current, state=json.dumps(before, indent=1),
                links=link_view(current, a.repo) or "(none)",
                stumbles=json.dumps(stumbles, indent=1)), a.writer_model, a.effort, workdir, a.agent)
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
                                              where=where, text=body,
                                              code=nearby_code(blocks, n) + link_view(body, a.repo)),
                     a.reader_model, a.effort, workdir, a.agent)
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
    r.add_argument("--agent", choices=agents.AGENTS, default="auto",
                   help="claude or codex: the same kind as the agent that runs the tool (auto)")
    r.add_argument("--reader-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    r.add_argument("--writer-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    r.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    r.add_argument("--rounds", type=int, default=2, help="the rewrites of one block, at most")
    r.add_argument("--repo", help="a local clone that has the commits of the code links, so that the reader and the writer see the lines that each link opens")
    d = sub.add_parser("read", help="only the reader: list each stumble of a text or an HTML page")
    d.add_argument("--in", dest="input", required=True)
    d.add_argument("--out", required=True)
    d.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    d.add_argument("--agent", choices=agents.AGENTS, default="auto",
                   help="claude or codex: the same kind as the agent that runs the tool (auto)")
    d.add_argument("--reader-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    d.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    d.add_argument("--repo", help="a local clone that has the commits of the code links, so that the reader sees the lines that each link opens")
    a = ap.parse_args()
    agent = a.agent
    a.agent, a.reader_model = agents.resolve(agent, a.reader_model)
    if a.cmd == "rewrite":
        a.agent, a.writer_model = agents.resolve(agent, a.writer_model)
    return rewrite(a) if a.cmd == "rewrite" else read(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed, so nothing was read: {e}", file=sys.stderr)
        sys.exit(3)
