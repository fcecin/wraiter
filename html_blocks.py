"""The blocks of an HTML page, for the language model that reads them in wraiter.py.

blocks_of_html(text) returns a list of blocks, as blocks_of() in wraiter.py does for
Markdown. Each block is a pair (kind, body): kind is one of the names below, and body is
the text of the block. It reads the <main> element of the page, or <body> if there is
no <main>.

Kinds:
- title: the first <h1>.
- heading: <h2> to <h6>, written as "## text".
- paragraph: <p>. A <p> in <div class="note"> or <div class="caution"> starts with
  "Note: " or "Caution: ".
- list: <ul> or <ol>, one line for each item.
- table: <table>, one line for each row, with "|" between the cells.
- definition: one <dt> and the <dd> after it, in one block. The body is the <dt> text,
  a new line, ": " and the <dd> text. So the reader gets a signature together with the
  text that says what it does.
- code: <pre>, written between ``` lines.
- caption: a <p class="file"> or <p class="caption">, or a <figcaption>: the label of the
  code next to it, for example its file name. wraiter.py gives it to the reader together
  with that code, and does not ask the reader about it.

In the body of a block, <code> becomes `code`, and <a href="x">text</a> becomes [text](x).
"""
import re
from html.parser import HTMLParser

ITEM = "\x00"
BLOCK_TAGS = {"figcaption", "p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "td", "th", "dt", "dd", "pre"}


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.inside = 0        # depth inside <main> (or <body> when there is no <main>)
        self.root = None
        self.buf = None        # text of the current block element
        self.pre = 0
        self.box = []          # "Note: " or "Caution: " for each open <div>
        self.lists = []        # [kind, items, inline] for each open <ul>/<ol>
        self.rows = None       # rows of the open <table>
        self.cells = None
        self.dt = None         # text of a <dt> that waits for its <dd>
        self.href = []
        self.title_done = False
        self.caption = False

    def text(self):
        # Squeeze white space. ITEM marks the start of an item of an inline list.
        t = re.sub(r"\s+", " ", self.buf or "").strip()
        return re.sub(r"\s*" + ITEM + r"\s*", "\n  ", t)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.root is None and tag in ("main", "body"):
            self.root = tag
        if tag == self.root:
            self.inside += 1
            return
        if not self.inside:
            return
        if tag == "div":
            cls = a.get("class", "") or ""
            self.box.append("Note: " if "note" in cls.split() else
                            "Caution: " if "caution" in cls.split() else "")
        elif tag in ("ul", "ol"):
            # A list that opens inside a text block (a <dd>, a <p>, an item)
            # stays part of that block.
            self.lists.append([tag, [], self.buf is not None])
        elif tag == "table":
            self.rows = []
        elif tag == "tr":
            self.cells = []
        elif tag == "pre":
            self.pre += 1
            self.buf = ""
        elif tag == "code" and not self.pre and self.buf is not None:
            self.buf += "`"
        elif tag == "a" and self.buf is not None:
            self.href.append(a.get("href", ""))
            self.buf += "["
        elif tag == "br" and self.buf is not None:
            self.buf += " "
        if tag == "p":
            self.caption = bool({"file", "caption"} & set((a.get("class", "") or "").split()))
        if tag == "li" and self.lists and self.lists[-1][2]:
            kind, items, _ = self.lists[-1]
            items.append(None)
            self.buf += ITEM + ("- " if kind == "ul" else f"{len(items)}. ")
        elif tag in BLOCK_TAGS and tag != "pre" and not self.pre:
            self.buf = ""

    def handle_endtag(self, tag):
        if tag == self.root and self.inside:
            self.inside -= 1
            return
        if not self.inside:
            return
        if tag == "code" and not self.pre and self.buf is not None:
            self.buf += "`"
        elif tag == "a" and self.href and self.buf is not None:
            self.buf += f"]({self.href.pop()})"
        elif tag == "pre":
            self.pre -= 1
            self.blocks.append(("code", "```\n" + (self.buf or "").rstrip("\n") + "\n```"))
            self.buf = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            if tag == "h1" and not self.title_done:
                self.blocks.append(("title", self.text()))
                self.title_done = True
            else:
                self.blocks.append(("heading", "#" * int(tag[1]) + " " + self.text()))
            self.buf = None
        elif tag == "figcaption" or (tag == "p" and self.caption):
            if self.text():
                self.blocks.append(("caption", self.text()))
            self.buf, self.caption = None, False
        elif tag == "p":
            if self.text():
                box = next((b for b in reversed(self.box) if b), "")
                self.blocks.append(("paragraph", box + self.text()))
            self.buf = None
        elif tag == "li":
            if not (self.lists and self.lists[-1][2]):
                self._end_item()
        elif tag in ("ul", "ol"):
            kind, items, inline = self.lists.pop()
            if not inline and items:
                self.blocks.append(("list", "\n".join(items)))
        elif tag in ("td", "th"):
            if self.cells is not None:
                self.cells.append(self.text())
            self.buf = None
        elif tag == "tr":
            if self.rows is not None and self.cells is not None:
                self.rows.append("| " + " | ".join(self.cells) + " |")
            self.cells = None
        elif tag == "table":
            if self.rows:
                self.blocks.append(("table", "\n".join(self.rows)))
            self.rows = None
        elif tag == "dt":
            self.dt = self.text()
            self.buf = None
        elif tag == "dd":
            self.blocks.append(("definition", f"`{self.dt or ''}`\n: {self.text()}"))
            self.dt, self.buf = None, None
        elif tag == "div" and self.box:
            self.box.pop()

    def _end_item(self):
        if not self.lists or self.buf is None:
            return
        kind, items, _ = self.lists[-1]
        if self.text():
            items.append(("- " if kind == "ul" else f"{len(items) + 1}. ") + self.text())
        self.buf = None

    def handle_data(self, data):
        if self.inside and self.buf is not None:
            self.buf += data


def blocks_of_html(text):
    p = _Parser()
    p.feed(text)
    p.close()
    out = []
    for kind, body in p.blocks:
        if out:
            out.append(("blank", ""))
        out.append((kind, body))
    return out
