#!/usr/bin/env python3
"""bench/unlock.py [--runs N] [--prompt FILE] [--model TIER]: the unlock test (see DEVELOPING.md).

For each case of bench/unlock/cases.jsonl, a fresh model of each vendor gets the prompt
(bench/unlock/prompt.txt by default) and the whole page, with the text that the reader read
before it when the case has one. Nothing of the complaint is in what the model gets. A case is
caught when the judge says that the answer flagged the words of the complaint. The judge is
more potent than the tested models: the tested models run at the tier low (--model sets
another), and the judge is Claude at the tier high. Only the judge gets the complaint. The
score is the part of the cases caught, over each vendor and each run.
"""
import json, os, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "bench"))
import agents  # noqa: E402
from components import parse  # noqa: E402
from score import Score  # noqa: E402

HERE = ROOT / "bench" / "unlock"


JUDGE = """A reviewer read a page and gave the answer below. Did the answer flag these words of the page as a problem, by a quote or by a clear reference to them?

The words: {complaint}

===== the answer =====
{answer}

Answer "yes" or "no" on the first line, and nothing else."""


def page_text(path):
    if path.suffix == ".html":
        return "\n\n".join(r["text"] for r in parse.run(str(path)) if r["kind"] not in ("blank", "comment"))
    return path.read_text(encoding="utf-8")


def flat(s):
    return re.sub(r"\s+", " ", s.replace("`", "")).lower()


def main():
    args = sys.argv[1:]
    runs = int(args[args.index("--runs") + 1]) if "--runs" in args else 3
    prompt = pathlib.Path(args[args.index("--prompt") + 1] if "--prompt" in args else HERE / "prompt.txt").read_text().strip()
    tier = args[args.index("--model") + 1] if "--model" in args else "low"
    judge_agent, judge_model = agents.resolve("claude", "high")
    if not os.environ.get("TMPDIR"):
        sys.exit("set TMPDIR to a directory that you own")
    os.environ.setdefault("WRAITER_CACHE", os.path.join(os.environ["TMPDIR"], "wraiter-bench-cache"))
    work = pathlib.Path(os.environ["TMPDIR"]) / "unlock"
    work.mkdir(exist_ok=True)
    score = Score()
    cases = [json.loads(l) for l in (HERE / "cases.jsonl").read_text().splitlines() if l.strip()]
    for vendor in ("claude", "codex"):
        agent, model = agents.resolve(vendor, tier)
        for run in range(1, runs + 1):
            os.environ["WRAITER_SAMPLE"] = str(run)
            for c in cases:
                body = ""
                if c.get("read_before"):
                    body += f"The reader read this text first:\n\n{page_text(HERE / 'pages' / c['read_before'])}\n\n"
                body += f"===== the page =====\n{page_text(HERE / 'pages' / c['page'])}"
                answer = agents.run(agent, "", f"{prompt}\n\n{body}", model, "high", str(work))
                verdict = agents.run(judge_agent, "", JUDGE.format(complaint=c["complaint"], answer=answer),
                                     judge_model, "high", str(work))
                caught = verdict.strip().lower().startswith("yes")
                score.add(f"{vendor} {model}", f"{c['page']}: {c['complaint'][:50]}", caught)
                quotes = len(re.findall(r'^\s*(?:[-*]|\d+\.)', answer, re.M))
                print(f"{vendor:6} run {run}  {c['page']:24} caught={caught}   items in the answer: {quotes}", flush=True)
                (work / f"{vendor}.{run}.{c['page']}.md").write_text(answer)
    score.report(0.9)
    print(f"answers: {work}")


if __name__ == "__main__":
    main()
