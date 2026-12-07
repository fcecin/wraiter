# wraiter

Tools that give the text that an AI wrote to a second AI model that sees only that text, and rewrite each block where that reader stumbles.

An AI does not take in its finished text as a new reader does. A new reader reads the text from the start, and at each word knows only what the text has said before that word. The AI's words stay in its context, but the AI never reads them again in that way. So it does not act on what is wrong with them. Paste the same text back in as a new message, and the same AI finds what is wrong at once.

A writer, a person or an AI, also cannot see the terms that it made up while it worked. It remembers what each term means, so the term looks clear to it. This is the curse of knowledge. A person who did not see the writing stumbles on the word and asks "what is this?".

This project, wraiter, feeds the output of each model call back in as the input of the next call. A reader, which is an AI agent call that knows only the text and what `--reader-knows` tells it, reads the text in order, one block at a time (a block is a paragraph, a list, a table, or a hunk of a diff), the way a person reads a pull request. Each stumble of the reader on a block (a place where it has to stop and guess) goes as input to a writer, which is a second agent call that also gets the change that the text describes. The writer answers with a new version of that block, or with a quote of an earlier line that already answers the stumble. The reader then reads that answer. This repeats until the reader reads that block with no stumble that blocks it, or until `--rounds` rounds are done. A stumble blocks the reader when a person would have to stop and guess, even if the guess is easy. A stumble that the same sentence answers at once only slows the reader.

## One pass over the docs of a repository

To have wraiter improve the docs of a repository, run from any directory:

    TMPDIR=<a directory that you own> python3 ~/wyn/wraiter/wraiter.py repo <the repository> --tier high --effort high

It edits the pages under `docs/` in place, in the order of the links of the index, with the README as the text that the reader read first. For each page it picks the form (tutorial, how-to, reference, explanation, overview), removes each sentence that its reader does not need or that tells again what the reader already read, repairs what a removal breaks, cuts the parts of sentences that serve no need, and puts the words of the field in place of the phrases that its people would not write. The facts are the source and build files of the repository. `--tier` and `--effort` set the cost (`high` is Opus or Sol at the effort high). `--report-only` changes no page, and `--readme` edits the README too. The reports go to `TMPDIR/wraiter-repo-<name>/`. Save or commit the docs first, because the pass changes them. Then run the checks of the repository, for example the build of its examples.

The owner of the docs reads the result and names what is still wrong. Each such complaint becomes a case of `bench/unlock.py` (see DEVELOPING.md), so that the next pass catches it.

## The tools

| Tool | What it does | Model calls |
| --- | --- | --- |
| `wraiter.py repo` | One pass over the docs of a repository, in place (see above). | about ten for each page |
| `wraiter.py needs` | Removes each sentence of a page that its reader does not need, for the form of the page, and lists the needs that no sentence serves. | about five for each page |
| `wraiter.py phrasing` | Puts the words of the field in place of each phrase of an HTML page that its people would not write. Its judge is a model of the other vendor. | one for each page |
| `wraiter.py rewrite` | Text in, text out. The reader reads the text one block at a time. When it stumbles on a block, the writer writes the block again, and the reader reads the new block before it goes on. With `--repo` (the path of a local clone of the repository that the links point into), the reader and the writer also see the lines that each code link (a GitHub link to lines of a file at a commit) opens, and a link whose text does not name what those lines show is a stumble. | about two for each block |
| `wraiter.py read` | Runs only the reader over a Markdown text or an HTML page, and lists each stumble with its question and guess. The reader also gets the code blocks next to each block of text, with their captions (`<p class="file">`), and it reads a `<dt>` and its `<dd>` as one block. | about one for each block |
| `coined_terms.py` | Lists the words that a change uses far more often than its base branch does. These are candidates for words that the change made up. | none, under a second |
| `confusion_pass.py` | A reader with no context reads the PR text, the commit message and the diff, and lists each phrase that a person could not place. | one |
| `link_targets.py --check` | For each code link of a Markdown text (a GitHub `blob/<commit>/<path>#L<n>` link), reads the lines that it points to with `git show` from a local clone. A model then judges whether the link text describes what those lines show. | one |
| `reading_compiler.py` | The same loop as `wraiter.py rewrite`, but over a whole change: the PR text, the commit message, and the text that the diff adds (comments, docs, test names). It reports each stumble with the writer's answer, and changes no file. | one for each block, then about two for each blocking stumble |

## Requirements

- Python 3.8 or later, and git.
- The Claude Code CLI (`claude`), the Codex CLI (`codex`), or the Antigravity CLI (`agy`), logged in. They use no API key.

## Agents and models

The tools are usually run by an AI agent, for example a Claude Code, Codex, or Antigravity session that calls wraiter. wraiter starts the reader and the writer as the same kind of agent as that one: `claude -p` under Claude Code, `codex exec` under Codex, and `agy --print` under Antigravity. `--agent auto`, the default, picks it (Claude Code sets `CLAUDECODE`, Codex sets variables that start with `CODEX_`, and Antigravity sets `ANTIGRAVITY_AGENT`). `--agent claude`, `--agent codex`, or `--agent agy` sets it. Each call has no saved session and no settings of the machine, and it runs in an empty directory, so that it knows only its prompt.

Two knobs set the cost of a call, and they name no product. The model tier is low, medium, high or max. The effort level is low, medium, high, xhigh or max. The driver of each agent in `agents.py` changes a tier into a model of that agent, and a level into its effort setting. The default is the tier high and the level high, for the reader and for the writer. `--reader-model`, `--writer-model`, `--effort`, `--reader-effort`, and `--writer-effort` set other values. A model option takes a tier, or the name of a model. The environment settings `WRAITER_MAX_MODEL` and `WRAITER_MAX_EFFORT` cap the two knobs for each tool of wraiter. Both caps are high by default. `WRAITER_MAX_CALLS` caps the model calls of one run.

## Use

The tools take a text as a Markdown file, and `wraiter.py read` also takes an HTML page. `wraiter.py rewrite` and `wraiter.py read` take it with `--in`, `confusion_pass.py`, `reading_compiler.py` and `coined_terms.py` with `--text`, and `link_targets.py` as its last argument. Put the PR title on the first line of a PR text. `--reader-knows` says what the reader knows before it reads. `--style` gives the writer the style rules of the project under review, for example the rules for code comments, and the writer's new lines follow them. The reader does not get them. A reader who knows the subject of the project, as `--reader-knows` says it, stumbles on a made-up word, but not on each term of that subject. `--context` gives the writer a file of facts, for example the diff of the change that the text describes, so that its new lines stay true. The writer of `wraiter.py rewrite` gets the change only through these files, and the reader does not get them. `reading_compiler.py` gets the diff itself, from `--base` and `--head` in `--repo`. `--repo` is the path of a local clone that has the commits that the code links of the text point to. Set `TMPDIR` to a directory that you own before you run a tool. The tools write their prompts there, and a prompt holds the text and the diff. A tool stops if `TMPDIR` is not set.

Rewrite a text until the reader reads it with no stumble that blocks it:

    TMPDIR=$PWD/tmp python3 wraiter.py rewrite --in pr-body.md --out pr-body.new.md \
        --context change.diff \
        --repo REPO \
        --reader-knows "Nim, libp2p and the design of a messaging node" \
        --skip-kind title --skip-section Changes --max-growth 1.5 \
        --reader-effort high --writer-effort medium

`--skip-kind` and `--skip-section` keep read-only blocks (such as a PR title or a `Changes` list) in the reader's mental model without spending rewrite rounds on them. `--read-before` feeds prior texts (such as an earlier PR in a stack or a glossary) into the reader. `--max-growth` rejects rewrites longer than a multiple of the old block, `--forbid-regex` rejects rewrites matching a pattern outside link targets, and when a guard rejects a proposal the writer gets the rejection reason on its next round instead of aborting. An unchanged proposal stops immediately without re-reading.

The reader gets only the text. The writer also gets each `--context` file (for example the diff that the text describes), so that each new line stays true. `wraiter.py rewrite` also writes a log of each change, with the stumble that caused it, to a file with the name of `--out` and `.log.md` added, here `pr-body.new.md.log.md`. A stumble blocks the reader when a person has to stop and guess, even if the guess is easy: a term that the text uses before it says what it is, a phrase with two readings, or "it" or "the X" with no clear referent.

Read a Markdown text or an HTML page with the reader only, and list each stumble:

    TMPDIR=$PWD/tmp python3 wraiter.py read --in page.html --out stumbles.md \
        --reader-knows "Python and the design of a key-value store"

The words that a change may have made up, with no model:

    python3 coined_terms.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt

For each listed word, check whether the base branch uses it in the same sense, and whether the PR text, the commit message or the comment that uses it says what it is at its first use. If neither is true, replace it there with the word that the base branch uses, or with plain words.

Check that each code link of a text names what it opens:

    TMPDIR=$PWD/tmp python3 link_targets.py --repo REPO --check pr-body.md

One pass of a reader with no context:

    TMPDIR=$PWD/tmp python3 confusion_pass.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading.md \
        --reader-knows "Nim, libp2p and the design of a messaging node"

The reader and writer loop of `reading_compiler.py`, over each block of a change (the PR text, the commit message and the diff), not over one text as in `wraiter.py rewrite`. Its `--out` is the prefix of two output files, here `reading.md` and `reading.json`:

    TMPDIR=$PWD/tmp python3 reading_compiler.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading \
        --reader-knows "Nim, libp2p and the design of a messaging node" \
        --style "Code comments: one sentence on each line, at most 88 columns."

## How the reading compiler works

1. **Split.** The change is cut into blocks in the order of a reviewer: the PR title, each paragraph and each list of the PR text, the commit message, and then each diff hunk that adds text for a person (comments, doc comments, test and suite names, log text, error text, Markdown), with the code of the hunk.
2. **Read.** The reader is an agent call with no context. It reads one block at a time, and it keeps a mental model: the terms that it was told, the terms that it had to guess, the facts that it accepts, and its open questions. For each sentence, it says what it now takes the sentence to mean, and where it stumbles. The PR text and the commit message come first. Then each file of the diff is read from its own copy of the mental model that the reader has after the PR text and the commit message, so the files can be read in parallel.
3. **Answer.** The writer is a second agent call. It gets the whole change and the stumbles as its input. For each stumble, it quotes a line before the stumble that answers it, or it writes a new version of the line.
4. **Read again.** The reader reads each answer from the mental model that it had at that block. A stumble is closed when the reader no longer stumbles. Else its new stumble goes back to the writer, for at most `--rounds` rounds (default 2).

`reading_compiler.py` writes two files whose names start with the value of `--out`, called PREFIX here (in the example above, `--out reading` gives `reading.md` and `reading.json`). `PREFIX.md` has one entry for each stumble: its place (a file and a line, or a section of the PR text), the phrase, the reader's question and guess, and the last answer of the writer, marked as closed (the reader no longer stumbles) or open. `PREFIX.json` has each block, each stumble, each answer, and the reread of each round.

## Limits

- The extraction of the text for a person from a diff, in `coined_terms.py` and `reading_compiler.py`, knows Nim (comments, the names of `test`, `asyncTest` and `suite`, log calls, `err(...)`) and Markdown. For another language, add its patterns to `human_text` in `coined_terms.py`.
- The reader is a model. It can stumble where a person would not, and the reverse. The writer's new lines are proposals, so read each one before you apply it.
- The reading compiler makes one model call for each block of the change, and more for the loop. A pull request of 50 blocks takes some minutes.

## How it was checked

- On a pull request whose text used a term that it never defined, many times, `coined_terms.py` listed that term first: the change used it about as many times as all of the base branch used it.
- `confusion_pass.py`, with no context, asked what that term names.
- The reader of `wraiter.py rewrite` blocked on the term at its first uses. After the author of the pull request wrote the text again in the words of the base branch, the reader read each block of that text, and of the texts of three other pull requests of the same project, with no blocking stumble.
- In one of those texts, the text of a code link described something that its line did not show. Without `--repo` the reader did not see where the link went, and it did not flag it. With `--repo`, it saw the line and blocked on the link. The writer gave a link text that described the line, with the same target, and the reader read it with no stumble.
- With Opus as the reader, the default since that check, the reader still blocks on the undefined term and on that link. It is stricter than the Sonnet reader before it. On a PR text that the Sonnet reader read with no blocking stumble, it found 8 blocking stumbles, and one of them was a false claim of that text.
- The Codex path has had no live run yet, because the Codex account had hit its usage limit. That limit showed a bug: a failed call gave an empty answer, which the reader counted as no stumble. Now a failed or empty call stops the tool with its reason, so a reader that cannot run never reports a clean text.
- A first version of the reader marked a stumble as blocking only when it had no sure guess. It let an undefined term pass when the guess was easy. A person still has to stop and guess, so the rule now blocks on each guess. After each change to a prompt, run the bench of `DEVELOPING.md`: the reader must block on a term that a text never defines, and must read a plain text with no blocking stumble.

## Publication

Published at [github.com/fcecin/wraiter](https://github.com/fcecin/wraiter). See [PUBLISHING.md](PUBLISHING.md) for how it is maintained.

## License

MIT. See [LICENSE](LICENSE).
