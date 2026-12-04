"""needs_check: reports the need of each sentence and the gaps, and does not change the text.

It takes Markdown or an HTML page.
"""
from components import map_needs, needs, needs_report, orphans, parse, restatements, sentences, unrestate
from pipe import pipeline


def run(path, out, form, knows, facts, goal=None, read_before=()):
    return pipeline(parse.run(path), sentences.run,
                    (needs.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal, "read_before": read_before}),
                    map_needs.run,
                    (orphans.run, {"form_name": form, "knows": knows, "facts": facts, "goal": goal}),
                    (restatements.run, {"against": read_before}), (unrestate.run, {"form_name": form}), (needs_report.run, {"out": out, "form_name": form, "name": path}))
