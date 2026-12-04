"""report: writes a Markdown report of the records for a person, to the option `out`.

`form` "read" lists the stumbles of each block. `form` "rewrite" lists each change of a
writer with the stumbles that caused it, and the stumbles that stay open.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def quote(text):
    return "> " + text.replace("\n", "\n> ")


def run(records, out, form, name):
    records = list(records)
    with open(out, "w", encoding="utf-8") as f:
        if form == "read":
            rows = [r for r in records if r.get("reading", {}).get("stumbles")]
            nall = sum(len(r["reading"]["stumbles"]) for r in rows)
            nblock = sum(1 for r in rows for s in r["reading"]["stumbles"] if s.get("severity", "blocks") != "slows")
            f.write(f"# wraiter read of {os.path.basename(name)}\n\n"
                    f"{nblock} blocking stumbles, {nall} in all, in {len(rows)} blocks.\n")
            for r in rows:
                f.write(f"\n## {r['reading']['where']}\n\n{quote(r.get('current', r['text']))}\n\n")
                for st in r["reading"]["stumbles"]:
                    f.write(f"- [{st.get('severity', 'blocks')}, {st.get('kind', '')}] \"{st.get('phrase', '')}\": "
                            f"{st.get('question', '')} Guess: {st.get('guess', '')}\n")
            print(f"{out}: {nblock} blocking stumbles, {nall} in all", file=sys.stderr)
        else:
            log = [(r["reading"]["where"], e) for r in records for e in r.get("log", [])]
            changed = sum(1 for _, e in log if "new" in e)
            still = sum(1 for _, e in log if "open" in e)
            f.write(f"# wraiter rewrite of {os.path.basename(name)}\n\n{changed} rewrites. "
                    f"{still} blocks still have a blocking stumble.\n")
            for where, e in log:
                f.write(f"\n## {where}\n\n")
                if "new" in e:
                    f.write(f"Round {e['round']}. The reader stumbled:\n")
                    for st in e["stumbles"]:
                        f.write(f"- \"{st.get('phrase', '')}\": {st.get('question', '')}\n")
                    f.write("\nThe writer changed:\n")
                    for c in e["changes"]:
                        f.write(f"- {c}\n")
                    f.write(f"\nOld:\n\n{quote(e['old'])}\n\nNew:\n\n{quote(e['new'])}\n")
                elif "open" in e:
                    f.write("Still open after the last round:\n")
                    for st in e["open"]:
                        f.write(f"- \"{st.get('phrase', '')}\": {st.get('question', '')}\n")
                else:
                    f.write(f"Kept the block: {e['kept']}.\n")
            print(f"{out}: {changed} rewrites, {still} blocks still open", file=sys.stderr)
    yield from records
