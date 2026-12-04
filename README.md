# wraiter

Tools that make an AI read what it writes.

An AI does not take in its finished text as a new reader does. Its words stay in its context, but it never reads them again from the start, with only what the text has said so far. So it does not act on what is wrong with them. Paste the same text back in as a new message, and the same AI finds what is wrong at once.

A writer also cannot see the words that it made up. It remembers what each one means, so the word looks clear to it. This is the curse of knowledge. A person who did not see the writing stumbles on the word and asks "what is this?".

wraiter makes each output the next input. A reader with no context reads the text in order, the way a person reads a pull request. Each stumble goes to a writer as its input, and each answer goes back to the reader, until the reader reads the line with no stumble.

## The tools

| Tool | What it does | Model calls |
| --- | --- | --- |
| `wraiter.py rewrite` | Text in, text out. The reader reads the text one block at a time. When it stumbles on a block, the writer writes the block again, and the reader reads the new block before it goes on. | about two for each block |
| `coined_terms.py` | Lists the words that a change uses far more often than its base branch does. These are candidates for words that the change made up. | none, under a second |
| `confusion_pass.py` | A reader with no context reads the PR text, the commit message and the diff, and lists each phrase that a person could not place. | one |
| `link_targets.py --check` | Opens each code link of a Markdown text at its line, and a reader judges whether the link text names what that line shows. "The two passes" on a link to one line that filters a list fails. | one |
| `reading_compiler.py` | The reader reads the change one part at a time and never sees ahead. Each stumble goes to the writer, and each answer goes back to the reader. | one for each part, then the loop |

## Requirements

- Python 3.8 or later, and git.
- The Claude Code CLI (`claude`), logged in. The tools run `claude -p` with no tools, no settings and no saved session. They use no API key.

## Use

Rewrite a text until the reader reads it with no stumble that blocks it:

    TMPDIR=$PWD/tmp python3 wraiter.py rewrite --in pr-body.md --out pr-body.new.md \
        --context change.diff \
        --reader-knows "Nim, libp2p and the design of a messaging node"

The reader gets only the text. The writer also gets each `--context` file (for example the diff that the text describes), so that each new line stays true. `pr-body.new.md.log.md` lists each change, with the stumble that caused it. A stumble blocks the reader when a person has to stop and guess, even if the guess is easy: a term that the text uses before it says what it is, a phrase with two readings, or "it" or "the X" with no clear referent.

The words that a change may have made up, with no model:

    python3 coined_terms.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt

For each listed word, check whether the base branch uses it in the same sense, and whether the text says what it is where it first uses it. If neither is true, replace the word.

Check that each code link of a text names what it opens:

    python3 link_targets.py --repo REPO --check pr-body.md

One pass of a reader with no context:

    TMPDIR=$PWD/tmp python3 confusion_pass.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading.md \
        --reader-knows "Nim, libp2p and the design of a messaging node"

The full loop:

    TMPDIR=$PWD/tmp python3 reading_compiler.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading \
        --reader-knows "Nim, libp2p and the design of a messaging node" \
        --style "Code comments: one sentence on each line, at most 88 columns."

Put the PR title on the first line of the PR text file. `--reader-knows` says what the reader knows before it reads. A reader who knows the field stumbles on a made-up word, but not on each term of the field. `TMPDIR` must be a directory that you own, because the tools write their prompts there.

## How the reading compiler works

1. **Split.** The change is cut into parts in the order of a reviewer: the PR title, each paragraph and each list of the PR text, the commit message, and then each diff hunk that adds text for a person (comments, doc comments, test and suite names, log text, error text, Markdown), with the code of the hunk.
2. **Read.** The reader is a `claude -p` call with no context. It reads one part at a time, and it keeps a mental model: the terms that it was told, the terms that it had to guess, the facts that it accepts, and its open questions. For each sentence, it says what it now takes the sentence to mean, and where it stumbles. The PR text and the commit message come first. Then each file of the diff is read from its own copy of the mental model that the reader has after the PR text and the commit message, so the files can be read in parallel.
3. **Answer.** The writer is a second `claude -p` call. It gets the whole change and the stumbles as its input. For each stumble, it quotes a line before the stumble that answers it, or it writes a new version of the line.
4. **Read again.** The reader reads each answer from the mental model that it had at that part. A stumble is closed when the reader no longer stumbles. Else its new stumble goes back to the writer, for at most `--rounds` rounds (default 2).

`PREFIX.md` has one entry for each stumble: its place (a file and a line, or a section of the PR text), the phrase, the reader's question and guess, and the last answer of the writer, marked as accepted or not. `PREFIX.json` has each part, each stumble, each answer, and the reread of each round.

## Limits

- The text extraction knows Nim (comments, the names of `test`, `asyncTest` and `suite`, log calls, `err(...)`) and Markdown. For another language, add its patterns to `human_text` in `coined_terms.py`.
- The reader is a model. It can stumble where a person would not, and the reverse. The writer's new lines are proposals, so read each one before you apply it.
- The reading compiler makes one model call for each part of the change, and more for the loop. A pull request of 50 parts takes some minutes.

## How it was checked

- On a pull request whose text said "a copy of the message" in about 40 places, with no word on what is copied, `coined_terms.py` listed "copy" first: 49 uses in the change, against 50 in all of the base branch.
- `confusion_pass.py` found the same word with no context: "What is a 'copy'? Who receives it, from where, and through which protocol?"
- The reader of `wraiter.py rewrite` blocks on that phrase at its first two uses in the old text. After a rewrite in the words of the base branch, it read each block of four PR texts with no stumble that blocks it.
- A first version of the reader marked a stumble as blocking only when it had no sure guess. It let "a copy" pass, because the guess was easy. A person still has to stop and guess, so the rule now blocks on each guess. Run the same check after each change to a prompt: the reader must block on a made-up word in a known text, and must read a plain text with no blocking stumble.

## Publication

Published at [github.com/fcecin/wraiter](https://github.com/fcecin/wraiter). See [PUBLISHING.md](PUBLISHING.md) for how it is maintained.

## License

MIT. See [LICENSE](LICENSE).
