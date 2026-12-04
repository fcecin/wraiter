#!/usr/bin/env python3
"""bench/phrasing.py [--runs N] [--target P]: score `wraiter.py phrasing` on bench/phrasing-fixtures/.

A fixture has `source.html`, `knows`, and `FORM.json`: {"flag": [WORDS, ...], "keep": [WORDS, ...]}.
A "flag" entry passes when a phrase of the report has WORDS in it (no difference between capital
and small letters), or WORDS have one of its phrases in them. A "keep" entry passes when no
phrase of the report overlaps WORDS. The judge is the model of the other vendor, at the tier
of WRAITER_MODEL (low by default). See bench/score.py for the score and the target.
"""
import json, os, pathlib, re, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from score import Score, options  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = pathlib.Path(__file__).resolve().parent / "phrasing-fixtures"
LINE = re.compile(r'^- "(.*?)" -> ')


def main():
    _, runs, target = options(sys.argv[1:], ())
    if not os.environ.get("TMPDIR"):
        print("set TMPDIR to a directory that you own", file=sys.stderr)
        return 2
    os.environ.setdefault("WRAITER_MODEL", "low")
    os.environ.setdefault("WRAITER_EFFORT", "high")
    os.environ.setdefault("WRAITER_CACHE", os.path.join(os.environ["TMPDIR"], "wraiter-bench-cache"))
    work = pathlib.Path(tempfile.mkdtemp(prefix="bench-phrasing-", dir=os.environ["TMPDIR"]))
    score = Score()
    for run in range(1, runs + 1):
        env = {**os.environ, "WRAITER_SAMPLE": str(run)}
        for fx in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
            for case in sorted(fx.glob("*.json")):
                form, want = case.stem, json.loads(case.read_text())
                out = work / f"{fx.name}.{form}.{run}.html"
                done = subprocess.run([sys.executable, str(ROOT / "wraiter.py"), "phrasing", "--in", str(fx / "source.html"),
                                       "--out", str(out), "--form", form, "--reader-knows", (fx / "knows").read_text().strip(),
                                       "--effort", os.environ["WRAITER_EFFORT"]], capture_output=True, text=True, env=env)
                if done.returncode != 0:
                    print(f"{fx.name}: the command failed: {done.stderr.strip()[-300:]}", file=sys.stderr)
                    return 1
                phrases = [m.group(1).lower().replace("`", "") for l in pathlib.Path(str(out) + ".phrasing.md").read_text().splitlines()
                           if (m := LINE.match(l))]
                hit = lambda w: any(w.lower() in p or p in w.lower() for p in phrases)
                for w in want["flag"]:
                    score.add(f"{fx.name} as {form}", f"flag \"{w}\"", hit(w))
                for w in want["keep"]:
                    score.add(f"{fx.name} as {form}", f"keep \"{w}\"", not hit(w))
                print(f"run {run}  {fx.name} {form}: {len(phrases)} phrases: {phrases}")
    ok = score.report(target)
    print(f"reports: {work}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
