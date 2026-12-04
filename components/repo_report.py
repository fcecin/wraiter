"""repo_report: lists each text of a repository run, its form and its reports, to the option `out`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(records, out):
    records = list(records)
    with open(out, "w", encoding="utf-8") as f:
        f.write("# wraiter run of a repository\n\n| Text | Form | Changed | Reports |\n|---|---|---|---|\n")
        for r in records:
            f.write(f"| {r['id']} | {r.get('form', '')} | {'yes' if r.get('changed') else 'no'} | "
                    + ", ".join(os.path.basename(p) for p in r.get("reports", [])) + " |\n")
    print(f"repo_report: {out}", file=sys.stderr, flush=True)
    yield from records
