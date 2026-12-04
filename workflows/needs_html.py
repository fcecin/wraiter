"""needs_html: removes from an HTML page each sentence that its reader does not need, or that tells again what the reader read before."""
from components import apply_html, map_needs, needs, needs_report, orphans, parse, recheck_cuts, restatements, retract, sentences, trim, unrestate
from pipe import pipeline


def run(path, out, form, knows, facts, goal=None, read_before=()):
    return pipeline(parse.run(path), sentences.run,
                    (needs.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal, "read_before": read_before}),
                    map_needs.run,
                    (orphans.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal}),
                    (restatements.run, {"against": read_before}), (unrestate.run, {"form_name": form}),
                    retract.run, recheck_cuts.run, retract.run, trim.run, retract.run, (apply_html.run, {"source": path, "out": out}),
                    (needs_report.run, {"out": out + ".needs.md", "form_name": form, "name": path}))
