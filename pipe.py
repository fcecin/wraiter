"""pipe.py: connects the components of wraiter, and holds what all of them share.

- pipeline(first, *stages): connects the stages in order (see DEVELOPING.md).
- cli(run): makes a command of a component: JSON Lines in on stdin, out on stdout.
- workdir(): the directory of this run, in TMPDIR, for the model calls.
- ask(system, prompt, role): one model call of the reader or the writer.
"""
import functools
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


def ask(system, prompt, role, agent=None):
    """One model call of `role` ("reader" or "writer"). Returns its JSON object.

    The agent comes from WRAITER_ROLE_AGENT (for example WRAITER_PHRASING_AGENT), else
    WRAITER_AGENT. The model comes from WRAITER_ROLE_MODEL (for example WRAITER_READER_MODEL),
    and the effort from WRAITER_ROLE_EFFORT (for example WRAITER_WRITER_EFFORT), else
    WRAITER_EFFORT. agents.run caps the effort, counts the calls, and keeps the cache
    (see DEVELOPING.md). A call that fails raises agents.AgentError.
    """
    agent, model = agents.resolve(agent or setting(f"WRAITER_{role.upper()}_AGENT") or setting("WRAITER_AGENT", "auto"),
                                  setting(f"WRAITER_{role.upper()}_MODEL"))
    effort = setting(f"WRAITER_{role.upper()}_EFFORT") or setting("WRAITER_EFFORT", "high")
    return ask_agent(system, prompt, model, effort, workdir(), agent)
