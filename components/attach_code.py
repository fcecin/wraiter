"""attach_code: adds to each text block the code blocks and captions that are next to it.

The field `code` is {"before": [...], "after": [...]}: the code blocks and captions directly
above the block and directly below it, with only blank blocks between.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import TEXT_KINDS  # noqa: E402
from pipe import cli  # noqa: E402

CODE_KINDS = ("code", "caption")


def run(records):
    records = list(records)

    def near(indexes):
        out = []
        for i in indexes:
            kind = records[i]["kind"]
            if kind == "blank":
                continue
            if kind not in CODE_KINDS:
                break
            out.append(records[i]["text"])
        return out

    for n, r in enumerate(records):
        if r["kind"] in TEXT_KINDS:
            before = list(reversed(near(range(n - 1, -1, -1))))
            after = near(range(n + 1, len(records)))
            if before or after:
                r["code"] = {"before": before, "after": after}
        yield r


if __name__ == "__main__":
    cli(run)
