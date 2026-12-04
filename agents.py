#!/usr/bin/env python3
"""Starts the reader and the writer as the same kind of agent as the one that runs the tools.

Under Claude Code, each call is `claude -p`. Under Codex, each call is `codex exec`. Each call
has no tools that change files, no settings of the machine and no saved session, and it runs
in an empty directory, so that it knows only its prompt.

The default model is Opus for Claude and Sol for Codex. A frontier model that costs more,
such as Claude Fable, is not worth its cost here: the reader needs care, and these models
give it.
"""
import os
import subprocess
import tempfile

DEFAULT_MODELS = {"claude": "claude-opus-5-5", "codex": "gpt-6.2-sol"}


AGENTS = ("auto", "claude", "codex")


class AgentError(RuntimeError):
    """A call of the agent failed or gave no answer. Its text says why."""


def detect():
    """`claude` under Claude Code, `codex` under Codex, else `claude`."""
    if "CLAUDECODE" in os.environ:
        return "claude"
    if any(k.startswith("CODEX_") for k in os.environ):
        return "codex"
    return "claude"


def resolve(agent, model):
    """The agent and the model to use, from the options (`auto` and none pick the defaults)."""
    agent = detect() if agent in (None, "auto") else agent
    return agent, model or DEFAULT_MODELS[agent]


def run(agent, system, prompt, model, effort, workdir):
    """One call of the agent. Returns its last message as text, or raises AgentError."""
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
    raise ValueError(f"unknown agent: {agent}")
