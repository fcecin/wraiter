# Publication and maintenance

This repository is published at [fcecin/wraiter](https://github.com/fcecin/wraiter). It is public and uses the [MIT license](LICENSE).

wraiter is one of the WYN projects of its owner. WYN ("What You Need", [fcecin/wyn](https://github.com/fcecin/wyn)) is a skill that has AI agents build and keep the tools that their work needs. This file is for whoever maintains wraiter, a person or an agent.

## Repository

- Git remote: `origin`, pointing to `fcecin/wraiter` on GitHub.
- Maintained branch: `main`.
- Workflow: check the intended changes, commit them, and push to `origin/main`.
- Use the existing Git signing configuration. Keep unrelated local work as it is.

## Authorization

The owner asked for wraiter, named the repository `fcecin/wraiter`, and authorized its publication once it works. Updates to the scripts of this repository, to their checks and to their documentation, such as fixes, new options and new checks, may be pushed to `origin/main` with no new question for each push.

A change of visibility, a deletion of the repository, the publication of another project, or a release (a GitHub release or a version tag) needs an instruction from the owner.

## Before and after an update

1. Read the README and this file. Look at the working tree, the branch, the remotes and the changes on GitHub.
2. Run `python3 -m py_compile *.py`. After a change to a prompt, run the calibration of the reader (the model call that reads a text, see the README). Run `python3 bench/run.py read` (see `DEVELOPING.md`): the fixtures for a term that a text never defines, and for a plain text with no blocking stumble, must pass. With `--repo`, `wraiter.py read` must also block on a link whose text describes something that the lines it opens do not show. Run `git diff --check`.
3. Keep the README, the docstrings and the code in agreement. After a change to the README or to a docstring, run `wraiter.py read` on the changed text, and fix each blocking stumble.
4. Commit only the intended changes, and push to `origin/main`. Do not force-push.
5. Check that `main` on GitHub has the expected commit. Record that state in the WYN index of the machine (`~/wyn/README.md`, a local file that lists the WYN projects of that machine).
