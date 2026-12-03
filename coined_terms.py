#!/usr/bin/env python3
"""Lists the words that a change uses far more often than its base branch does.

These are candidates for words that the change made up. A writer who makes up a word, for
example "a copy of the message" for a message that a node received back from the network,
stops seeing it as made up, because the writer remembers what it means. This script needs
no model. It compares the frequency of each word in the text for a person that the change
adds with the frequency of the word in the same kind of text in the base tree.

Text for a person is: Nim comments and doc comments, test and suite names, log messages,
`err(...)` strings, Markdown lines, and each --text file (a PR text, a commit message).
Words in backticks are skipped, and so are camelCase and snake_case words.

For each listed word, check three things. Does the base branch use the word in the same
sense? Is it a code name that the skip missed, such as a one-word proc name? Does the text
say what it is where it first uses it? If the answer to all three is no, replace the word.

Usage:
  coined_terms.py --repo REPO --base BASE --head HEAD [--text FILE ...] [--min N] [--ratio R]
"""
import argparse
import collections
import math
import re
import subprocess
import sys

NIM_STRING_LINE = re.compile(
    r'^\s*(?:test|asyncTest|suite|procSuite|xtest|xasyncTest)\s+"([^"]*)"'
    r'|\b(?:trace|debug|info|notice|warn|error|fatal)\s+"([^"]*)"'
    r'|\berr\(\s*"([^"]*)"'
)
BACKTICKS = re.compile(r"`[^`]*`")
URL = re.compile(r"https?://\S+|\(\.\./blob/[^)]*\)|\([^)]*\.nim#L\d+[^)]*\)")
WORD = re.compile(r"[A-Za-z][A-Za-z'-]*[A-Za-z]|[A-Za-z]")
STOP = set("""
a an the and or but if then else so as of to in on at by for with from into onto out up down
over under than that this these those it its it's is are was were be been being do does did
done has have had not no nor any each all some one two three when while until after before
since because which who whom whose what where why how there here they them their he she we
you i me my our your can could may might must shall should will would also only just more
most less least very such same other another own both either neither per via about above
below between through during without within again once yet still even ever never always
""".split())


def human_text_nim(line):
    """The human-readable parts of one Nim line."""
    parts = []
    m = NIM_STRING_LINE.search(line)
    if m:
        parts.append(next(g for g in m.groups() if g is not None))
    # A comment starts at a `#` that is outside a string.
    in_str = False
    for i, ch in enumerate(line):
        if ch == '"':
            in_str = not in_str
        elif ch == "#" and not in_str:
            parts.append(line[i:].lstrip("#"))
            break
    return " ".join(parts)


def human_text(path, line):
    if path.endswith((".nim", ".nims", ".nimble")):
        return human_text_nim(line)
    if path.endswith(".md"):
        return line
    return ""


def is_identifier(word):
    return "_" in word or (any(c.isupper() for c in word[1:]) and not word.isupper())


def norm(word):
    w = word.lower().strip("'-")
    for suf, rep in (("ies", "y"), ("sses", "ss"), ("ses", "s"), ("s", "")):
        if w.endswith(suf) and len(w) > len(suf) + 2 and not w.endswith("ss"):
            return w[: -len(suf)] + rep
    return w


def words(text):
    text = URL.sub(" ", BACKTICKS.sub(" ", text))
    for w in WORD.findall(text):
        if is_identifier(w):
            continue
        n = norm(w)
        if len(n) < 3 or n in STOP:
            continue
        yield n


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True,
                          text=True, errors="replace").stdout


def added_lines(repo, base, head):
    """(path, new line number, text) of each added line of the diff."""
    path, lineno = None, 0
    for line in git(repo, "diff", "--no-color", "-U0", f"{base}..{head}").splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            lineno = int(re.search(r"\+(\d+)", line).group(1))
        elif line.startswith("+") and path:
            yield path, lineno, line[1:]
            lineno += 1


def base_corpus(repo, base):
    """The word counts of the human-readable text of the base tree, from three `git grep` runs."""
    counts = collections.Counter()
    runs = (
        ("-e", "#", "--", "*.nim", "*.nims", "*.nimble"),
        ("-E", "-e", r'(test|asyncTest|suite|procSuite) "|(trace|debug|info|notice|warn|error|fatal) "|err\(', "--", "*.nim"),
        ("-e", "", "--", "*.md"),
    )
    seen = set()
    for args in runs:
        out = git(repo, "grep", "-I", "--no-color", *args[:-len(args) + args.index("--")], base,
                  *args[args.index("--"):])
        for line in out.splitlines():
            # rev:path:content
            _, path, content = line.split(":", 2)
            if path.startswith(("vendor/", "nimbledeps/")) or (path, content) in seen:
                continue
            seen.add((path, content))
            counts.update(words(human_text(path, content)))
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--min", type=int, default=3, help="the least uses in the change (default 3)")
    ap.add_argument("--ratio", type=float, default=8.0,
                    help="the least ratio of the frequency of a word in the change to its frequency in the base (default 8)")
    a = ap.parse_args()

    change = collections.Counter()
    where = collections.defaultdict(list)
    for path, lineno, line in added_lines(a.repo, a.base, a.head):
        text = human_text(path, line)
        for w in words(text):
            change[w] += 1
            where[w].append(f"{path}:{lineno}: {text.strip()[:110]}")
    for t in a.text:
        with open(t, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                for w in words(line):
                    change[w] += 1
                    where[w].append(f"{t}:{i}: {line.strip()[:110]}")

    base = base_corpus(a.repo, a.base)
    n_change = max(1, sum(change.values()))
    n_base = max(1, sum(base.values()))
    rows = []
    for w, c in change.items():
        if c < a.min:
            continue
        rate = (c / n_change) / ((base[w] + 0.5) / n_base)
        if rate >= a.ratio:
            rows.append((math.log10(rate) * c, w, c, base[w], rate))
    rows.sort(reverse=True)
    print(f"# Words that {a.base}..{a.head} uses much more than {a.base} does")
    print(f"# change: {n_change} words of human text; base: {n_base} words")
    for _, w, c, b, rate in rows:
        print(f"\n{w}: {c} in the change, {b} in the base, {rate:.0f}x the base rate")
        for loc in where[w][:4]:
            print(f"    {loc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
