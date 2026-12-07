"""read: the reader reads a Markdown text or an HTML page, and the report lists each stumble."""
from components import attach_code, attach_links, parse, read, report, walk
from pipe import pipeline


def run(path, out, knows, repo=None, read_before=()):
    return pipeline(parse.run(path), attach_code.run, (attach_links.run, {"repo": repo}),
                    (walk.run, {"steps": [(read.one, {"knows": knows, "read_before": read_before})]}),
                    (report.run, {"out": out, "form": "read", "name": path}))
