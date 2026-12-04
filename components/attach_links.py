"""attach_links: adds to each text block the lines that each of its code links opens.

It reads the lines with `git show` from a local clone of the repository that the links point
to, the option `repo`. With no `repo`, it adds nothing. The field `links` is a list of
{"n", "text", "target", "line"}, as `link_targets.pairs_of` gives it.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.read import TEXT_KINDS  # noqa: E402
from link_targets import pairs_of  # noqa: E402
from pipe import cli  # noqa: E402


def run(records, repo=None):
    for r in records:
        if repo and r["kind"] in TEXT_KINDS:
            pairs = pairs_of(r.get("current", r["text"]), repo)
            if pairs:
                r["links"] = pairs
        yield r


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    a = ap.parse_args()
    cli(lambda records: run(records, repo=a.repo))
