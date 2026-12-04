#!/usr/bin/env python3
"""Runs a reader with no context over a change, in reading order, and loops its stumbles to a writer.

An AI does not take in its finished text as a new reader does, so it does not act on what
is wrong with it. This tool makes each output the next input:

1. split    The PR text, the commit message, then each diff hunk that adds text for a
            person (comments, doc comments, test and suite names, log and error text,
            Markdown), with the code of the hunk. This is the order of a reviewer.
2. read     The reader, a `claude -p` call with no context, reads one part at a time and
            never sees ahead. It keeps a mental model (`state`): the terms that it was
            told, the terms that it guessed, the facts that it accepts, and its open
            questions. For each sentence it says what it now takes the sentence to mean,
            and where it stumbles.
3. answer   The writer, a second `claude -p` call that gets the whole change, gets the
            stumbles as its input. For each one it quotes a line before the stumble that
            answers it, or it writes a new version of the line.
4. reread   The reader reads each answer from the mental model that it had at that part.
            A stumble is closed when the reader no longer stumbles. Else its new stumble
            goes back to step 3, for at most --rounds rounds.

The reader and the writer are calls of the same kind of agent as the one that runs the tool
(`claude -p` or `codex exec`, see agents.py), with no settings and no saved session.

Usage:
  reading_compiler.py --repo REPO --base BASE --head HEAD --out PREFIX
                      [--text FILE ...] [--reader-knows TEXT] [--agent claude|codex]
                      [--reader-model M] [--writer-model M] [--effort E] [--jobs N] [--rounds N]

Each --text file is read before the diff, in the order given (the PR text with its title
on the first line, then the commit message). Writes PREFIX.md (one entry for each
stumble) and PREFIX.json (each part, each stumble, each answer and each reread). Set
TMPDIR to a directory that you own: the tool writes its prompts there.
"""
import argparse
import concurrent.futures
import copy
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coined_terms import human_text  # noqa: E402
import agents  # noqa: E402

DEFAULT_READER_KNOWS = "the language of the project and the general design of such a project"

READER_SYSTEM = (
    "You read a change to a software project. You know {knows}. You did not take part in any discussion of this change. "
    "You read it in order, one part at a time, and you never see what comes later. "
    "You have no tools."
)
WRITER_SYSTEM = (
    "You wrote a change to a software project. The reader knows {knows}. You know the whole change. A reader with no context read "
    "it in order and stumbled. You have no tools."
)

READ_TASK = """Your knowledge so far, from the parts that you already read (JSON):
{state}

The next part is {kind} at {where}:
----- text -----
{text}
----- end of text -----
{code}
Read the text sentence by sentence. A comment block, a test name, a log message and a bullet each count as one sentence. Read as a careful human reader does, with only your knowledge so far, the text and the code shown.

For each sentence give:
- "said": what you now take the sentence to mean, in one line;
- "stumbles": each place where your knowledge so far does not give the sentence what it needs. A sentence needs you to know what each of its terms names, which one meaning each of its phrases has, what each "the X", "it", "this" or "that" points to, and why each of its claims is true; and it needs to agree with what you already accept and with the code shown. Each place where one of these is missing is a stumble. Its kind names what is missing: "term" (what a term names), "two-readings" (which meaning), "referent" (what a word points to), "unsupported" (why a claim is true), "contradiction" (the sentence disagrees with your knowledge or with the code shown), or "link" (a link text and what its lines show). For each stumble give the exact phrase, its kind, its severity, the question that you would ask, and your guess.

The severity is "blocks" when you cannot go on with certainty: you must guess, however easy the guess, or the sentence disagrees with what you can see. The severity is "slows" when the same sentence gives what is missing at once, or when you only want to check a claim against code that is not shown. Most sentences have no stumble. Do not list a stumble only to have one.

Do not report style, grammar, length, tone or formatting. Do not report a code identifier that the code shown defines, or a well-known name of the language or of its libraries.

Then update your knowledge: each term that you learned ("told" if the text said what it is, "guessed" if you guessed), the facts that you now accept, and the questions of your knowledge that this part answered.

Answer with one JSON object and nothing else:
{{"sentences": [{{"text": "...", "said": "...", "stumbles": [{{"phrase": "...", "kind": "term|two-readings|referent|unsupported|contradiction|link", "severity": "blocks|slows", "question": "...", "guess": "..."}}]}}],
 "learned": [{{"term": "...", "meaning": "...", "source": "told|guessed"}}],
 "facts": ["..."],
 "answered": ["..."]}}
"""

ANSWER_TASK = """A reader with no context read your change in order, and stumbled at the places listed at the end. The reader has only the lines before each stumble, so a later line does not help it.

For each stumble, give one result:
- "answered-before": a line BEFORE the stumble already answers the question. Quote that line exactly.
- "rewrite": give the full new text of the line (the whole sentence, the whole comment block with its comment marks and its indentation, the whole test name, or the whole bullet), so that a reader with the same knowledge does not stumble. Name the thing exactly: what it is and where it comes from. Use the words of the code and of its base branch. Do not make up a new term. Keep the length close to the old text.
{style}
===== the text =====
{texts}

===== the diff =====
{diff}

===== the stumbles =====
{stumbles}

Answer with one JSON object and nothing else:
{{"answers": [{{"id": "...", "result": "answered-before|rewrite", "quote": "...", "new_text": "..."}}]}}
"""

REREAD_TASK = """Your knowledge so far, from the parts that you already read (JSON):
{state}

At {where} you stumbled on "{phrase}" ({kind}). You asked: {question}

{offer}

Read it with only your knowledge so far. If a person still has to stop and guess at a phrase of it, even if the guess is easy, list that stumble. Same rules as before: terms that you cannot place, two readings, no referent, unsupported claims, contradictions. No style, grammar, length or tone. Do not list a stumble only to have one.

Answer with one JSON object and nothing else:
{{"closed": true|false, "stumbles": [{{"phrase": "...", "kind": "...", "question": "...", "guess": "..."}}]}}
"""


def ask(system, prompt, model, effort, workdir, agent="claude"):
    """One call of the agent (see agents.py). Returns a JSON object."""
    for attempt in range(2):
        out = agents.run(agent, system, prompt, model, effort, workdir)
        start, end = out.find("{"), out.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(out[start:end + 1])
            except json.JSONDecodeError:
                pass
        prompt = prompt + "\n\nYour last answer was not one valid JSON object. Answer with the JSON object only."
    # A reader that gives no answer must stop the run: an empty result would read as a clean text.
    raise agents.AgentError(f"no JSON object in two answers: {out[-300:]}")


def text_segments(paths):
    """The segments of each text file: its first line as a title, then each block."""
    segs = []
    for path in paths:
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            body = f.read().strip("\n")
        blocks = re.split(r"\n\s*\n", body)
        heading = ""
        for i, block in enumerate(blocks):
            block = block.strip()
            if not block:
                continue
            if i == 0 and "\n" in block:
                first, rest = block.split("\n", 1)
                segs.append({"kind": "the title", "where": f"{name}:title", "text": first, "code": ""})
                block = rest.strip()
                if not block:
                    continue
            elif i == 0:
                segs.append({"kind": "the title", "where": f"{name}:title", "text": block, "code": ""})
                continue
            if re.match(r"^#{1,6} ", block) and "\n" not in block:
                heading = block.lstrip("# ")
                continue
            if re.match(r"^#{1,6} ", block):
                heading, block = block.split("\n", 1)
                heading = heading.lstrip("# ")
            kind = "a list" if block.lstrip().startswith(("* ", "- ")) else "a paragraph"
            where = f"{name}, section {heading}" if heading else name
            segs.append({"kind": kind, "where": where, "text": block, "code": ""})
    return segs


def diff_segments(repo, base, head):
    """One segment for each diff hunk that adds human-readable text, with the hunk as code."""
    out = subprocess.run(["git", "-C", repo, "diff", "--no-color", "-U2", f"{base}..{head}"],
                         check=True, capture_output=True, text=True, errors="replace").stdout
    segs, path, hunk, units, lineno = [], None, [], [], 0

    def flush():
        if path and units:
            code = "\n".join(hunk[:60])
            segs.append({"kind": "added text in the diff", "where": f"{path}:{units[0][0]}",
                         "text": "\n".join(f"L{n}: {t}" for n, t in units),
                         "code": f"The code of the hunk, for context:\n{code}\n", "path": path})

    for line in out.splitlines():
        if line.startswith("diff --git"):
            flush()
            path, hunk, units = None, [], []
        elif line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@"):
            flush()
            hunk, units = [], []
            lineno = int(re.search(r"\+(\d+)", line).group(1))
        elif path and line[:1] in ("+", " ", "-"):
            hunk.append(line)
            if line.startswith("+"):
                text = human_text(path, line[1:]).strip()
                if text:
                    units.append((lineno, text))
            if not line.startswith("-"):
                lineno += 1
    flush()
    return segs


def fold(state, result, where):
    """Adds what the reader learned from one segment to its knowledge."""
    for t in result.get("learned", []):
        if t.get("term"):
            state["terms"][t["term"]] = {"meaning": t.get("meaning", ""),
                                         "source": t.get("source", ""), "at": where}
    state["facts"] = (state["facts"] + result.get("facts", []))[-60:]
    state["answered"] = (state["answered"] + result.get("answered", []))[-30:]
    for s in result.get("sentences", []):
        for st in s.get("stumbles", []):
            state["open"].append({"at": where, "question": st.get("question", "")})
    state["open"] = state["open"][-30:]


def read_run(segs, state, a, workdir):
    """Reads the parts in order from `state`. Returns (part, state before, result) rows."""
    rows = []
    for seg in segs:
        print(f"read {seg['where']}", file=sys.stderr, flush=True)
        before = copy.deepcopy(state)
        prompt = READ_TASK.format(state=json.dumps(state, indent=1), kind=seg["kind"],
                                  where=seg["where"], text=seg["text"], code=seg["code"])
        result = ask(READER_SYSTEM.format(knows=a.reader_knows), prompt, a.reader_model, a.effort, workdir, a.agent)
        fold(state, result, seg["where"])
        rows.append((seg, before, result))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", required=True)
    ap.add_argument("--out", required=True, help="the prefix of the .md and .json outputs")
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--agent", choices=agents.AGENTS, default="auto",
                    help="claude or codex: the same kind as the agent that runs the tool (auto)")
    ap.add_argument("--reader-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    ap.add_argument("--writer-model", help="a model tier (low, medium, high, max) or a model name; the default is the tier high (see agents.py)")
    ap.add_argument("--effort", default="high", help="the effort level (low, medium, high, xhigh, max); the default is high")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--batch", type=int, default=15, help="the stumbles in each call of the writer")
    ap.add_argument("--style", default="", help="the style rules of the change under review, which the writer follows in its rewrites")
    ap.add_argument("--resume", action="store_true",
                    help="take the read phase from PREFIX.read.json when it exists")
    ap.add_argument("--reader-knows", default=DEFAULT_READER_KNOWS,
                    help="what the reader knows before it reads: the language of the project and the domain of its code")
    a = ap.parse_args()
    agent = a.agent
    a.agent, a.reader_model = agents.resolve(agent, a.reader_model)
    a.agent, a.writer_model = agents.resolve(agent, a.writer_model)
    tmp = os.environ.get("TMPDIR")
    if not tmp:
        print("set TMPDIR to a directory that you own: the tool writes its prompts there", file=sys.stderr)
        return 2
    workdir = tempfile.mkdtemp(prefix="reader-", dir=tmp)

    # 1, 2: the texts in order, then each file of the diff from the state after the texts.
    checkpoint = a.out + ".read.json"
    if a.resume and os.path.exists(checkpoint):
        with open(checkpoint, encoding="utf-8") as f:
            rows = [tuple(r) for r in json.load(f)]
        print(f"resumed {len(rows)} parts from {checkpoint}", file=sys.stderr)
    else:
        state = {"terms": {}, "facts": [], "open": [], "answered": []}
        rows = read_run(text_segments(a.text), state, a, workdir)
        by_file = {}
        for seg in diff_segments(a.repo, a.base, a.head):
            by_file.setdefault(seg["path"], []).append(seg)
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            futures = [pool.submit(read_run, segs, copy.deepcopy(state), a, workdir)
                       for segs in by_file.values()]
            for f in futures:
                rows.extend(f.result())
        with open(checkpoint, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=1)

    stumbles = []
    for seg, before, result in rows:
        for s in result.get("sentences", []):
            for st in s.get("stumbles", []):
                stumbles.append({"id": f"s{len(stumbles) + 1}", "where": seg["where"],
                                 "line": s.get("text", ""), "phrase": st.get("phrase", ""),
                                 "kind": st.get("kind", ""),
                                 "severity": st.get("severity", "blocks"),
                                 "question": st.get("question", ""),
                                 "guess": st.get("guess", ""), "state": before, "rounds": []})
                stumbles[-1]["first"] = {k: stumbles[-1][k] for k in ("line", "phrase", "kind", "question", "guess")}
    blocking = [s for s in stumbles if s["severity"] != "slows"]
    print(f"read {len(rows)} parts: {len(blocking)} stumbles that block, "
          f"{len(stumbles) - len(blocking)} that slow", file=sys.stderr)

    # 3, 4: the stumbles go to the writer, and each answer goes back to the reader.
    texts = "\n\n".join(open(p, encoding="utf-8").read() for p in a.text)
    diff = subprocess.run(["git", "-C", a.repo, "diff", "--no-color", f"{a.base}..{a.head}"],
                          check=True, capture_output=True, text=True, errors="replace").stdout
    open_ids = [s["id"] for s in blocking]
    by_id = {s["id"]: s for s in stumbles}
    for rnd in range(1, a.rounds + 1):
        if not open_ids:
            break
        batches = [open_ids[i:i + a.batch] for i in range(0, len(open_ids), a.batch)]

        def answer(batch):
            listing = json.dumps([{k: by_id[i][k] for k in ("id", "where", "line", "phrase", "kind", "question", "guess")}
                                  for i in batch], indent=1)
            print(f"round {rnd}: the writer answers {len(batch)} stumbles", file=sys.stderr, flush=True)
            return ask(WRITER_SYSTEM.format(knows=a.reader_knows),
                       ANSWER_TASK.format(texts=texts, diff=diff, stumbles=listing,
                                          style=f"\nThe style rules of the project: {a.style}\n" if a.style else ""),
                       a.writer_model, a.effort, workdir, a.agent).get("answers", [])

        answer_of = {}
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for answers in pool.map(answer, batches):
                answer_of.update({x.get("id"): x for x in answers})

        def reread(sid):
            s, ans = by_id[sid], answer_of.get(sid, {})
            if ans.get("result") == "answered-before":
                offer = f"The author says that this earlier line answers your question:\n{ans.get('quote', '')}\nDoes it?"
            else:
                offer = f"The author wrote the line again. The new text is:\n{ans.get('new_text', '')}"
            prompt = REREAD_TASK.format(state=json.dumps(s["state"], indent=1), where=s["where"],
                                        phrase=s["phrase"], kind=s["kind"], question=s["question"],
                                        offer=offer)
            return sid, ans, ask(READER_SYSTEM.format(knows=a.reader_knows), prompt, a.reader_model, a.effort, workdir, a.agent)

        still = []
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
            for sid, ans, back in pool.map(reread, open_ids):
                s = by_id[sid]
                s["rounds"].append({"round": rnd, "answer": ans, "reread": back})
                if not back.get("closed", False):
                    still.append(sid)
                    nxt = (back.get("stumbles") or [{}])[0]
                    if nxt.get("question"):
                        s["line"] = ans.get("new_text") or s["line"]
                        s.update({k: nxt.get(k, s[k]) for k in ("phrase", "kind", "question", "guess")})
        open_ids = still

    # Output.
    with open(a.out + ".json", "w", encoding="utf-8") as f:
        json.dump({"segments": [{"seg": seg, "result": result} for seg, _, result in rows],
                   "stumbles": stumbles}, f, indent=1)
    closed = [s for s in blocking if s["id"] not in open_ids]
    slowing = [s for s in stumbles if s["severity"] == "slows"]
    with open(a.out + ".md", "w", encoding="utf-8") as f:
        f.write(f"# Reading of {a.base}..{a.head}\n\n{len(rows)} parts. {len(blocking)} stumbles block a "
                f"reader: {len(closed)} closed, {len(open_ids)} still open after {a.rounds} rounds. "
                f"{len(slowing)} more only slow a reader, and are listed at the end.\n")
        for s in blocking:
            last = s["rounds"][-1] if s["rounds"] else {}
            ans = last.get("answer", {})
            state = "OPEN" if s["id"] in open_ids else "closed"
            first = s.get("first", s)
            f.write(f"\n## {s['where']} ({state})\n\n- line: {first['line']}\n- phrase: \"{first['phrase']}\" ({first['kind']})\n"
                    f"- reader asks: {first['question']}\n- reader guessed: {first['guess']}\n")
            done = state == "closed"
            if ans.get("result") == "answered-before":
                label = "the reader agrees that an earlier line answers it" if done else "the writer quotes an earlier line, and the reader still stumbles"
                f.write(f"- {label}: {ans.get('quote', '')}\n")
            elif ans:
                label = "accepted rewrite" if done else "last rewrite, and the reader still stumbles"
                f.write(f"- {label}: {ans.get('new_text', '')}\n")
            if state == "OPEN":
                back = last.get("reread", {})
                f.write(f"- reader on the last answer: {json.dumps(back.get('stumbles', []))}\n")
        f.write("\n## Stumbles that only slow a reader\n\n")
        for s in slowing:
            f.write(f"- {s['where']}: \"{s['phrase']}\" ({s['kind']}): {s['question']}\n")
    print(f"{a.out}.md: {len(blocking)} blocking stumbles, {len(closed)} closed, {len(open_ids)} open, "
          f"{len(slowing)} slowing")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except agents.AgentError as e:
        print(f"the agent failed, so nothing was read: {e}", file=sys.stderr)
        sys.exit(3)
