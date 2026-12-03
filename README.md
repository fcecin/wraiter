# wraiter

Tools that make an AI read what it writes.

An AI does not read its own output. What it writes never comes back as its input, so it does not act on it. Paste the output back in, and the same AI finds the fault at once.

A writer also cannot see the words that it made up. It remembers what each one means, so the word looks clear to it. This is the curse of knowledge. A reader who did not watch the writing stops at the word and asks "what is this?".

wraiter closes the loop. A reader with no context reads the text in order, the way a person reads a pull request. Each place where it stops goes back to the writer as input. The writer answers each one, and the reader reads the answer again, until it reads with no stop.

## The tools

| Tool | What it does | Model calls |
| --- | --- | --- |
| `coined_terms.py` | Lists the words that a change uses far more often than its base branch does. These are the words that the change made up. | none, under a second |
| `confusion_pass.py` | A reader with no context reads the PR text, the commit message and the diff, and lists each phrase that a person could not place. | one |
| `reading_compiler.py` | A reader with a mental model reads the change one part at a time and never sees ahead. Each stumble goes to a writer, and each answer goes back to the reader. | one for each part, then the loop |

## Requirements

- Python 3.8 or later, and git.
- The Claude Code CLI (`claude`), logged in. The tools run `claude -p` with no tools, no settings and no saved session. They use no API key.

## Use

Words that a change made up, with no model:

    python3 coined_terms.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt

One pass of a reader with no context:

    TMPDIR=$PWD/tmp python3 confusion_pass.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading.md \
        --reader-knows "Nim, libp2p and the design of a messaging node"

The full loop:

    TMPDIR=$PWD/tmp python3 reading_compiler.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading \
        --reader-knows "Nim, libp2p and the design of a messaging node"

Put the PR title on the first line of the PR text file. `--reader-knows` sets what the reader knows before it reads. A reader who knows the field stops at a made-up word, but not at each term of the field. `TMPDIR` must be a directory that you own, because the tools write their prompts there.

## How the reading compiler works

1. **Segment.** It splits the change in the order of a reviewer: the PR title, each paragraph and each list of the PR text, the commit message, and then each diff hunk that adds text for a person to read (comments, doc comments, test and suite names, log text, error text, Markdown), with the code of the hunk.
2. **Read.** A reader with no context reads one part at a time. It keeps a mental model: the terms that it was told, the terms that it had to guess, the facts that it accepts, and its open questions. For each sentence, it says what it now takes the sentence to mean, and where it stops. Each stop is a diagnostic at a file and a line. The PR text and the commit message come first. Then the files of the diff are read in parallel, each from the mental model after the texts.
3. **Answer.** A writer that knows the whole change gets each stop as its input. It quotes a line before the stop that answers it, or it writes the line again.
4. **Read again.** The reader reads each answer from the same mental model that it had at that point. A stop is closed when the reader no longer stops. Else its new stop goes back to step 3, for at most `--rounds` rounds.

The outputs are `PREFIX.md`, with one entry for each stop (the line, the phrase, the reader's question and guess, and the rewrite that the reader accepted), and `PREFIX.json`, with each part, each stop, each answer and each second reading.

## Limits

- The text extraction knows Nim (comments, the names of `test`, `asyncTest` and `suite`, log calls, `err(...)`) and Markdown. For another language, add its patterns to `human_text` in `coined_terms.py`.
- The reader is a model. It can stop where a person would not, and the reverse. The rewrites are proposals, so read each one before you apply it.
- The reading compiler makes one model call for each part of the change, and more for the loop. A pull request of 50 parts takes some minutes.

## License

MIT. See [LICENSE](LICENSE).
