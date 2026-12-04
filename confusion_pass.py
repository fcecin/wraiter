#!/usr/bin/env python3
"""A reader with no context reads a change as a reviewer does, and lists the words that confuse it.

The reader is one call of the same kind of agent as the one that runs the tool (`claude -p`
or `codex exec`, see agents.py), with no settings and no saved session, so it does not know
the words that the author of the change made up. It gets the PR text, the
commit message and the diff, in that order, and lists each phrase in the text for a person
(PR text, commit message, comments, doc comments, test and suite names, log text, error
text, Markdown) that a person could not place.

Usage:
  confusion_pass.py --repo REPO --base BASE --head HEAD --out OUT.md
                    [--text FILE ...] [--reader-knows TEXT] [--agent claude|codex]
                    [--model MODEL] [--effort EFFORT]

Each --text file goes in before the diff, in the order given (PR text first, then the
commit message). Writes the list to OUT.md. Set TMPDIR to a directory that you own: the
tool writes its prompt there.
"""
import argparse
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents  # noqa: E402

DEFAULT_READER_KNOWS = "the language of the project and the general design of such a project"
PERSONA = (
    "You review a change to a software project. You know {knows}. You did not take part in any discussion of this change, "
    "and you have no other document. You have no tools. Answer in plain text."
)

TASK = """Read the material below in order, as a human reviewer reads a pull request on GitHub: the PR text, then the commit message, then the diff.

Your only job is to find each place where the WORDS would confuse a careful human reader. Look at the PR text, the commit message, and, in the diff, only at the parts that a person reads: comments, doc comments (lines with `##`), test names, suite names, log messages, error strings, and Markdown docs. Read the code only as context for those parts.

Report a place when:
- it uses a word or a phrase as a term, and neither the text nor the code tells what it is (for example "a copy" with no word on what is copied, from where, and by whom);
- it has two readings;
- "the X", "it", "this" or "that" has no clear referent in the same line or the line before it;
- it leans on a sentence that the reader does not have;
- it says something that you cannot tie to the code that the diff shows.

Do not report style, grammar, length, tone or formatting. Do not report a code identifier that the diff defines, or a well-known name of the language or of its libraries. Do not report a place that is clear.

For each finding give:
1. where it is (the file and the added line, or "PR text" or "commit message"),
2. the exact phrase, in quotes,
3. the question that a reader would ask,
4. what you guess it means from the code, and how sure you are.

Rank the findings, the most confusing first. If nothing confuses, write "No confusion found.".
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--text", action="append", default=[], help="a text that goes before the diff")
    ap.add_argument("--agent", choices=agents.AGENTS, default="auto",
                    help="claude or codex: the same kind as the agent that runs the tool (auto)")
    ap.add_argument("--model", help="the default is Opus for claude and Sol for codex")
    ap.add_argument("--effort", default="high")
    ap.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS,
                    help="what the reader knows before it reads, for example \"Nim, libp2p and the design of a messaging node\"")
    a = ap.parse_args()
    a.agent, a.model = agents.resolve(a.agent, a.model)

    diff = subprocess.run(
        ["git", "-C", a.repo, "diff", "--no-color", f"{a.base}..{a.head}"],
        check=True, capture_output=True, text=True,
    ).stdout
    parts = [TASK]
    for path in a.text:
        with open(path, encoding="utf-8") as f:
            parts.append(f"===== {os.path.basename(path)} =====\n{f.read().strip()}\n")
    parts.append(f"===== the diff ({a.base}..{a.head}) =====\n{diff}")
    prompt = "\n\n".join(parts)

    tmpdir = os.environ.get("TMPDIR")
    if not tmpdir:
        print("set TMPDIR to a directory that you own: the tool writes its prompts there", file=sys.stderr)
        return 2
    with tempfile.NamedTemporaryFile("w", dir=tmpdir, prefix="confusion-", suffix=".txt",
                                     delete=False, encoding="utf-8") as f:
        f.write(prompt)
        prompt_path = f.name

    workdir = tempfile.mkdtemp(prefix="confusion-", dir=tmpdir)
    answer = agents.run(a.agent, PERSONA.format(knows=a.reader_knows), prompt, a.model, a.effort, workdir)
    with open(a.out, "w", encoding="utf-8") as fout:
        fout.write(answer)
    rc = 0 if answer.strip() else 1
    print(f"{a.out}: exit {rc}, prompt {len(prompt)} chars ({prompt_path})")
    return rc


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed, so nothing was read: {e}", file=sys.stderr)
        sys.exit(3)
