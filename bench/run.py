#!/usr/bin/env python3
"""bench/run.py WORKFLOW [--runs N] [--target P]: run a workflow with a reader on each fixture, and score it.

A fixture is a directory in bench/fixtures/ with:
- `source.md` or `source.html`: a short text, made up for one kind of defect;
- `kind`: the kind of its input, `text` or `change`;
- `must.jsonl`: the stumbles that the reader must find;
- `must-not.jsonl`: the stumbles that the reader must not make.

Each line of the two lists is {"block": WORDS, "any": [WORD, ...]}. It matches a blocking
stumble in a block whose text has WORDS (with no difference between capital and small
letters), when the phrase or the question of the stumble has one of the words of "any". An
empty "any" matches each blocking stumble of the block, and an empty "block" each block.

The script runs each fixture N times (3 by default), one sample of the model each, and
prints for each run how many of the stumbles of `must.jsonl` the reader found (the recall),
and how many lines of `must-not.jsonl` it matched (the false stumbles). Then it gives the
score, the part of all the checks that passed, against a target (0.9 by default, see
bench/score.py), and it exits with 1 under the target. Set TMPDIR to a directory that you own. The bench keeps the answers of the model in
WRAITER_CACHE, or in TMPDIR/wraiter-bench-cache, so a run where no prompt changed costs no
model call. It runs the model tier low and the effort level high (WRAITER_MODEL and WRAITER_EFFORT set others).
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from score import Score, options  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = pathlib.Path(__file__).resolve().parent / "fixtures"
READER_KNOWS = "programming, and the design of software and of the tools that run it"

# Each name runs a command. A workflow and its archived form can run on the same fixtures.
COMMANDS = {
    "read": lambda src, out: [sys.executable, str(ROOT / "wraiter.py"), "read", "--in", str(src),
                              "--out", str(out), "--reader-knows", READER_KNOWS, "--effort", os.environ["WRAITER_EFFORT"]],
    # The archived form of the same command, to compare with (see DEVELOPING.md).
    "read-archived": lambda src, out: [sys.executable, str(ROOT / "archive" / "wraiter.py"), "read",
                                       "--in", str(src), "--out", str(out), "--reader-knows", READER_KNOWS,
                                       "--effort", os.environ["WRAITER_EFFORT"]],
}
STUMBLE = re.compile(r'^- \[(\w+), ([\w-]*)\] "(.*?)": (.*)$')


def parse_report(text):
    """The blocks of a report of `wraiter.py read`: [{"text": ..., "stumbles": [...]}]."""
    blocks = []
    for part in text.split("\n## ")[1:]:
        lines = part.split("\n")
        body = "\n".join(l[2:] for l in lines if l.startswith("> "))
        stumbles = []
        for l in lines:
            m = STUMBLE.match(l)
            if m:
                stumbles.append({"severity": m.group(1), "kind": m.group(2),
                                 "phrase": m.group(3), "question": m.group(4)})
        blocks.append({"text": body, "stumbles": stumbles})
    return blocks


def matches(entry, blocks):
    """True when a blocking stumble of the blocks matches the entry of a list."""
    want = entry["block"].lower()
    words = [w.lower() for w in entry["any"]]
    for b in blocks:
        if want not in b["text"].lower():
            continue
        for s in b["stumbles"]:
            if s["severity"] == "slows":
                continue
            seen = (s["phrase"] + " " + s["question"]).lower()
            if not words or any(w in seen for w in words):
                return True
    return False


def entries(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main():
    words, runs, target = options(sys.argv[1:], tuple(COMMANDS))
    if len(words) != 1:
        print(f"usage: bench/run.py {{{'|'.join(COMMANDS)}}} [--runs N] [--target P]", file=sys.stderr)
        return 2
    if not os.environ.get("TMPDIR"):
        print("set TMPDIR to a directory that you own", file=sys.stderr)
        return 2
    # The model tier low and the effort level high by default: the bench shows if a change
    # breaks the reading, and a low tier shows that at a low cost. WRAITER_MODEL and
    # WRAITER_EFFORT set others.
    os.environ.setdefault("WRAITER_MODEL", "low")
    os.environ.setdefault("WRAITER_EFFORT", "high")
    # A cache by default: a fixture whose prompt did not change costs no model call.
    os.environ.setdefault("WRAITER_CACHE", os.path.join(os.environ["TMPDIR"], "wraiter-bench-cache"))
    work = pathlib.Path(tempfile.mkdtemp(prefix="bench-", dir=os.environ["TMPDIR"]))
    score = Score()
    for run in range(1, runs + 1):
        env = {**os.environ, "WRAITER_SAMPLE": str(run)}
        for fx in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
            if (fx / "kind").read_text().strip() != "text":
                continue
            src = next(fx.glob("source.*"))
            out = work / f"{fx.name}.{run}.md"
            done = subprocess.run(COMMANDS[words[0]](src, out), capture_output=True, text=True, env=env)
            if done.returncode != 0:
                print(f"{fx.name}: the command failed: {done.stderr.strip()[-300:]}", file=sys.stderr)
                return 1
            blocks = parse_report(out.read_text(encoding="utf-8")) if out.exists() else []
            must, must_not = entries(fx / "must.jsonl"), entries(fx / "must-not.jsonl")
            for e in must:
                score.add(fx.name, f"find {e}", matches(e, blocks))
            for e in must_not:
                score.add(fx.name, f"no stumble {e}", not matches(e, blocks))
            found = sum(matches(e, blocks) for e in must)
            false = sum(matches(e, blocks) for e in must_not)
            print(f"run {run}  {fx.name:22} found {found}/{len(must)}   false stumbles {false}/{len(must_not)}")
    ok = score.report(target)
    print(f"reports: {work}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
