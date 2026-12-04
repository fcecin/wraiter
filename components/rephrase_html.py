"""rephrase_html: puts the words of `phrasing` in place of each phrase in the source of an HTML page.

It replaces a phrase only where it is once in the text of the page and has no markup inside
it, so that each replacement is exact. The new words go in as HTML: their marks of code
become <code>, and <, > and & are escaped. It writes the page to `out`, and adds `not_rephrased`,
the phrases that it did not replace, to each record.
"""
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.apply_html import text_map, to_html  # noqa: E402


def replace(src, phrase, plain):
    text, spans = text_map(src)
    want = re.sub(r"\s+", " ", phrase.replace("`", "")).strip()
    found = [m.start() for m in re.finditer(re.escape(want), text)]
    if len(found) != 1:
        return None
    start, end = spans[found[0]][0], spans[found[0] + len(want) - 1][1]
    if "<" in src[start:end]:
        return None
    first = src[start:end]
    if first[:1].isupper() and plain[:1].islower():
        plain = plain[0].upper() + plain[1:]
    return src[:start] + to_html(plain) + src[end:]


def run(records, source, out):
    records = list(records)
    with open(source, encoding="utf-8") as f:
        src = f.read()
    units = [r for r in records if "phrasing" in r] + [s for r in records for s in r.get("sentences", []) if "phrasing" in s]
    missed, done = [], 0
    for u in units:
        for p in u["phrasing"]:
            new = replace(src, p["phrase"], p["plain"])
            if new is None:
                missed.append(p["phrase"])
            else:
                src, done = new, done + 1
    with open(out, "w", encoding="utf-8") as f:
        f.write(src)
    for r in records:
        r["not_rephrased"] = missed
    print(f"rephrase_html: {out}: {done} phrases replaced, {len(missed)} not replaced", file=sys.stderr, flush=True)
    yield from records
