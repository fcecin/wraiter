"""parse: cuts a Markdown text or an HTML page into block records.

Each record has `id`, `source`, `kind`, `text` and `place` (the number `n` of the block and
the `section` that it is in). The kinds `blank` and `comment` keep the layout of the text, so
that `apply` can write it again.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from html_blocks import blocks_of_html  # noqa: E402


def blocks_of(text):
    """The blocks of `text`: (kind, body). Kinds: title, heading, code, comment, list, paragraph, blank."""
    out, lines, i = [], text.split("\n"), 0
    first = True
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            out.append(("blank", line))
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(("code", "\n".join(lines[i:j + 1])))
            i = j + 1
            first = False
            continue
        if line.lstrip().startswith("<!--"):
            j = i
            while j < len(lines) and "-->" not in lines[j]:
                j += 1
            out.append(("comment", "\n".join(lines[i:j + 1])))
            i = j + 1
            continue
        if re.match(r"^#{1,6} ", line):
            out.append(("heading", line))
            i += 1
            first = False
            continue
        if first:
            out.append(("title", line))
            i += 1
            first = False
            continue
        j = i
        while j < len(lines) and lines[j].strip() and not re.match(r"^#{1,6} ", lines[j]) \
                and not lines[j].startswith("```"):
            j += 1
        body = "\n".join(lines[i:j])
        out.append(("list" if line.lstrip().startswith(("* ", "- ")) else "paragraph", body))
        i = j
    return out



def run(path):
    """The block records of the file at `path`. A name that ends with .html is an HTML page."""
    with open(path, encoding="utf-8") as f:
        source = f.read()
    blocks = blocks_of_html(source) if path.endswith(".html") else blocks_of(source)
    name, section = os.path.basename(path), ""
    for n, (kind, body) in enumerate(blocks):
        if kind == "heading":
            section = body.lstrip("# ")
        yield {"id": f"{name}#{n}", "source": name, "kind": kind, "text": body,
               "place": {"n": n, "section": section}}


if __name__ == "__main__":
    import json
    for record in run(sys.argv[1]):
        print(json.dumps(record, ensure_ascii=False))
