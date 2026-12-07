"""rewrite: the writer writes each block again until the reader reads it with no stumble."""
from components import apply, attach_code, attach_links, limit, parse, propose, read, report, reread, rounds, select, walk
from pipe import pipeline


def run(path, out, knows, context=(), repo=None, style="", skip_kinds=(), skip_sections=(), read_before=()):
    return pipeline(parse.run(path), attach_code.run, (attach_links.run, {"repo": repo}),
                    (walk.run, {"steps": [(read.one, {"knows": knows, "read_before": read_before}),
                                          (select.one, {"skip_kinds": skip_kinds, "skip_sections": skip_sections}),
                                          (rounds.one, {"steps": [
                                              (propose.one, {"knows": knows, "context": context, "style": style}),
                                              limit.one,
                                              (reread.one, {"knows": knows, "read_before": read_before}),
                                          ]})]}),
                    (apply.run, {"out": out}),
                    (report.run, {"out": out + ".log.md", "form": "rewrite", "name": path}))
