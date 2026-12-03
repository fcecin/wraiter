# Publication and maintenance

This WYN project is published at [fcecin/wraiter](https://github.com/fcecin/wraiter).
The repository is public and uses the [MIT license](LICENSE).

## Repository

- Git remote: `origin`, pointing to `fcecin/wraiter` on GitHub.
- Maintained branch: `main`.
- Workflow: validate the intended changes, commit, and push to `origin/main`.
- Use the existing Git signing configuration. Preserve unrelated local work.

## Authorization

The owner asked for this tool, named the repository `fcecin/wraiter`, and authorized its
publication once it works. Routine updates to the tools, their checks and their
documentation may be pushed to the existing public repository within that scope, with no
new question for each push.

Changing visibility, deleting the repository, publishing another project, or creating a
release requires the corresponding user instruction.

## Before and after an update

1. Read the README and this file. Inspect the working tree, the branch, the remotes and
   the remote changes.
2. Run `python3 -m py_compile *.py`. After a change to a prompt, run the calibration:
   the reader must stop on a made-up word in a known text (for example the word "copy" in
   a PR text that never says what is copied), and must read a text that says each term
   plainly with no stumble that blocks it. Run `git diff --check`.
3. Keep the README, the docstrings and the code in agreement. Run the tool on its own
   README after a change to it.
4. Commit only the intended changes, and push to `origin/main`. Do not force-push.
5. Check that GitHub's `main` has the expected commit, and record the state in the
   machine's WYN index.
