#!/usr/bin/env python3
"""bench/needs.py [archived] [cases] [--runs N] [--target P]: score the needs workflow.

It runs `wraiter.py needs` on each fixture of bench/needs-fixtures/ (or with `cases`, on each
real case of bench/cases/), N times (3 by default). A fixture or a case is a directory with:
- `source.md` or `source.html`: the text;
- `facts.md`, or a directory `facts/`: the facts of its subject;
- `knows`: what the reader knows;
- `read-before.*`, if the reader read a text before this one (for example a README);
- `FORM.json` for each form that the text is judged as (a name of forms/):
  {"retract": [WORDS, ...], "keep": [WORDS, ...], "gaps": [[WORD, ...], ...], "absent": [WORDS, ...], "present": [WORDS, ...], "implies": [[WORDS, WORDS], ...]}.

A "retract" entry passes when the sentence that has WORDS is retracted. A "keep" entry
passes when the sentence that has WORDS stays. A "gaps" entry passes when a gap of the
report has one of its words. An "absent" entry passes when the new text does not have WORDS,
for example a word that points back to a cut sentence. A "present" entry passes when the new
text has WORDS. An "implies" pair passes when the new text has the second WORDS, or does not
have the first: for example a lead-in that stays only with the list that it leads into. The same draft under two forms tests that the judgment follows
the form. A model gives another answer on each run, so each run is one sample, and the bench
gives the part of all the checks that passed, against a target (0.9 by default, see
bench/score.py). It exits with 1 under the target.

`archived` runs the first form of the workflow, in archive/needs_v1/, to compare with. The
bench runs at the model tier low and the effort level high, with the cache of bench/run.py
(WRAITER_MODEL, WRAITER_EFFORT and WRAITER_CACHE set others). Each run has its own answers
in the cache, so a bench again after a change of no prompt makes no model call. Set TMPDIR
to a directory that you own.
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
FIXTURES = pathlib.Path(__file__).resolve().parent / "needs-fixtures"
CASES = pathlib.Path(__file__).resolve().parent / "cases"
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


def inputs(fx):
    """The source, the facts and the texts read before of a fixture or a case."""
    source = next(fx.glob("source.*"))
    facts = [fx / "facts.md"] if (fx / "facts.md").exists() else sorted(
        f for f in (fx / "facts").rglob("*") if f.is_file())
    read_before = sorted(fx.glob("read-before*"))
    return source, facts, read_before


def main():
    words, runs, target = options(sys.argv[1:], ("archived", "cases"))
    archived, sets = "archived" in words, [CASES] if "cases" in words else [FIXTURES]
    if not os.environ.get("TMPDIR"):
        print("set TMPDIR to a directory that you own", file=sys.stderr)
        return 2
    os.environ.setdefault("WRAITER_MODEL", "low")
    os.environ.setdefault("WRAITER_EFFORT", "high")
    os.environ.setdefault("WRAITER_CACHE", os.path.join(os.environ["TMPDIR"], "wraiter-bench-cache"))
    work = pathlib.Path(tempfile.mkdtemp(prefix="bench-needs-", dir=os.environ["TMPDIR"]))
    score = Score()
    for run in range(1, runs + 1):
        env = {**os.environ, "WRAITER_SAMPLE": str(run)}
        for fx in sorted(p for d in sets for p in d.iterdir() if p.is_dir()):
            source, facts, read_before = inputs(fx)
            for case in sorted(fx.glob("*.json")):
                form, want = case.stem, json.loads(case.read_text(encoding="utf-8"))
                out = work / f"{fx.name}.{form}.{run}"
                command = [str(ROOT / "archive" / "needs_v1" / "run.py")] if archived else [str(ROOT / "wraiter.py"), "needs"]
                cmd = [sys.executable, *command, "--in", str(source), "--out", str(out), "--form", form,
                       "--reader-knows", (fx / "knows").read_text().strip(), "--effort", os.environ["WRAITER_EFFORT"]]
                cmd += [x for f in facts for x in ("--facts", str(f))]
                if not archived:
                    cmd += [x for f in read_before for x in ("--read-before", str(f))]
                done = subprocess.run(cmd, capture_output=True, text=True, env=env)
                if done.returncode != 0:
                    print(f"{fx.name} {form}: the command failed: {done.stderr.strip()[-300:]}", file=sys.stderr)
                    return 1
                sentences, gaps = parse(pathlib.Path(str(out) + ".needs.md").read_text(encoding="utf-8"))

                def kept(words):
                    hits = [k for k, text in sentences if words.lower() in text.lower()]
                    return hits[0] if hits else None

                name = f"{fx.name} as {form}"
                row = [0, 0, 0]
                for w in want["retract"]:
                    row[0] += kept(w) is False
                    score.add(name, f"retract \"{w}\"", kept(w) is False)
                for w in want["keep"]:
                    row[1] += kept(w) is False
                    score.add(name, f"keep \"{w}\"", kept(w) is not False)
                if want.get("present"):
                    text = pathlib.Path(str(out)).read_text(encoding="utf-8") if pathlib.Path(str(out)).exists() else ""
                    for w in want["present"]:
                        score.add(name, f"present in the new text \"{w}\"", w in text)
                if want.get("absent"):
                    text = pathlib.Path(str(out)).read_text(encoding="utf-8") if pathlib.Path(str(out)).exists() else ""
                    for w in want["absent"]:
                        score.add(name, f"absent from the new text \"{w}\"", w not in text)
                for first, second in want.get("implies", []):
                    text = pathlib.Path(str(out)).read_text(encoding="utf-8") if pathlib.Path(str(out)).exists() else ""
                    score.add(name, f"\"{first}\" only with \"{second}\"", first not in text or second in text)
                for ws in want["gaps"]:
                    found = any(any(w.lower() in g for w in ws) for g in gaps)
                    row[2] += found
                    score.add(name, f"gap {ws}", found)
                print(f"run {run}  {fx.name:14} {form:10} retracted {row[0]}/{len(want['retract'])}   "
                      f"wrong cuts {row[1]}/{len(want['keep'])}   gaps {row[2]}/{len(want['gaps'])}")
    ok = score.report(target)
    print(f"reports: {work}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
