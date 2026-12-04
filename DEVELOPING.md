# Developing wraiter

This file gives the design of wraiter and the rules for a change to it. Read it before you change the code. `README.md` tells how to use the tools, and `PUBLISHING.md` tells how to publish a change.

wraiter is a set of command-line tools. Each tool gives a text to a language model that reads it as a person with no context does, and reports each place where it stumbles. That model is the *reader*. Some tools also have a second model call, the *writer*, which writes a new form of a block where the reader stumbled.

This file gives the design. On December 4, 2026, the commands `wraiter.py read` and `wraiter.py rewrite` run as workflows of components. The code of `reading_compiler.py`, `confusion_pass.py`, `coined_terms.py` and `link_targets.py` is still in those scripts, and the section "The order of the work" says how it moves into the design.

## The design

wraiter has two kinds of parts: components and workflows.

- **A component does one job.** It reads records, and it writes records. A record is one JSON object for one block of a text (see "The record"). It keeps no state between runs, except the cache of model calls. For example, no component both reads a text with the reader and writes a new form of it.
- **A workflow only arranges components.** It imports components, and it returns one call of `pipeline(...)`, the function of `pipe.py` that connects components in order (see "pipe.py"). It has no condition, no loop and no change to a record.
- **When a workflow needs logic, that logic is a component.** A workflow with logic holds a component that the other workflows cannot use. Move the logic into a new component in `components/`, and call it from the workflow.
- **Model calls are visible.** Only the components that the table below marks as "model" call a model. Each other component gives the same output for the same input, and a test can check it with no model.
- **The bench measures each change.** The bench is a set of texts with known stumbles, and a script that runs the tools on them (see "The bench"). A change to a component, a prompt or a workflow runs the bench. Put the result in the commit message.

This is the design of the Unix tools, in Python: small programs that do one thing, and pipelines that connect them. Python, and not shell, connects them, so that a workflow runs the same on Linux, macOS and Windows, and so that a failed stage stops the workflow.

## Layout

```
components/    one module for each job
workflows/     the arrangements of components
pipe.py        pipeline(), the command-line wrapper, and the cache
agents.py      the start of a model call (claude -p or codex exec)
bench/         the fixtures, the runner, and the check of the workflows
```

## The record

The stages pass records as JSON Lines: one JSON object on each line. A record is one block of a text:

```json
{"id": "guides.html#12", "source": "guides.html", "kind": "paragraph",
 "text": "...", "place": {"section": "...", "line": 40}}
```

- `kind` is one of `title`, `heading`, `paragraph`, `list`, `table`, `definition`, `code` and `caption`. When the input is a change to a repository (a commit with its diff), the kinds also include `commit-message` and `hunk`.
- A *text block* is a record of any kind except `code` and `caption`. The reader reads the text blocks, and it sees the code blocks only as context.
- A stage adds fields to a record. It can replace a field that it added itself, but it does not remove or change a field that another stage added. No stage removes a record. So a later stage can read each field and each record of an earlier stage.
- The fields that the stages add are `code` (the code blocks of the same text that are next to a block), `links` (the lines that each code link opens; a code link is a GitHub link to lines of a file at a commit), `findings` (the results of the checks of a block, with or without a model), `selected` (the block goes to the writer), `reading` (what the reader took each sentence to mean, its stumbles, and the knowledge of the reader after the block, which the next block starts from), `proposal` (a new form of the block, or a quote of an earlier line that answers the stumble), `limited` (the reason why `limit` refused a proposal), and `verdict` (if the reader still stumbles on the proposal).
- The record order is the order of the text. The reader reads the records in that order.

## The components

| Component | Its job | Model | Where the code is now |
|---|---|---|---|
| `parse` | Cuts a Markdown text, an HTML page or a diff into block records. It picks the format from the name of the file. | no | `blocks_of()` in `wraiter.py`, `html_blocks.py`, `text_segments()` and `diff_segments()` in `reading_compiler.py` |
| `attach-code` | Adds to each text block the code blocks and captions that are next to it. | no | `nearby_code()` in `wraiter.py` |
| `attach-links` | Adds to each block the lines that each of its code links opens, read with `git show` from a local clone of the repository that the links point to. The user gives its path. | no | `link_view()` in `wraiter.py`, `pairs_of()` in `link_targets.py` |
| `detect-coined` | Adds the words that a change uses far more often than its base branch. | no | `coined_terms.py` |
| `judge-links` | Adds, for each code link, if its text names what its lines show. | model | `link_targets.py --check` |
| `walk` | Gives each text block, in order, to the steps that it gets as options, and carries the knowledge of the reader from block to block: after the steps, the knowledge grows by the last `reading` of the block. So a block that a writer changed is read before the next block with its new text. It calls a model only through its steps. | no |
| `read` | Reads one text block with the knowledge of the reader before it, and adds a `reading`. `walk` runs it on each block. | model | `READ_TASK` and `fold()` in `reading_compiler.py` |
| `read-whole` | Reads all the blocks in one call, as a reviewer reads a pull request, and adds the stumbles. | model | `confusion_pass.py` |
| `select` | Adds `selected` to each block with a stumble that blocks the reader. It passes on each record. | no | `blocking()` in `wraiter.py` |
| `propose` | Writes a new form of each block with `selected`, into `proposal`. | model | `REWRITE_TASK` in `wraiter.py` |
| `answer` | For each stumble of a block with `selected`, quotes an earlier line that answers it, or writes a new form of the line where the reader stumbled, into `proposal`. | model | `ANSWER_TASK` in `reading_compiler.py` |
| `rounds` | Runs the components that it gets as options (`propose`, `limit` and `reread`) on each block with `selected`, and again while the `verdict` of the block has a blocking stumble, at most `WRAITER_ROUNDS` times. It calls a model only through those components. | no |
| `limit` | Adds `limited` to each proposal that changes a link, or that is longer than its block by more than `WRAITER_MAX_GROWTH`. It removes no field. | no | the link check in `wraiter.py` |
| `reread` | Reads each proposal with the state of knowledge of its block, and adds a `verdict`. | model | `REREAD_TASK` in `reading_compiler.py` |
| `report` | Writes a Markdown report of the records for a person. | no | the logs in `wraiter.py` and `reading_compiler.py` |
| `apply` | Writes the source again with the current text of each block: the last proposal that `limit` did not refuse, else the old text. | no | the end of `rewrite()` in `wraiter.py` |

A component has a `run(records, **options)` function, which is a generator of records. It can also run alone as a command: `python3 -m components.parse page.html | python3 -m components.read`. The command reads JSON Lines on standard input and writes JSON Lines to standard output. Use it to examine one stage.

## The workflows

| Workflow | Its components | The command of today that it replaces |
|---|---|---|
| `read` | `parse`, `attach-code`, `attach-links`, `walk` (with `read`), `report` | `wraiter.py read` |
| `rewrite` | `parse`, `attach-code`, `attach-links`, `walk` (with `read`, `select`, and `rounds` with `propose`, `limit` and `reread`), `apply`, `report` | `wraiter.py rewrite` |
| `pr-check` | `parse` (diff), `detect-coined`, `read`, `select`, `rounds` (with `answer` and `reread`), `report` | `reading_compiler.py` |
| `confusion` | `parse` (diff), `read-whole`, `report` | `confusion_pass.py` |
| `coined` | `parse` (diff), `detect-coined`, `report` | `coined_terms.py` |
| `links` | `parse`, `attach-links`, `judge-links`, `report` | `link_targets.py --check` |

The repeat of a writer and the reader is the component `rounds`, and the order of the blocks is the component `walk`, so the workflows have no loop. Each round replaces the `proposal`, `limited` and `verdict` of the round before it. `walk` and `rounds` have no command form, because their options are other components. The components that `walk` runs give a function `one(record, state, doc, **options)` for one block, and the others give `run(records, **options)`.

`propose` and `answer` are two writers, and a workflow uses one of them. Both write `proposal`. From `propose`, it is one new form of the block. From `answer`, it is a list with one entry for each stumble.

The commands of today stay as thin files that call their workflow, with the same options, until no user calls them.

## Rules that the owner set

- The reader and the writer are the same kind of agent as the one that runs the tools: `claude -p` under Claude Code, and `codex exec` under Codex. `agents.py` picks it.
- The default model is Opus for Claude and Sol for Codex. Do not use a frontier model that costs more, such as Claude Fable.
- A model call that fails or gives no answer stops the tool. A component does not go on with an empty result, and the cache does not keep such a call.

## pipe.py

- `pipeline(first, *stages)` connects the stages. `first` gives the first records, for example `parse.run(path)`. A stage is a `run` function, or a pair of a `run` function and its options. A failed stage stops the pipeline with its error.
- `cli(run)` makes a command of a component.
- The cache keeps the answer of each model call in the directory that the environment variable `WRAITER_CACHE` names. With no `WRAITER_CACHE`, there is no cache. The key is a hash of the agent, the model, the effort (the reasoning effort that the agent command gets, for example `high`), the system prompt and the prompt. A run on a text with one changed block calls the model again only for that block, and for the blocks after it whose state of knowledge changed.

## Settings

Workflows take options only for what to read and where to write, for example the input file and the path of the clone. The settings of how to read come from the environment:

| Variable | Use | Default |
|---|---|---|
| `WRAITER_AGENT` | `claude`, `codex` or `auto` | `auto` |
| `WRAITER_READER_MODEL` | the model of `read`, `read-whole`, `reread` and `judge-links` | the default of `agents.py` |
| `WRAITER_WRITER_MODEL` | the model of `propose` and `answer` | the default of `agents.py` |
| `WRAITER_ROUNDS` | how many times `rewrite` writes one block, at most | `2` |
| `WRAITER_MAX_GROWTH` | how much longer than its block a proposal can be, as a factor | no limit |
| `WRAITER_EFFORT` | the effort of the model calls | `high` |
| `WRAITER_CACHE` | the directory of the cache | no cache |
| `TMPDIR` | the directory where each model call gets its empty working directory and its prompt file | none: the tools stop if it is not set |

The options of the commands of today, such as `--reader-model`, set these variables.

## The bench

The bench shows if a change makes the tools better or worse. Run it after each change, and put its result in the commit message.

- `bench/fixtures/` has one directory for each fixture. A fixture has a source text, the kind of its input (`text` or `change`), the stumbles that the reader must find (`must.jsonl`: each stumble that a person judged real, also one that a person added because the reader missed it), the phrases on which the reader must not stumble (`must-not.jsonl`), and for a rewrite a limit of the length of a new block. The bench checks the new blocks against that limit. The workflow itself uses `WRAITER_MAX_GROWTH`.
- `python3 bench/run.py WORKFLOW` runs a workflow with a reader (`read`, `rewrite`, `pr-check` or `confusion`) on each fixture of its kind of input, with the settings of the environment, and prints for each fixture and in total:
  - the recall: how many of the stumbles in `must.jsonl` the reader found;
  - the false stumbles: how many of the phrases in `must-not.jsonl` the reader stumbled on;
  - for a rewrite, the length of each new block against its old block.
- The workflows `coined` and `links` have no reader. The bench compares their findings with a list of expected findings (`findings.jsonl`) in the fixture.
- `bench/check_workflows.py` parses each file of `workflows/`, and fails when a file has a statement other than imports, one `def` and one `return pipeline(...)`.

The principle of the reader is this: a stumble is a place where the knowledge of the reader so far does not give a sentence what it needs. The fixtures sample that principle, so that a change that breaks it shows in the numbers. A fixture holds one kind of defect, in a short text that was made up for it. It does not hold the text of a project that wraiter read. When a read of a real text shows a new kind of defect that the reader misses, or a new kind of false stumble, write a new short text with that kind of defect, and add it as a fixture.

A fixture holds exactly one defect, of its kind, and no other. Each other sentence of it must give a careful reader all that the sentence needs, and the text of a fixture with no defect must answer each question that a careful reader can ask of it. When the reader stumbles on a fixture where it must not, examine the fixture first: often the text has a second defect that the writer of the fixture did not see. Then examine the reader.

The first fixtures, one for each kind:

| Kind | The fixture | The reader must |
|---|---|---|
| A made-up term | A text that uses a term that it never defines. | stumble on the term |
| A plain text | The same text, with each term made plain. | read it with no blocking stumble |
| A contradiction between two blocks | A rule, and a later block that gives advice that breaks the rule. | stumble on the advice |
| A statement that the code next to it does not support | A sentence about the form of a value, next to a code block that gives the value in another form. | stumble on the sentence |
| A referent with nothing before it | "it", "this" or "the program", with no earlier text that it can point to. | stumble on it |
| Code next to the text | "This program prints the sum", with the program in the code block just below. | not stumble on "this program" |
| A signature and its text | A `<dt>` with a signature, and a `<dd>` that says what it does. | not stumble on the signature |

## The order of the work

1. Make the bench, and run it with the commands of today. Until the workflows exist, `bench/run.py` maps each workflow name to the command that the workflow will replace. This gives the numbers to compare with.
2. Make `pipe.py` and the record.
3. Move one component at a time out of the scripts: the parsers first, then `attach-code` and `attach-links`, then `read`, then the others. After each move, the bench must give the same numbers.
4. Write the workflows, and make the commands of today call them.
5. Add the cache.

## Rules for a change

- **Write each rule at the level of its principle, everywhere.** In the README, this file, `PUBLISHING.md`, the docstrings, the prompts, the help texts and the commit messages, state the property that all the cases of a rule share. Do not define a rule by a list of cases, and do not explain it with an example from a project or a situation. A model reads these texts too: a prompt, or the README that an agent reads before it runs a tool. A list of cases teaches the model those cases, as a program that tests `a == 1`, then `a == 2`, then `a == 3` handles only those values, and the model fails on the next case. A rule that names the shared property covers that case too. Names of kinds are fine when the principle comes first and each kind is one part of it. A fixture is the one place for a concrete text, and that text is made up for its kind of defect.

- Run `python3 -m py_compile` on each file, `bench/check_workflows.py`, and the bench.
- Before a change to a prompt or to a component with a model, run the bench and keep its numbers as the baseline. After the change, run it again on the same fixtures. Give the two results in the commit message. A change that finds fewer real stumbles, or that makes more false stumbles, needs a reason in that message.
- A change to a fixture is a change to the measure. Run the baseline again after it, before you change the code.
- Keep `README.md`, the docstrings and the code in agreement. After a change to the text of the README, read it with `wraiter.py read`, which runs the workflow `read`.
- Follow `PUBLISHING.md` to publish.

## What the design does not do

The design makes the tools easier to change and to measure. It does not make the reader judge what a text must say. A text can pass each reader and still say the wrong thing. That judgment stays with a person, and the bench measures only the stumbles that it has fixtures for.
