"""edit_pages: runs the edit of one text on each plan record, and writes each text in place.

For each page: the needs workflow (needs_html for an HTML page), then, for an HTML page, the
phrasing workflow. The reports of each page go to the option `reports`. It adds `reports`
(their paths) and `changed` (if the text is not the same as before) to each plan record. With `report_only`, the texts do not change.
"""
import shutil
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(records, knows, reports, report_only=False):
    from workflows import needs as needs_md, needs_check, needs_html, phrasing_html
    os.makedirs(reports, exist_ok=True)
    for r in records:
        name = r["id"].replace("/", "-")
        base = os.path.join(reports, name)
        path, html = r["path"], r["path"].endswith(".html")
        with open(path, encoding="utf-8") as f:
            old = f.read()
        if report_only:
            flow = needs_check.run(path, base + ".needs.md", r["form"], knows, r["facts"], None, r["read_before"])
        elif html:
            flow = needs_html.run(path, base + ".cut.html", r["form"], knows, r["facts"], None, r["read_before"])
        else:
            flow = needs_md.run(path, base + ".cut.md", r["form"], knows, r["facts"], None, r["read_before"])
        for _ in flow:
            pass
        r["reports"] = [p for p in (base + ".needs.md", base + ".cut.html.needs.md", base + ".cut.md.needs.md") if os.path.exists(p)]
        if not report_only and html:
            for _ in phrasing_html.run(base + ".cut.html", base + ".html", r["form"], knows):
                pass
            r["reports"].append(base + ".html.phrasing.md")
            shutil.copy(base + ".html", path)
        elif not report_only:
            shutil.copy(base + ".cut.md", path)
        with open(path, encoding="utf-8") as f:
            r["changed"] = f.read() != old
        print(f"edit_pages: {r['id']} done", file=sys.stderr, flush=True)
        yield r
