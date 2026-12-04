"""apply_html: removes the retracted sentences from the source of an HTML page.

`parse` gives the text of an HTML page, not its markup, so `apply` cannot write a page again.
This component finds each sentence of `retracted` in the HTML source and removes it there,
with its inline markup (<code>, <a>, <strong>, <em>, <span>) when that markup is inside the
sentence. Then it removes each element that is left empty (<p>, <li>, <ul>, <ol>, a note
<div>). A sentence that it cannot find once, or whose removal leaves an inline element open,
stays, and the list `not_applied` on each record names it. It writes the `repaired` text of
a kept sentence in place of its old text, with its marks of code and its links as HTML,
when the old sentence has no other markup; else the block keeps its cut sentences, so that
no kept sentence is left broken. It writes the page to `out`.
"""
import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

INLINE = ("code", "a", "strong", "em", "span", "b", "i")
TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*>")
SKIP = re.compile(r"<(pre|script|style)\b.*?</\1>", re.S)


def plain(sentence):
    """The text of a sentence of `sentences` as the page shows it: no Markdown marks, no box label."""
    s = re.sub(r"^(Note|Caution): ", "", sentence)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\s+", " ", s.replace("`", "")).strip()


def text_map(src):
    """The text of the page, with whitespace runs as one space, and for each character its span in `src`."""
    text, spans, i = [], [], 0
    skips = [(m.start(), m.end()) for m in SKIP.finditer(src)]
    while i < len(src):
        sk = next((e for s, e in skips if s == i), None)
        if sk:
            text.append("\x00"); spans.append((i, sk)); i = sk
            continue
        if src[i] == "<":
            j = src.index(">", i) + 1
            i = j
            continue
        if src[i] == "&":
            m = re.match(r"&(#?\w+);", src[i:])
            if m:
                text.append(html.unescape(m.group(0))); spans.append((i, i + len(m.group(0)))); i += len(m.group(0))
                continue
        if src[i].isspace():
            j = i
            while j < len(src) and src[j].isspace():
                j += 1
            if text and text[-1] != " ":
                text.append(" "); spans.append((i, j))
            i = j
            continue
        text.append(src[i]); spans.append((i, i + 1)); i += 1
    return "".join(text), spans


def balanced(fragment):
    stack = []
    for m in TAG.finditer(fragment):
        closing, name = m.group(1) == "/", m.group(2).lower()
        if name not in INLINE:
            return False
        if closing:
            if not stack or stack[-1] != name:
                return False
            stack.pop()
        else:
            stack.append(name)
    return not stack


def locate(src, sentence):
    """The span of `sentence` in `src`, with the inline markup around it that it fills, or None."""
    text, spans = text_map(src)
    want = plain(sentence)
    found = [m.start() for m in re.finditer(re.escape(want), text)]
    if len(found) != 1:
        return None
    start, end = spans[found[0]][0], spans[found[0] + len(want) - 1][1]
    while True:  # take in the inline tags around the sentence that the change would leave open or empty
        before = re.search(r"<(" + "|".join(INLINE) + r")\b[^>]*>$", src[:start])
        after = re.match(r"</(" + "|".join(INLINE) + r")>", src[end:])
        if before and after and before.group(1) == after.group(1) and balanced(src[start:end]):
            start, end = before.start(), end + after.end()  # the sentence is all of the element
        elif not balanced(src[start:end]) and after and balanced(src[start:end + after.end()]):
            end += after.end()
        elif not balanced(src[start:end]) and before and balanced(src[before.start():end]):
            start = before.start()
        elif not balanced(src[start:end]) and before and after and balanced(src[before.start():end + after.end()]):
            start, end = before.start(), end + after.end()
        else:
            break
    return (start, end) if balanced(src[start:end]) else None


def remove(src, sentence):
    """`src` with `sentence` removed, or None when it is not found once or cannot be removed cleanly."""
    span = locate(src, sentence)
    if span is None:
        return None
    start, end = span
    if end < len(src) and src[end] == " ":
        end += 1
    elif start > 0 and src[start - 1] == " ":
        start -= 1
    return src[:start] + src[end:]


def to_html(text):
    """A sentence with Markdown marks (`code`, [text](link)) as HTML."""
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]*)`", r"<code>\1</code>", out)
    return re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r'<a href="\2">\1</a>', out)


def rewrite(src, sentence, new):
    """`src` with `sentence` written as `new`, or None. The old sentence may have only <code> and <a> markup."""
    span = locate(src, sentence)
    if span is None:
        return None
    start, end = span
    if re.search(r"<(?!/?(code|a)\b)", src[start:end]):
        return None
    return src[:start] + to_html(new) + src[end:]


def clean(src):
    for _ in range(3):
        src = re.sub(r"<(" + "|".join(INLINE) + r")(\s[^>]*)?>\s*</\1>", "", src)
        src = re.sub(r"<(p|li|dd)(\s[^>]*)?>\s*</\1>\n?", "", src)
        src = re.sub(r"<(ul|ol)(\s[^>]*)?>\s*</\1>\n?", "", src)
        src = re.sub(r'<div class="(note|caution)">\s*</div>\n?', "", src)
        src = re.sub(r"(<(p|li)(\s[^>]*)?>) +", r"\1", src)
        src = re.sub(r" +(</(p|li)>)", r"\1", src)
    return src


def run(records, source, out):
    records = list(records)
    with open(source, encoding="utf-8") as f:
        src = f.read()
    missed = []
    for r in records:  # first the repairs: a block whose repair fails keeps its cut sentences
        for s in r.get("sentences", []):
            if "repaired" in s:
                new = rewrite(src, s["text"], s["repaired"])
                if new is None:
                    missed.extend(r.get("retracted", []))
                    r["retracted"] = []
                else:
                    src = new
    for r in records:
        for s in r.get("sentences", []):
            if s["id"] in r.get("retracted", []):
                new = remove(src, s["text"])
                if new is None:
                    missed.append(s["id"])
                else:
                    src = new
    with open(out, "w", encoding="utf-8") as f:
        f.write(clean(src))
    for r in records:
        r["not_applied"] = missed
    print(f"apply_html: {out}: {sum(len(r.get('retracted', [])) for r in records) - len(missed)} sentences removed, "
          f"{len(missed)} not found once", file=sys.stderr, flush=True)
    yield from records
