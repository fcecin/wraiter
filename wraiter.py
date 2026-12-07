#!/usr/bin/env python3
"""Rewrites a text until a reader with no context can read it with no blocking stumble.

    wraiter.py rewrite --in TEXT --out NEW_TEXT [--context FILE ...] [--repo REPO]
                       [--reader-knows TEXT] [--rounds N]
    wraiter.py read --in TEXT_OR_HTML --out STUMBLES.md [--repo REPO] [--reader-knows TEXT]
    wraiter.py repo PATH [--tier low|medium|high|max] [--effort LEVEL] [--report-only]
    wraiter.py needs --in TEXT --out NEW_TEXT --form FORM --facts FILE [--facts FILE ...]
                     [--reader-knows TEXT] [--reader-wants TEXT]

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

`needs` asks of each sentence if the reader needs it. The answer depends on the form of
the text, a file of forms/ (for example tutorial, reference or pr), because each form has
another reader, goal and level of detail. A first call lists what the reader of that form
needs, from the --facts files and the headings of the text, and it does not see the
sentences, so the draft does not steer it. A second call finds the need that each sentence
serves. The sentences that serve no need are removed in the --out file. A report with the
needs, the need of each sentence and the needs that no sentence serves (the gaps) goes to a
file with the same name and `.needs.md` added. For an HTML page, the sentences are removed
from the HTML source, with their inline markup. --report-only writes only the report. --reader-wants sets another goal than the
goal of the form. Each --read-before text is a text that the reader read before this one:
its facts are not needs, and a sentence that tells one of them again, in any words, is
removed (a reference keeps it, because each item must be complete).

`phrasing` finds each phrase of an HTML page that a person of the field would not write (a
figure of speech for a plain thing, an abstract noun, a name made up for a step), and puts
the words of the field in its place. Its judge is a model of the other vendor (Codex under
Claude Code), because a model rates the wording of a model of its kind as natural.

`repo` is one pass over the docs of a repository: the index of docs/, then each other page,
with the README as the text that the reader read first (--readme edits it too). It picks the form of each page, runs `needs` with the README and the index as the
texts read before, then `phrasing` on each HTML page, and writes each text in place. The
facts are the source and build files of the repository. The reports go to
TMPDIR/wraiter-repo-NAME. Commit or copy the texts first: `repo` changes them.

The calls start the same kind of agent as the one that runs the tool (`claude -p` under
Claude Code, `codex exec` under Codex, `agy --print` under Antigravity, see agents.py), with no settings and no saved session. Set TMPDIR to a directory that
you own: the tool writes its prompts there.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents  # noqa: E402
import pipe  # noqa: E402
from reading_compiler import DEFAULT_READER_KNOWS  # noqa: E402
from workflows import needs as needs_workflow  # noqa: E402
from workflows import needs_check as needs_check_workflow  # noqa: E402
from workflows import needs_html as needs_html_workflow  # noqa: E402
from workflows import phrasing_html as phrasing_html_workflow  # noqa: E402
from workflows import repo as repo_workflow  # noqa: E402
from workflows import read as read_workflow  # noqa: E402
from workflows import rewrite as rewrite_workflow  # noqa: E402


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
                   help="claude, codex or agy: the same kind as the agent that runs the tool (auto)")
    r.add_argument("--reader-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    r.add_argument("--writer-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    r.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    r.add_argument("--reader-effort", help="effort level for reader calls (defaults to --effort)")
    r.add_argument("--writer-effort", help="effort level for writer calls (defaults to --effort)")
    r.add_argument("--rounds", type=int, default=2, help="the rewrites of one block, at most")
    r.add_argument("--repo", help="a local clone that has the commits of the code links, so that the reader and the writer see the lines that each link opens")
    r.add_argument("--style", default="", help="style rules for the writer (inline text or a file path)")
    r.add_argument("--skip-kind", action="append", default=[],
                   help="block kind to read without rewriting (repeatable, for example title)")
    r.add_argument("--skip-section", action="append", default=[],
                   help="section name to read without rewriting (repeatable, for example Changes)")
    r.add_argument("--read-before", action="append", default=[],
                   help="a text that the reader already read before this one (repeatable, for example a prior PR or glossary)")
    r.add_argument("--max-growth", type=float, help="reject a rewrite longer than this multiple of the old block (sets WRAITER_MAX_GROWTH)")
    r.add_argument("--forbid-regex", help="reject a rewrite matching this regex outside link targets (sets WRAITER_FORBID_REGEX)")
    d = sub.add_parser("read", help="only the reader: list each stumble of a text or an HTML page")
    d.add_argument("--in", dest="input", required=True)
    d.add_argument("--out", required=True)
    d.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    d.add_argument("--agent", choices=agents.AGENTS, default="auto",
                   help="claude, codex or agy: the same kind as the agent that runs the tool (auto)")
    d.add_argument("--reader-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    d.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    d.add_argument("--repo", help="a local clone that has the commits of the code links, so that the reader sees the lines that each link opens")
    d.add_argument("--read-before", action="append", default=[],
                   help="a text that the reader already read before this one (repeatable)")
    n = sub.add_parser("needs", help="keep only the sentences that the reader of a form needs, and list the gaps")
    n.add_argument("--in", dest="input", required=True)
    n.add_argument("--out", required=True)
    n.add_argument("--form", required=True,
                   choices=sorted(f[:-5] for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "forms"))))
    n.add_argument("--facts", action="append", required=True,
                   help="a file of facts of the subject, for example a spec, the code or the diff")
    n.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    n.add_argument("--reader-wants", help="the goal of the reader, if not the goal of the form")
    n.add_argument("--read-before", action="append", default=[],
                   help="a text that the reader read before this one, for example the README: its facts are not needs, and a sentence that tells them again is removed")
    n.add_argument("--report-only", action="store_true", help="write only the report, and not the new text")
    n.add_argument("--agent", choices=agents.AGENTS, default="auto",
                   help="claude or codex: the same kind as the agent that runs the tool (auto)")
    n.add_argument("--judge-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    n.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    ph = sub.add_parser("phrasing", help="put the words of the field in place of the phrases that its people would not write")
    ph.add_argument("--in", dest="input", required=True)
    ph.add_argument("--out", required=True)
    ph.add_argument("--form", required=True,
                    choices=sorted(f[:-5] for f in os.listdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "forms"))))
    ph.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS)
    ph.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    rp = sub.add_parser("repo", help="one pass over the README and the docs of a repository, in place")
    rp.add_argument("path", help="the root of the repository")
    rp.add_argument("--tier", default="high", help="the model tier: low, medium, high or max (default high)")
    rp.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    rp.add_argument("--reader-knows", default="the language and the domain of the project, and the use of a library")
    rp.add_argument("--report-only", action="store_true", help="write only the reports, and change no text")
    rp.add_argument("--samples", type=int, default=1,
                    help="how many times to list the needs of each page; more samples cut fewer needed sentences, at the cost of more calls")
    rp.add_argument("--readme", action="store_true", help="edit the README too (by default it is only the text that the reader reads first)")
    rp.add_argument("--reports", help="the directory of the reports (default: TMPDIR/wraiter-repo-NAME)")
    a = ap.parse_args()
    settings = {"WRAITER_AGENT": getattr(a, "agent", None), "WRAITER_READER_MODEL": getattr(a, "reader_model", None),
                "WRAITER_JUDGE_MODEL": getattr(a, "judge_model", None),
                "WRAITER_WRITER_MODEL": getattr(a, "writer_model", None), "WRAITER_EFFORT": a.effort,
                "WRAITER_READER_EFFORT": getattr(a, "reader_effort", None),
                "WRAITER_WRITER_EFFORT": getattr(a, "writer_effort", None),
                "WRAITER_MAX_GROWTH": str(a.max_growth) if getattr(a, "max_growth", None) is not None else None,
                "WRAITER_FORBID_REGEX": getattr(a, "forbid_regex", None),
                "WRAITER_ROUNDS": str(a.rounds) if a.cmd == "rewrite" else None}
    os.environ.update({k: v for k, v in settings.items() if v})
    pipe.workdir()  # stops here if TMPDIR is not set
    if a.cmd == "rewrite":
        if a.input.endswith(".html"):
            print("rewrite takes Markdown. For an HTML page, use read.", file=sys.stderr)
            return 2
        records = rewrite_workflow.run(a.input, a.out, a.reader_knows, a.context, a.repo,
                                       style=a.style, skip_kinds=tuple(a.skip_kind),
                                       skip_sections=tuple(a.skip_section), read_before=tuple(a.read_before))
    elif a.cmd == "needs" and a.input.endswith(".html") and a.report_only:
        records = needs_check_workflow.run(a.input, a.out + ".needs.md", a.form, a.reader_knows, a.facts,
                                           a.reader_wants, a.read_before)
    elif a.cmd == "needs" and a.input.endswith(".html"):
        records = needs_html_workflow.run(a.input, a.out, a.form, a.reader_knows, a.facts, a.reader_wants,
                                          a.read_before)
    elif a.cmd == "repo":
        os.environ["WRAITER_MODEL"] = a.tier
        os.environ["WRAITER_NEEDS_SAMPLES"] = str(a.samples)
        reports = a.reports or os.path.join(os.environ["TMPDIR"], "wraiter-repo-" + os.path.basename(os.path.abspath(a.path)))
        records = repo_workflow.run(a.path, reports, a.reader_knows, a.report_only, a.readme)
    elif a.cmd == "phrasing":
        records = phrasing_html_workflow.run(a.input, a.out, a.form, a.reader_knows)
    elif a.cmd == "needs":
        records = needs_workflow.run(a.input, a.out, a.form, a.reader_knows, a.facts, a.reader_wants, a.read_before)
    else:
        records = read_workflow.run(a.input, a.out, a.reader_knows, a.repo, read_before=tuple(a.read_before))
    for _ in records:
        pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed, so nothing was read: {e}", file=sys.stderr)
        sys.exit(3)
