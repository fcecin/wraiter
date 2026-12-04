#!/usr/bin/env python3
"""Lists each code link of a Markdown text with the lines that it opens.

A person, or the model that --check runs, can then see whether each link text names what
its link shows. A link text that names something else confuses a reader: "the two passes"
on a link to one line, or "the reply" on a link to a timeout.

Links that it resolves:
- relative GitHub blob links: `../blob/<commit>/<path>#L<n>` (or `#L<n>-L<m>`)
- full GitHub blob links: `https://github.com/<owner>/<repo>/blob/<commit>/<path>#L<n>`

Both kinds need the commit in the clone at --repo. The tool does not check the owner or the
repository name of a full link. A range (`#L<n>-L<m>`) or --context gives several lines.

With --check, a model with no context (the same kind of agent as the one that runs the tool,
`claude -p` or `codex exec`, see agents.py) judges each pair of a link text and its lines. The tool then prints the links
whose text does not name what the lines show, and a count.

Usage:
  link_targets.py --repo REPO TEXT.md [--context N] [--check] [--agent claude|codex] [--model M]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents  # noqa: E402

JUDGE = """Each item below is a link of a text: the link text, then the line of code that the link opens.

A link text must name what the line shows: the identifier that the line defines or calls, the action that the line does, or the condition that it tests. A link text that names something else confuses a reader. Examples of a wrong link text: "the two passes" on a link to one line that filters a list; "sends it again" on a line that stops a loop; "the mix send processor" on a line that sets an error text.

For each item, answer whether the link text names what the line shows. Answer with one JSON object and nothing else:
{"links": [{"n": 1, "names_it": true, "why": "...", "better_text": "..."}]}
Give "better_text" only when "names_it" is false.

"""

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BLOB = re.compile(r"(?:\.\./|https://github\.com/[^/]+/[^/]+/)blob/([0-9a-f]{7,40})/([^#)]+)#L(\d+)(?:-L(\d+))?")


def pairs_of(body, repo, context=0):
    """Each code link of `body`, with the lines that it opens.

    Returns a list of dicts. `n` is the place of the link among all links of `body`, `text`
    is its link text, `target` is `path:line`, and `line` holds the lines that it opens: one
    line, or more for a range (`#L<n>-L<m>`) or with `context` lines after it.
    """
    pairs = []
    n = 0
    for m in LINK.finditer(body):
        label, target = m.group(1), m.group(2)
        b = BLOB.search(target)
        n += 1
        if not b:
            continue
        commit, path, first, last = b.group(1), b.group(2), int(b.group(3)), b.group(4)
        last = int(last) if last else first + context
        try:
            src = subprocess.run(["git", "-C", repo, "show", f"{commit}:{path}"], check=True,
                                 capture_output=True, text=True).stdout.splitlines()
            lines = src[first - 1:last]
        except subprocess.CalledProcessError:
            lines = ["(the commit or the path is not in the clone)"]
        pairs.append({"n": n, "text": label, "target": f"{path}:{first}",
                      "line": "\n".join(l.rstrip() for l in lines)})
    return pairs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("text")
    ap.add_argument("--context", type=int, default=0, help="lines to show after the target line")
    ap.add_argument("--check", action="store_true", help="have a model judge each pair of a link text and the lines that it opens")
    ap.add_argument("--agent", choices=agents.AGENTS, default="auto",
                    help="claude or codex: the same kind as the agent that runs the tool (auto)")
    ap.add_argument("--model", help="the default is Opus for claude and Sol for codex")
    a = ap.parse_args()
    pairs = []
    body = open(a.text, encoding="utf-8").read()
    n = 0
    for m in LINK.finditer(body):
        label, target = m.group(1), m.group(2)
        b = BLOB.search(target)
        n += 1
        if not b:
            print(f"{n}. [{label}] -> {target} (not a code link)")
            continue
        commit, path, first, last = b.group(1), b.group(2), int(b.group(3)), b.group(4)
        last = int(last) if last else first + a.context
        try:
            src = subprocess.run(["git", "-C", a.repo, "show", f"{commit}:{path}"], check=True,
                                 capture_output=True, text=True).stdout.splitlines()
            lines = src[first - 1:last]
        except subprocess.CalledProcessError:
            lines = ["(the commit or the path is not in the clone)"]
        pairs.append({"n": n, "text": label, "target": f"{path}:{first}",
                      "line": "\n".join(l.rstrip() for l in lines)})
        if not a.check:
            print(f"{n}. [{label}] -> {path}:{first}")
            for line in lines:
                print(f"      {line.rstrip()}")
    if a.check and pairs:
        agent, model = agents.resolve(a.agent, a.model)
        prompt = JUDGE + json.dumps(pairs, indent=1)
        workdir = tempfile.mkdtemp(prefix="links-", dir=os.environ.get("TMPDIR") or None)
        out = agents.run(agent, "", prompt, model, "high", workdir)
        try:
            results = json.loads(out[out.find("{"):out.rfind("}") + 1])["links"]
        except (ValueError, KeyError):
            print(out, file=sys.stderr)
            return 1
        bad = [v for v in results if not v.get("names_it", True)]
        by_n = {p["n"]: p for p in pairs}
        for v in bad:
            p = by_n.get(v.get("n"), {})
            print(f"{v.get('n')}. [{p.get('text')}] -> {p.get('target')}\n      {p.get('line')}\n"
                  f"   why: {v.get('why')}\n   better: {v.get('better_text')}")
        print(f"{len(pairs)} code links, {len(bad)} whose text does not name what the line shows")
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed, so nothing was read: {e}", file=sys.stderr)
        sys.exit(3)
