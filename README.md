# wraiter

Tools that give the text that an AI wrote to a reader with no context, and rewrite each block that the reader stumbles on.

An AI does not take in its finished text as a new reader does. A new reader reads the text from the start, and at each word knows only what the text has said before that word. The AI's words stay in its context, but the AI never reads them again in that way. So it does not act on what is wrong with them. Paste the same text back in as a new message, and the same AI finds what is wrong at once.

A writer, a person or an AI, also cannot see the terms that it made up while it worked, such as "a copy" for a message that comes back from the network. It remembers what each term means, so the term looks clear to it. This is the curse of knowledge. A person who did not see the writing stumbles on the word and asks "what is this?".

This project, wraiter, makes each output of a model call the next input. A reader, which is a `claude -p` call that knows only the text and what `--reader-knows` tells it, reads the text in order, one block at a time (a block is a paragraph, a list, a table, or a hunk of a diff), the way a person reads a pull request. Each stumble of the reader on a block (a place where it has to stop and guess) goes as input to a writer, which is a second `claude -p` call that also gets the change that the text describes. The writer answers with a new version of that block, or with a quote of an earlier line that already answers the stumble. The reader then reads that answer. This repeats until the reader reads that block with no stumble that blocks it, or until `--rounds` rounds are done. A stumble blocks the reader when a person would have to stop and guess, even if the guess is easy. A stumble that the same sentence answers at once only slows the reader.

## The tools

| Tool | What it does | Model calls |
| --- | --- | --- |
| `wraiter.py rewrite` | Text in, text out. The reader reads the text one block at a time. When it stumbles on a block, the writer writes the block again, and the reader reads the new block before it goes on. With `--repo` (the path of a local clone of the repository that the links point into), the reader and the writer also see the lines that each code link (a GitHub link to lines of a file at a commit) opens, and a link whose text does not name what those lines show is a stumble. | about two for each block |
| `wraiter.py read` | Runs only the reader over a Markdown text or an HTML page, and lists each stumble with its question and guess. The reader also gets the code blocks next to each block of text, with their captions (`<p class="file">`), and it reads a `<dt>` and its `<dd>` as one block. | about one for each block |
| `coined_terms.py` | Lists the words that a change uses far more often than its base branch does. These are candidates for words that the change made up. | none, under a second |
| `confusion_pass.py` | A reader with no context reads the PR text, the commit message and the diff, and lists each phrase that a person could not place. | one |
| `link_targets.py --check` | For each code link of a Markdown text (a GitHub `blob/<commit>/<path>#L<n>` link), reads the lines that it points to with `git show` from a local clone. A model then judges whether the link text names what those lines show. For example, it flags a link with the text "the two passes" whose line only filters a list. | one |
| `reading_compiler.py` | The reader reads the change one block at a time and never sees ahead. Each stumble goes to the writer, and each answer goes back to the reader. | one for each block, then about two for each blocking stumble |

## Requirements

- Python 3.8 or later, and git.
- The Claude Code CLI (`claude`), logged in. The tools run `claude -p` with no tools, no settings and no saved session. They use no API key.

## Use

The tools take the text of a pull request as a Markdown file: the `--in` file of `wraiter.py rewrite`, or a `--text` file of the other tools. Put the PR title on its first line. `--reader-knows` says what the reader knows before it reads. `--style` gives the writer the style rules of the project under review, for example the rules for code comments, and the writer's new lines follow them. The reader does not get them. A reader who knows the subject of the project, as `--reader-knows` says it, stumbles on a made-up word, but not on each term of that subject. `--context` gives the writer a file of facts, for example the diff of the change that the text describes, so that its new lines stay true. The reader does not get it. `--repo` is the path of a local clone that has the commits that the code links of the text point to. `TMPDIR` must be a directory that you own, because the tools write their prompts there.

Rewrite a text until the reader reads it with no stumble that blocks it:

    TMPDIR=$PWD/tmp python3 wraiter.py rewrite --in pr-body.md --out pr-body.new.md \
        --context change.diff \
        --repo REPO \
        --reader-knows "Nim, libp2p and the design of a messaging node"

The reader gets only the text. The writer also gets each `--context` file (for example the diff that the text describes), so that each new line stays true. `pr-body.new.md.log.md` lists each change, with the stumble that caused it. A stumble blocks the reader when a person has to stop and guess, even if the guess is easy: a term that the text uses before it says what it is, a phrase with two readings, or "it" or "the X" with no clear referent.

Read a Markdown text or an HTML page with the reader only, and list each stumble:

    TMPDIR=$PWD/tmp python3 wraiter.py read --in page.html --out stumbles.md \
        --reader-knows "Python and the design of a key-value store"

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

The reader and writer loop of `reading_compiler.py`, over each block of a change (the PR text, the commit message and the diff), not over one text as in `wraiter.py rewrite`. Its `--out` is the prefix of two output files, here `reading.md` and `reading.json`:

    TMPDIR=$PWD/tmp python3 reading_compiler.py --repo REPO --base main --head my-branch \
        --text pr-body.md --text commit-msg.txt --out reading \
        --reader-knows "Nim, libp2p and the design of a messaging node" \
        --style "Code comments: one sentence on each line, at most 88 columns."

## How the reading compiler works

1. **Split.** The change is cut into blocks in the order of a reviewer: the PR title, each paragraph and each list of the PR text, the commit message, and then each diff hunk that adds text for a person (comments, doc comments, test and suite names, log text, error text, Markdown), with the code of the hunk.
2. **Read.** The reader is a `claude -p` call with no context. It reads one block at a time, and it keeps a mental model: the terms that it was told, the terms that it had to guess, the facts that it accepts, and its open questions. For each sentence, it says what it now takes the sentence to mean, and where it stumbles. The PR text and the commit message come first. Then each file of the diff is read from its own copy of the mental model that the reader has after the PR text and the commit message, so the files can be read in parallel.
3. **Answer.** The writer is a second `claude -p` call. It gets the whole change and the stumbles as its input. For each stumble, it quotes a line before the stumble that answers it, or it writes a new version of the line.
4. **Read again.** The reader reads each answer from the mental model that it had at that block. A stumble is closed when the reader no longer stumbles. Else its new stumble goes back to the writer, for at most `--rounds` rounds (default 2).

`reading_compiler.py` writes two files whose names start with the value of `--out`, called PREFIX here (in the example above, `--out reading` gives `reading.md` and `reading.json`). `PREFIX.md` has one entry for each stumble: its place (a file and a line, or a section of the PR text), the phrase, the reader's question and guess, and the last answer of the writer, marked as closed (the reader no longer stumbles) or open. `PREFIX.json` has each block, each stumble, each answer, and the reread of each round.

## Limits

- The text extraction knows Nim (comments, the names of `test`, `asyncTest` and `suite`, log calls, `err(...)`) and Markdown. For another language, add its patterns to `human_text` in `coined_terms.py`.
- The reader is a model. It can stumble where a person would not, and the reverse. The writer's new lines are proposals, so read each one before you apply it.
- The reading compiler makes one model call for each block of the change, and more for the loop. A pull request of 50 blocks takes some minutes.

## How it was checked

- On a pull request whose text said "a copy of the message" in about 40 places, with no word on what is copied, `coined_terms.py` listed "copy" first: 49 uses in the change, against 50 in all of the base branch.
- `confusion_pass.py` found the same word with no context: "What is a 'copy'? Who receives it, from where, and through which protocol?"
- The reader of `wraiter.py rewrite` blocks on "a copy of the message" at its first two uses in the old text of that pull request. After the author wrote the text again in the words of the base branch, the reader read each block of four PR texts with no blocking stumble.
- In the text of one of those pull requests, a link with the text "two passes for peers with no connection" opened one line that filters a list. The reader did not see where links go, so it did not flag the link. With `--repo`, the reader sees the lines of each code link, and it blocked on that link: "The link opens a single line ... which filters one list. It shows no passes." The writer renamed the link "a filter that takes those IDs out of the `notConnected` list", with the same target, and the reader read it with no stumble.
- A first version of the reader marked a stumble as blocking only when it had no sure guess. It let "a copy" pass, because the guess was easy. A person still has to stop and guess, so the rule now blocks on each guess. Run the same check after each change to a prompt: the reader must block on a made-up word in a known text, and must read a plain text with no blocking stumble.

## Publication

Published at [github.com/fcecin/wraiter](https://github.com/fcecin/wraiter). See [PUBLISHING.md](PUBLISHING.md) for how it is maintained.

## License

MIT. See [LICENSE](LICENSE).
