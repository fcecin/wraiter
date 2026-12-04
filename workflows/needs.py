"""needs: keeps only the sentences that the reader of the form needs, and lists the gaps."""
from components import apply, map_needs, needs, needs_report, orphans, parse, retract, sentences
from pipe import pipeline


def run(path, out, form, knows, facts, goal=None):
    return pipeline(parse.run(path), sentences.run,
                    (needs.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal}),
                    map_needs.run,
                    (orphans.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal}), retract.run, (apply.run, {"out": out}),
                    (needs_report.run, {"out": out + ".needs.md", "form_name": form, "name": path}))
