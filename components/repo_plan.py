"""repo_plan: finds the texts of a repository, the order of a reader, and the facts. No model.

It yields one plan record for each text, in the order in which a reader reads them: the
README first, then the index of the docs, then each other page of the docs in the order of
the links of the index. A plan record has
`kind` "page", `path`, `read_before` (the texts that the reader read before it: the README,
and the index for each other page) and `facts` (the source and build files of the
repository, the public headers first, at most FACTS_LIMIT bytes in all). The pages are the
README.md of the root (only with `readme`: it is the text that the reader reads first, and
often the voice of the owner) and each .html or .md file under docs/, except docs/examples/.
"""
import pathlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SOURCE = {".h", ".hpp", ".hh", ".c", ".cc", ".cpp", ".cxx", ".py", ".rs", ".go", ".java", ".js", ".ts", ".nim"}
BUILD = {"CMakeLists.txt", "Makefile", "pyproject.toml", "setup.py", "Cargo.toml", "package.json", "go.mod", "meson.build"}
SKIP = {".git", "build", "node_modules", "target", "dist", "local", "tmp", "vendor", "third_party", "_deps"}
FACTS_LIMIT = 200_000


def walk(root):
    for p in sorted(root.rglob("*")):
        if p.is_file() and not any(part in SKIP or part.startswith(".") for part in p.relative_to(root).parts[:-1]):
            yield p


def facts_of(root):
    rank = lambda p: (0 if p.parts[len(root.parts)] == "include" else 1 if p.parts[len(root.parts)] in ("src", "lib") else 2
                      if p.suffix in SOURCE else 3, str(p))
    files = sorted((p for p in walk(root) if (p.suffix in SOURCE or p.name in BUILD)
                    and "examples" not in p.relative_to(root).parts[:1] and "test" not in p.relative_to(root).parts[0]), key=rank)
    out, size = [], 0
    for p in files:
        n = p.stat().st_size
        if size + n > FACTS_LIMIT:
            continue
        out.append(str(p)); size += n
    return out


def run(path, readme=False):
    root = pathlib.Path(path).resolve()
    docs = root / "docs"
    pages = [p for p in walk(docs) if p.suffix in (".html", ".md") and "examples" not in p.relative_to(docs).parts] if docs.is_dir() else []
    index = next((p for p in pages if p.relative_to(docs).as_posix() in ("index.html", "index.md", "README.md")), None)
    edit_readme = readme
    readme = root / "README.md"
    facts = facts_of(root)
    rest = [p for p in pages if p != index]
    if index:  # a reader follows the links of the index, in their order
        text = index.read_text(encoding="utf-8")
        where = lambda p: min([i for i in (text.find(p.relative_to(docs).as_posix()),) if i >= 0] or [len(text)])
        rest.sort(key=lambda p: (where(p), str(p)))
    order = ([readme] if readme.exists() and edit_readme else []) + ([index] if index else []) + rest
    for n, p in enumerate(order):
        before = [str(readme)] if readme.exists() and p != readme else []
        if index and p not in (readme, index):
            before.append(str(index))
        yield {"id": str(p.relative_to(root)), "kind": "page", "path": str(p), "place": {"n": n},
               "read_before": before, "facts": facts}


if __name__ == "__main__":
    import json
    for r in run(sys.argv[1]):
        print(json.dumps({k: v for k, v in r.items() if k != "facts"}), "facts:", len(r["facts"]))
