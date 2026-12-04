#!/usr/bin/env python3
"""bench/needs.py: run `wraiter.py needs` on each fixture of bench/needs-fixtures/, and score it.

A fixture is a directory with:
- `source.md`: a draft, made up for the bench;
- `facts.md`: the facts of its subject;
- `knows`: what the reader knows;
- `read-before.md`, if the reader read a text before this one (for example a README);
- `FORM.json` for each form that the fixture judges the draft as (a name of forms/):
  {"retract": [WORDS, ...], "keep": [WORDS, ...], "gaps": [[WORD, ...], ...]}.

A "retract" entry passes when the sentence that has WORDS is retracted. A "keep" entry
passes when the sentence that has WORDS stays: a retracted "keep" sentence is a wrong cut.
A "gaps" entry passes when a gap of the report has one of its words. The same draft under
two forms tests that the judgment follows the form: a sentence that one form retracts and
another form keeps.

`bench/needs.py archived` runs the first form of the workflow, in archive/needs_v1/, to
compare with. The bench runs at the model tier low and the effort level high, with the cache of
bench/run.py (WRAITER_MODEL, WRAITER_EFFORT and WRAITER_CACHE set others). Set TMPDIR to a
directory that you own.
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = pathlib.Path(__file__).resolve().parent / "needs-fixtures"
LINE = re.compile(r"^- (KEEP|RETRACT) (S\d+)(?: \[[^\]]*\])?: (.*)$")


def parse(report):
    """The sentences ([(kept, text)]) and the gaps ([text]) of a report of `wraiter.py needs`."""
    part, sentences, gaps = "", [], []
    for line in report.splitlines():
        if line.startswith("## "):
            part = line[3:]
            continue
        m = LINE.match(line)
        if part == "Sentences" and m:
            sentences.append((m.group(1) == "KEEP", m.group(3)))
        elif part == "Gaps" and line.startswith("- "):
            gaps.append(line.lower())
    return sentences, gaps


def main():
    archived = sys.argv[1:] == ["archived"]
    if sys.argv[1:] not in ([], ["archived"]):
        print("usage: bench/needs.py [archived]", file=sys.stderr)
        return 2
    if not os.environ.get("TMPDIR"):
        print("set TMPDIR to a directory that you own", file=sys.stderr)
        return 2
    os.environ.setdefault("WRAITER_MODEL", "low")
    os.environ.setdefault("WRAITER_EFFORT", "high")
    os.environ.setdefault("WRAITER_CACHE", os.path.join(os.environ["TMPDIR"], "wraiter-bench-cache"))
    work = pathlib.Path(tempfile.mkdtemp(prefix="bench-needs-", dir=os.environ["TMPDIR"]))
    totals = [0] * 6
    for fx in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
        for case in sorted(fx.glob("*.json")):
            form, want = case.stem, json.loads(case.read_text(encoding="utf-8"))
            out = work / f"{fx.name}.{form}.md"
            command = [str(ROOT / "archive" / "needs_v1" / "run.py")] if archived else [str(ROOT / "wraiter.py"), "needs"]
            cmd = [sys.executable, *command, "--in", str(fx / "source.md"),
                   "--out", str(out), "--form", form, "--facts", str(fx / "facts.md"),
                   "--reader-knows", (fx / "knows").read_text().strip(), "--effort", os.environ["WRAITER_EFFORT"]]
            if (fx / "read-before.md").exists():
                cmd += ["--read-before", str(fx / "read-before.md")]
            done = subprocess.run(cmd, capture_output=True, text=True)
            if done.returncode != 0:
                print(f"{fx.name} {form}: the command failed: {done.stderr.strip()[-300:]}", file=sys.stderr)
                return 1
            sentences, gaps = parse(pathlib.Path(str(out) + ".needs.md").read_text(encoding="utf-8"))

            def kept(words):
                hits = [k for k, text in sentences if words.lower() in text.lower()]
                return hits[0] if hits else None

            cut = sum(kept(w) is False for w in want["retract"])
            wrong = sum(kept(w) is False for w in want["keep"])
            found = sum(any(any(w.lower() in g for w in ws) for g in gaps) for ws in want["gaps"])
            row = [cut, len(want["retract"]), wrong, len(want["keep"]), found, len(want["gaps"])]
            totals = [t + x for t, x in zip(totals, row)]
            print(f"{fx.name:12} {form:10} retracted {cut}/{row[1]}   wrong cuts {wrong}/{row[3]}   "
                  f"gaps {found}/{row[5]}")
    print(f"{'total':23} retracted {totals[0]}/{totals[1]}   wrong cuts {totals[2]}/{totals[3]}   "
          f"gaps {totals[4]}/{totals[5]}")
    print(f"reports: {work}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
