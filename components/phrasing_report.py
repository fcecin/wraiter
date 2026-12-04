"""phrasing_report: lists each phrase that `phrasing` found, with its plain words, to the option `out`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(records, out, name):
    records = list(records)
    units = [r for r in records if "phrasing" in r] + [s for r in records for s in r.get("sentences", []) if "phrasing" in s]
    missed = next((r["not_rephrased"] for r in records if "not_rephrased" in r), [])
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# wraiter phrasing of {os.path.basename(name)}\n\n")
        for u in units:
            for p in u["phrasing"]:
                mark = " (not replaced)" if p["phrase"] in missed else ""
                f.write(f"- \"{p['phrase']}\" -> \"{p['plain']}\"{mark}: {p['why']}\n")
    yield from records
