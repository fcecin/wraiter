#!/usr/bin/env python3
"""Starts the reader and the writer as the same kind of agent as the one that runs the tools.

Under Claude Code, each call is `claude -p`. Under Codex, each call is `codex exec`. Under
Antigravity, each call is `agy --print`. Each call
has no tools that change files, no settings of the machine and no saved session, and it runs
in an empty directory, so that it knows only its prompt.

The tools of wraiter set two knobs that name no product: the model tier (low, medium, high,
max) and the effort level (low, medium, high, xhigh, max). The driver of each agent, in
DRIVERS, changes a tier into a model of that agent, and a level into the effort setting of
that agent. Only DRIVERS names models. To use other models, change DRIVERS.

The default is the tier high and the level high. WRAITER_MAX_MODEL and WRAITER_MAX_EFFORT cap
the two knobs, and both caps are high by default, so a call runs above high only when a user
raises a cap on purpose.
"""
import hashlib
import json
import os
import subprocess
import tempfile
import threading

AGENTS = ("auto", "claude", "codex", "agy", "other")

# The two knobs, from the lowest to the highest.
TIERS = ("low", "medium", "high", "max")
LEVELS = ("low", "medium", "high", "xhigh", "max")
DEFAULT_TIER = DEFAULT_MAX_TIER = "high"
DEFAULT_LEVEL = DEFAULT_MAX_LEVEL = "high"

# The driver of each agent: its model for each tier, and its effort setting for each level.
DRIVERS = {
    "claude": {
        "models": {"low": "claude-haiku-5-5", "medium": "claude-sonnet-5-5", "high": "claude-opus-5-5",
                   "max": "claude-fable-5-2"},
        "efforts": {"low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh", "max": "max"},
    },
    "codex": {
        "models": {"low": "gpt-6-luna", "medium": "gpt-6.1-terra", "high": "gpt-6.2-sol", "max": "gpt-6.2-astra"},
        "efforts": {"low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh", "max": "max"},
    },
    "agy": {
        "models": {"low": "gemini-4-hydrogen-high", "medium": "gemini-4-carbon-high",
                   "high": "gemini-4-neon-high", "max": "gemini-4-neon-xhigh"},
        "efforts": {"low": "low", "medium": "medium", "high": "high", "xhigh": "xhigh", "max": "max"},
    },
}

_calls = 0
_calls_lock = threading.Lock()


class AgentError(RuntimeError):
    """A call of the agent failed or gave no answer. Its text says why."""


def detect():
    """`claude` under Claude Code, `codex` under Codex, `agy` under Antigravity, else `claude`."""
    if "CLAUDECODE" in os.environ:
        return "claude"
    if any(k.startswith("CODEX_") for k in os.environ):
        return "codex"
    if "ANTIGRAVITY_AGENT" in os.environ:
        return "agy"
    return "claude"


def capped(value, order, cap, name):
    """`value`, lowered to `cap` when it is above `cap` in `order`.

    A cap that is not in `order` raises AgentError, because a cap that cannot be read
    cannot hold the cost.
    """
    if cap not in order:
        raise AgentError(f"{name} is {cap!r}: it must be one of {', '.join(order)}")
    if value in order and order.index(value) > order.index(cap):
        return cap
    return value


def resolve(agent, model):
    """The agent and the model to use.

    `auto` or no agent picks the agent that runs the tool. The model is `model` if it is
    given (for example by --reader-model), else WRAITER_MODEL, else the tier high. A tier
    becomes the model of that tier in the driver of the agent, after WRAITER_MAX_MODEL caps
    it. A model of the driver is capped as its tier is. A model name that the driver does
    not list has no known tier, so it counts as the tier max: it runs only when
    WRAITER_MAX_MODEL is max, and else raises AgentError.
    """
    if agent == "other":  # the other vendor than the one that runs the tool, for a judge with other habits
        agent = "codex" if detect() == "claude" else "claude"
    agent = detect() if agent in (None, "auto") else agent
    models = DRIVERS[agent]["models"]
    model = model or os.environ.get("WRAITER_MODEL") or DEFAULT_TIER
    cap = os.environ.get("WRAITER_MAX_MODEL") or DEFAULT_MAX_TIER
    tier = model if model in models else next((t for t, m in models.items() if m == model), None)
    if tier is None:
        if capped("max", TIERS, cap, "WRAITER_MAX_MODEL") != "max":
            raise AgentError(f"the model {model!r} is not in the driver of {agent}, so it counts as the "
                             f"tier max, and WRAITER_MAX_MODEL is {cap!r}. Use a tier, or set "
                             f"WRAITER_MAX_MODEL=max.")
        return agent, model
    return agent, models[capped(tier, TIERS, cap, "WRAITER_MAX_MODEL")]


def effort_of(agent, level):
    """The effort setting of the agent for `level`, after WRAITER_MAX_EFFORT caps it."""
    if level not in LEVELS:
        raise AgentError(f"the effort is {level!r}: it must be one of {', '.join(LEVELS)}")
    level = capped(level, LEVELS, os.environ.get("WRAITER_MAX_EFFORT") or DEFAULT_MAX_LEVEL,
                   "WRAITER_MAX_EFFORT")
    return DRIVERS[agent]["efforts"][level]


def count_call():
    """Counts the model calls of this process, and stops it past WRAITER_MAX_CALLS."""
    global _calls
    limit = os.environ.get("WRAITER_MAX_CALLS")
    with _calls_lock:
        if limit and _calls >= int(limit):
            raise AgentError(f"this run reached WRAITER_MAX_CALLS, {limit} model calls")
        _calls += 1


def run(agent, system, prompt, model, effort, workdir):
    """One call of the agent. Returns its last message as text, or raises AgentError.

    `effort` is a level of LEVELS. Each tool of wraiter calls the agent through this
    function, so the settings here hold for all of them: WRAITER_MAX_EFFORT caps the level,
    WRAITER_MAX_CALLS caps the calls of one process, and with WRAITER_CACHE each answer is
    kept in that directory and given again for the same call. A call that fails is not kept.
    WRAITER_SAMPLE is part of the key of the cache, so that each sample of a bench is a new
    answer of the model, and a run of the bench again gives the same samples.
    """
    effort = effort_of(agent, effort)
    cache = os.environ.get("WRAITER_CACHE")
    path = None
    if cache:
        parts = [agent, model, effort, system, prompt]
        if os.environ.get("WRAITER_SAMPLE"):
            parts.append(os.environ["WRAITER_SAMPLE"])  # one answer for each sample of a bench
        key = hashlib.sha256(json.dumps(parts).encode()).hexdigest()
        path = os.path.join(cache, key + ".txt")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return f.read()
    count_call()
    answer = _run(agent, system, prompt, model, effort, workdir)
    if path:
        os.makedirs(cache, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(answer)
        os.replace(path + ".tmp", path)
    return answer


def _run(agent, system, prompt, model, effort, workdir):
    """One call of the agent, with no cache."""
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    if agent == "claude":
        cmd = ["claude", "-p", "--tools", "", "--setting-sources", "", "--strict-mcp-config",
               "--no-session-persistence", "--model", model, "--effort", effort]
        if system:
            cmd += ["--system-prompt", system]
        done = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env,
                              cwd=workdir)
        if done.returncode != 0 or not done.stdout.strip():
            raise AgentError(f"claude exited {done.returncode}: {(done.stderr or done.stdout).strip()[-500:]}")
        return done.stdout
    if agent == "codex":
        fd, out = tempfile.mkstemp(prefix="codex-", suffix=".md", dir=workdir)
        os.close(fd)
        cmd = ["codex", "exec", "--ephemeral", "--ignore-user-config", "--ignore-rules",
               "--skip-git-repo-check", "--sandbox", "read-only", "--cd", workdir,
               "--model", model, "-c", f'model_reasoning_effort="{effort}"',
               "--output-last-message", out]
        text = f"{system}\n\n{prompt}" if system else prompt
        done = subprocess.run(cmd, input=text, capture_output=True, text=True, env=env)
        with open(out, encoding="utf-8") as f:
            answer = f.read()
        if done.returncode != 0 or not answer.strip():
            errors = [l for l in done.stderr.splitlines() if l.startswith("ERROR")] or done.stderr.splitlines()[-3:]
            raise AgentError(f"codex exited {done.returncode}: {' '.join(errors)[-500:]}")
        return answer
    if agent == "agy":
        agy_env = {k: v for k, v in env.items()
                   if k not in ("ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_TRAJECTORY_ID",
                                "ANTIGRAVITY_SOURCE_METADATA")}
        agy_model, agy_effort = _agy_model_effort(model, effort)
        text = f"{system}\n\n{prompt}" if system else prompt
        cmd = ["agy", "--disable-slash-commands", "--sandbox", "--model", agy_model,
               "--effort", agy_effort, "--output-format", "text", f"--print={text}"]
        done = subprocess.run(cmd, capture_output=True, text=True, env=agy_env, cwd=workdir)
        if done.returncode != 0 or not done.stdout.strip():
            raise AgentError(f"agy exited {done.returncode}: {(done.stderr or done.stdout).strip()[-500:]}")
        return done.stdout
    raise ValueError(f"unknown agent: {agent}")


def _agy_model_effort(model, effort):
    """Align agy model effort suffix and --effort flag so they never conflict."""
    eff = "xhigh" if effort == "max" else effort
    if model.startswith("gemini-4-carbon") and eff == "xhigh":
        eff = "high"
    for suffix in ("-low", "-medium", "-high", "-xhigh"):
        if model.endswith(suffix):
            return model[:-len(suffix)] + "-" + eff, eff
    return model, eff
