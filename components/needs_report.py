"""needs_report: writes the needs, the need of each sentence and the gaps, to the option `out`.

Each sentence is on one line: "- KEEP S1 [N1, N2]: text" or "- RETRACT S4: text (why)".
Each gap is on one line: "- N3: need (why)".
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(records, out, form_name, name):
    records = list(records)
    needs = next((r["needs"] for r in records if "needs" in r), [])
    gaps = next((r["gaps"] for r in records if "gaps" in r), [])
    sentences = [s for r in records for s in r.get("sentences", [])]
    cut = [s for s in sentences if "serves" in s and not s["serves"]]
    with open(out, "w", encoding="utf-8") as f:
        f.write(f"# wraiter needs of {os.path.basename(name)}, as {form_name}\n\n"
                f"{len(needs)} needs. {len(sentences)} sentences: {len(cut)} serve no need. "
                f"{len(gaps)} needs have no sentence.\n\n## Needs\n\n")
        for n in needs:
            f.write(f"- {n.get('id')}: {n.get('need', '')} ({n.get('why', '')})\n")
        f.write("\n## Sentences\n\n")
        for s in sentences:
            if s in cut:
                f.write(f"- RETRACT {s['id']}: {s['text']} ({s.get('why', '')})\n")
            else:
                fix = (f" (trimmed to: {s['repaired']}; dropped: {s['trimmed']})" if "trimmed" in s
                       else f" (repaired: {s['repaired']})" if "repaired" in s else "")
                f.write(f"- KEEP {s['id']} [{', '.join(s.get('serves', []))}]: {s['text']}{fix}\n")
        f.write("\n## Gaps\n\n")
        for n in needs:
            if n.get("id") in gaps:
                f.write(f"- {n['id']}: {n.get('need', '')} ({n.get('why', '')})\n")
    print(f"{out}: {len(cut)} of {len(sentences)} sentences serve no need, {len(gaps)} gaps", file=sys.stderr)
    yield from records
