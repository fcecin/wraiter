"""pipe.py: connects the components of wraiter, and holds what all of them share.

- pipeline(first, *stages): connects the stages in order (see DEVELOPING.md).
- cli(run): makes a command of a component: JSON Lines in on stdin, out on stdout.
- workdir(): the directory of this run, in TMPDIR, for the model calls.
- ask(system, prompt, role): one model call of the reader or the writer, with the cache.
"""
import functools
import hashlib
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agents  # noqa: E402
from reading_compiler import ask as ask_agent  # noqa: E402


def pipeline(first, *stages):
    """Connects the stages. A stage is a run function, or a pair of a run function and its options."""
    records = first
    for stage in stages:
        run, options = stage if isinstance(stage, tuple) else (stage, {})
        records = run(records, **options)
    return records


def cli(run):
    """Runs a component as a command: JSON Lines in on standard input, out on standard output."""
    records = (json.loads(line) for line in sys.stdin if line.strip())
    for record in run(records):
        sys.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")


def setting(name, default=None):
    """A setting of the run, from the environment (see DEVELOPING.md)."""
    return os.environ.get(name) or default


@functools.lru_cache(maxsize=None)
def workdir():
    """The directory of this run, in TMPDIR. The model calls write their prompts there."""
    tmp = os.environ.get("TMPDIR")
    if not tmp:
        raise SystemExit("set TMPDIR to a directory that you own: the tool writes its prompts there")
    return tempfile.mkdtemp(prefix="wraiter-", dir=tmp)


def ask(system, prompt, role):
    """One model call of `role` ("reader" or "writer"). Returns its JSON object.

    The agent and the model come from WRAITER_AGENT and WRAITER_READER_MODEL or
    WRAITER_WRITER_MODEL, and the effort from WRAITER_EFFORT. With WRAITER_CACHE, the answer
    is kept in that directory, with a key from all the inputs of the call. A call that fails
    raises agents.AgentError, and the cache does not keep it.
    """
    agent, model = agents.resolve(setting("WRAITER_AGENT", "auto"),
                                  setting(f"WRAITER_{role.upper()}_MODEL"))
    effort = setting("WRAITER_EFFORT", "high")
    cache = setting("WRAITER_CACHE")
    path = None
    if cache:
        key = hashlib.sha256(json.dumps([agent, model, effort, system, prompt]).encode()).hexdigest()
        path = os.path.join(cache, key + ".json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
    result = ask_agent(system, prompt, model, effort, workdir(), agent)
    if path:
        os.makedirs(cache, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
        os.replace(path + ".tmp", path)
    return result
