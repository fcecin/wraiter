"""phrasing_html: puts the words of the field in place of each phrase of a page that its people would not write."""
from components import parse, phrasing, phrasing_report, rephrase_html, sentences
from pipe import pipeline


def run(path, out, form, knows):
    return pipeline(parse.run(path), sentences.run, (phrasing.run, {"form_name": form, "knows": knows}),
                    (rephrase_html.run, {"source": path, "out": out}),
                    (phrasing_report.run, {"out": out + ".phrasing.md", "name": path}))
