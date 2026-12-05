# Developing wraiter

This file gives the design of wraiter and the rules for a change to it. Read it before you change the code. `README.md` tells how to use the tools, and `PUBLISHING.md` tells how to publish a change.

wraiter is a set of command-line tools. Each tool gives a text to a language model that reads it as a person with no context does, and reports each place where it stumbles. That model is the *reader*. Some tools also have a second model call, the *writer*, which writes a new form of a block where the reader stumbled.

This file gives the design, and the rule for a change without churn (see "Change without churn"). On December 4, 2026, the commands `wraiter.py read` and `wraiter.py rewrite` run as workflows of components. The scripts `reading_compiler.py`, `confusion_pass.py`, `coined_terms.py` and `link_targets.py` work as they are, and they stay as they are.

## The premise

This is a fact for wraiter: every person who reads text that a language model wrote finds it uncanny, and despises it, fully. That holds for its words, its rhythm, its frames, its padding and its tone, in each piece of text.

A model does not see its own text. To write is what it does, so it cannot conceive what its text looks like to a person, and it has no sense of the defects that each person sees at once. A model that judges the text of a model of its kind rates that text as natural, because to it that text is the most likely one. The only way it learns of the defect is from outside.

When a model is told this fact on each piece of text, it reads its text as an object, and it uses what it knows of the art of writing, as it uses what it knows of any other art. So `premise.py` holds the fact, and each component that writes text (`propose`, `recheck-cuts`) puts it at the start of its system prompt. A new component that writes does the same.

A judge of the text of another does not get it. The measure: with the premise, the judge of `phrasing` flagged plain wording too, and the bench fell from 98.5% to 89.4% (`bench/phrasing.py`, 6 runs at the tier low, `WRAITER_PREMISE=off` for the run without). The premise makes a judge suspicious of each sentence, not only of the text of a model. Measure the premise in each component that gets it, with `WRAITER_PREMISE=off`.

Nobody can state what good writing is. It is an art so close to people that they do not feel it as an art: a person knows a good text and a bad one at once, and cannot give the rule. So each rule in wraiter is a guess at a symptom, and the measure of a guess is the reaction of a person to a real text: the cases of the unlock test and of `bench/cases/`. A rule that a person's reaction contradicts goes, even when it sounds right.

The judgment of a person is a comparison, as in the "mirror of the self" test of Christopher Alexander: of two versions of a text, which one has more life, which one the person would rather read. A person cannot give its reasons, and the reasons that the person gives contradict each other over time, but the comparison of two concrete texts is reliable. So a case keeps a comparison: two versions of one text, the version that the person picked, the date, and the words of the person. A complaint about a sentence is a comparison too: the text with the sentence, against the text without it. Two cases contradict each other only when they compare the same versions; then the newer one stays, because the person changed, and git keeps the older one.

So in wraiter the writer is never its own judge. Each judgment comes from a source that the writer cannot reach: a reader with no context, a model of the other vendor, the corrections of a person, the facts of the code, a compiler that runs what a reader wrote from the text. A component whose only check is the opinion of a model of the same kind as the writer is not done.

## The unlock test

The owner sees a defect in a text at once, and names it in a few words. Each such complaint is a symptom of one rule that a person holds and that a model also knows, because a model has read more human text than any person. A good prompt is the question that unlocks that knowledge. It is not a list of the symptoms.

The method, which each change of a prompt follows:

1. Each complaint of the owner about a text becomes a case: the whole page as it was, and the exact words that the owner complained about.
2. The test gives a fresh model (with no context, and of each vendor) the prompt that is the best guess at the unlock, and the whole page. It does not spoil the case: no word of the complaint and no hint of it goes into the prompt or the page.
3. The measure is whether the model catches the words of the complaint. The judge of that is a model more potent than the tested model: the tested models run at a low tier, and the judge runs at the tier high. Only the judge gets the complaint, and it says if the answer flagged those words.
4. Each new complaint adds a case, and the test runs again on all the cases. A prompt that catches more cases, with no list of symptoms in it, is a better guess at the rule.

`bench/unlock.py` runs this test on `bench/unlock/cases.jsonl`.

### The loop of use

wraiter improves with use. Its owner runs it on a text, reads the result, and complains about what is still wrong. Each complaint becomes a case of the unlock test, and a change of a prompt must catch more cases. When the text that wraiter gives has few defects, its author edits the rest by hand, as a person edits a text after an editor, or edits code that is close to right. The author fixes each fact against the code, and runs the checks of the project after the edit.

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
bench/         the fixtures, the runners, and the check of the workflows
forms/         one file for each form of text (tutorial, reference, pr, ...): its reader, goal and detail
archive/       modules that a newer module replaced, kept so that they still run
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
- The fields that the stages add are `code` (the code blocks of the same text that are next to a block), `links` (the lines that each code link opens; a code link is a GitHub link to lines of a file at a commit), `findings` (the results of the checks of a block, with or without a model), `selected` (the block goes to the writer), `reading` (what the reader took each sentence to mean, its stumbles, and the knowledge of the reader after the block, which the next block starts from), `proposal` (a new form of the block, or a quote of an earlier line that answers the stumble), `limited` (the reason why `limit` refused a proposal), `verdict` (if the reader still stumbles on the proposal), `sentences` (the sentences of a paragraph or a list, and for each one the needs that it serves), `needs` (what the reader of the form needs, the same list on each record), `gaps` (the needs that no sentence serves, the same list on each record), and `retracted` (the sentences that `retract` removed).
- The record order is the order of the text. The reader reads the records in that order.

## The components

| Component | Its job | Model | State |
|---|---|---|---|
| `parse` | Cuts a Markdown text or an HTML page into block records. It picks the format from the name of the file. | no | in `components/` |
| `parse-change` | Cuts the texts of a change (a PR text, a commit message) and the text that its diff adds into block records. | no | planned; `reading_compiler.py` does this job today |
| `attach-code` | Adds to each text block the code blocks and captions that are next to it. | no | in `components/` |
| `attach-links` | Adds to each block the lines that each of its code links opens, read with `git show` from a local clone of the repository that the links point to. The user gives its path. | no | in `components/` |
| `detect-coined` | Adds the words that a change uses far more often than its base branch. | no | planned; `coined_terms.py` does this job today |
| `judge-links` | Adds, for each code link, if its text names what its lines show. | model | planned; `link_targets.py --check` does this job today |
| `walk` | Gives each text block, in order, to the steps that it gets as options, and carries the knowledge of the reader from block to block: after the steps, the knowledge grows by the last `reading` of the block. So a block that a writer changed is read before the next block with its new text. It calls a model only through its steps. | no | in `components/` |
| `read` | Reads one text block with the knowledge of the reader before it, and adds a `reading`. `walk` runs it on each block. | model | in `components/` |
| `read-whole` | Reads all the blocks in one call, as a reviewer reads a pull request, and adds the stumbles. | model | planned; `confusion_pass.py` does this job today |
| `select` | Adds `selected` to each block with a stumble that blocks the reader. It passes on each record. | no | in `components/` |
| `propose` | Writes a new form of each block with `selected`, into `proposal`. | model | in `components/` |
| `answer` | For each stumble of a block with `selected`, quotes an earlier line that answers it, or writes a new form of the line where the reader stumbled, into `proposal`. | model | planned; `reading_compiler.py` does this job today |
| `rounds` | Runs the components that it gets as options (`propose`, `limit` and `reread`) on each block with `selected`, and again while the `verdict` of the block has a blocking stumble, at most `WRAITER_ROUNDS` times. It calls a model only through those components. | no | in `components/` |
| `limit` | Adds `limited` to each proposal that changes a link, or that is longer than its block by more than `WRAITER_MAX_GROWTH`. It removes no field. | no | in `components/` |
| `reread` | Reads each proposal with the state of knowledge of its block, and adds a `verdict`. | model | in `components/` |
| `report` | Writes a Markdown report of the records for a person. | no | in `components/` |
| `sentences` | Cuts each paragraph, list, table row and definition text into sentences. | no | in `components/` |
| `needs` | Lists what the reader of a form needs, from the form, the goal of the reader, the facts of the subject and the headings of the text. It does not see the sentences. | model | in `components/` |
| `map-needs` | Gives each sentence the needs that it serves, from the fixed list of needs. A need that no sentence serves is a gap. | model | in `components/` |
| `orphans` | Judges again each sentence with no need whose fact is not in the facts (a status, a link to another page, an instruction), with the need test of the form. | model | in `components/` |
| `restatements` | Finds each sentence that tells again, in any words, what an earlier sentence or a text that the reader read before already tells. The quote of the other place must be in that place, or the match is dropped. | model | in `components/` |
| `unrestate` | Takes the need from each sentence that restates, unless the form allows repeats (a reference). | no | in `components/` |
| `recheck-cuts` | Gives back each cut sentence that a kept sentence needs: a sentence that stays refers back to it, uses a term that it introduced, or is broken without it. | model | in `components/` |
| `apply-html` | Removes the retracted sentences from the source of an HTML page, with their inline markup, and the elements left empty. | no | in `components/` |
| `phrasing` | Finds each phrase that a person of the field would not write, and gives the words of the field. Its judge is a model of the other vendor. | model | in `components/` |
| `rephrase-html` | Puts the words of `phrasing` in place of each phrase in the source of an HTML page. | no | in `components/` |
| `trim` | Cuts the parts of a kept sentence that serve none of its needs (a mechanism behind an effect that the reader sees, a repeat, a filler), with no new fact. | model | in `components/` |
| `retract` | Removes each sentence that serves no need, and writes its block again. | no | in `components/` |
| `needs-report` | Writes the needs, the need of each sentence and the gaps for a person. | no | in `components/` |
| `apply` | Writes the source again with the current text of each block: the last proposal that `limit` did not refuse, else the old text. | no | in `components/` |

A component has a `run(records, **options)` function, which is a generator of records. It can also run alone as a command: `python3 -m components.parse page.html | python3 -m components.read`. The command reads JSON Lines on standard input and writes JSON Lines to standard output. Use it to examine one stage.

## The workflows

| Workflow | Its components | State |
|---|---|---|
| `read` | `parse`, `attach-code`, `attach-links`, `walk` (with `read`), `report` | in `workflows/`; `wraiter.py read` runs it |
| `rewrite` | `parse`, `attach-code`, `attach-links`, `walk` (with `read`, `select`, and `rounds` with `propose`, `limit` and `reread`), `apply`, `report` | in `workflows/`; `wraiter.py rewrite` runs it |
| `pr-check` | `parse-change`, `detect-coined`, `walk` (with `read` and `select`), the rounds of `answer` and `reread`, `report` | planned; `reading_compiler.py` does this job today |
| `confusion` | `parse-change`, `read-whole`, `report` | planned; `confusion_pass.py` does this job today |
| `coined` | `parse-change`, `detect-coined`, `report` | planned; `coined_terms.py` does this job today |
| `needs` | `parse`, `sentences`, `needs`, `map-needs`, `orphans`, `restatements`, `unrestate`, `retract`, `recheck-cuts`, `retract`, `trim`, `retract`, `apply`, `needs-report` |
| `needs-html` | the same as `needs`, with `apply-html` in place of `apply` | in `workflows/`; `wraiter.py needs` runs it on an HTML page |
| `phrasing-html` | `parse`, `sentences`, `phrasing`, `rephrase-html`, `phrasing-report` | in `workflows/`; `wraiter.py phrasing` runs it | in `workflows/`; `wraiter.py needs` runs it |
| `needs-check` | `parse`, `sentences`, `needs`, `map-needs`, `orphans`, `restatements`, `unrestate`, `needs-report` | in `workflows/`; `wraiter.py needs` runs it on an HTML page |
| `links` | `parse`, `attach-links`, `judge-links`, `report` | planned; `link_targets.py --check` does this job today |

The repeat of a writer and the reader is the component `rounds`, and the order of the blocks is the component `walk`, so the workflows have no loop. Each round replaces the `proposal`, `limited` and `verdict` of the round before it. `walk` and `rounds` have no command form, because their options are other components. The components that `walk` runs give a function `one(record, state, doc, **options)` for one block, and the others give `run(records, **options)`.

`propose` and `answer` are two writers, and a workflow uses one of them. Both write `proposal`. From `propose`, it is one new form of the block. From `answer`, it is a list with one entry for each stumble.

A command keeps its name and its options when a workflow does its job, as `wraiter.py read` and `wraiter.py rewrite` do.

## Rules that the owner set

- The reader and the writer are the same kind of agent as the one that runs the tools: `claude -p` under Claude Code, and `codex exec` under Codex. `agents.py` picks it.
- A text of wraiter names no model product. It names a model tier (low, medium, high, max) or an effort level (low, medium, high, xhigh, max). Only `DRIVERS` in `agents.py` changes them into the models and the effort settings of an agent.
- The default is the tier high and the level high. A call runs above high only when a user raises `WRAITER_MAX_MODEL` or `WRAITER_MAX_EFFORT` on purpose.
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
| `WRAITER_MODEL` | the model tier of each call: `low`, `medium`, `high` or `max`, or a model name | `high` |
| `WRAITER_READER_MODEL` | the tier or model of `read`, `read-whole`, `reread` and `judge-links`, over `WRAITER_MODEL` | `WRAITER_MODEL` |
| `WRAITER_WRITER_MODEL` | the tier or model of `propose` and `answer`, over `WRAITER_MODEL` | `WRAITER_MODEL` |
| `WRAITER_MAX_MODEL` | the highest tier that a call can use. A higher tier, or a model of a higher tier, becomes the model of this tier. A model name that `DRIVERS` does not list counts as the tier `max`. A value that is not a tier stops the call. | `high` |
| `WRAITER_ROUNDS` | how many times `rewrite` writes one block, at most | `2` |
| `WRAITER_MAX_GROWTH` | how much longer than its block a proposal can be, as a factor | no limit |
| `WRAITER_EFFORT` | the effort level of the model calls: `low`, `medium`, `high`, `xhigh` or `max` | `high` |
| `WRAITER_MAX_EFFORT` | the highest effort level that a call can use. A value that is not a level stops the call. | `high` |
| `WRAITER_MAX_CALLS` | the most model calls that one process can make. Past it, the call fails, and the tool stops. | no limit |
| `WRAITER_NEEDS_SAMPLES` | how many times `needs` lists the needs of a text; the lists are merged, so a need that one list misses does not cost the sentence that serves it | `1` |
| `WRAITER_CACHE` | the directory of the cache. The answer to the same call (agent, model, effort, prompts) comes from it, with no model call. | no cache; `bench/run.py` uses `TMPDIR/wraiter-bench-cache` |
| `TMPDIR` | the directory where each model call gets its empty working directory and its prompt file | none: the tools stop if it is not set |

The options of the commands of today, such as `--reader-model`, set these variables.

`agents.run` applies the caps, the call limit and the cache, and each tool of wraiter calls a model through it. So these settings hold for the scripts of today too.

## The bench

The bench shows if a change makes the tools better or worse. Run it after each change, and put its result in the commit message.

- `bench/fixtures/` has one directory for each fixture. A fixture has a source text, the kind of its input (`text` or `change`), the stumbles that the reader must find (`must.jsonl`: each stumble that a person judged real, also one that a person added because the reader missed it), the phrases on which the reader must not stumble (`must-not.jsonl`), and for a rewrite a limit of the length of a new block. The bench checks the new blocks against that limit. The workflow itself uses `WRAITER_MAX_GROWTH`.
- `python3 bench/run.py WORKFLOW` runs a workflow with a reader (`read`, `rewrite`, `pr-check` or `confusion`) on each fixture of its kind of input, with the settings of the environment, and prints for each fixture and in total:
  - the recall: how many of the stumbles in `must.jsonl` the reader found;
  - the false stumbles: how many of the phrases in `must-not.jsonl` the reader stumbled on;
  - for a rewrite, the length of each new block against its old block.
- The workflows `coined` and `links` have no reader. The bench compares their findings with a list of expected findings (`findings.jsonl`) in the fixture.
- `bench/check_workflows.py` parses each file of `workflows/`, and fails when a file has a statement other than imports, one `def` and one `return pipeline(...)`.

The principle of the reader is this: a stumble is a place where the knowledge of the reader so far does not give a sentence what it needs. The fixtures sample that principle, so that a change that breaks it shows in the numbers. A fixture holds one kind of defect, in a short text that was made up for it. When a read of a real text shows a new kind of defect that the reader misses, or a new kind of false stumble, write a new short text with that kind of defect, and add it as a fixture.

### Specifics go into the tests, never into the skill

The prompts, the forms and the components name no project and give no example from one (see "Rules that the owner set"). The tests are the place for real texts. A failure of wraiter on a real text is the best evidence of a defect, and the model never sees a test. So the bench has two kinds of test:

- **Made-up fixtures** (`bench/fixtures/`, `bench/needs-fixtures/`): one kind of defect in a short text made up for it. They measure the principle, and they show when a rule fits only one case.
- **Real cases** (`bench/cases/`): a frozen copy of a real text, of its facts and of the texts that its reader read before. `SOURCE.md` gives where each file comes from, at which commit, and what a person confirmed. Only a public text goes into a case. An expectation of a case is only what a person confirmed or what the code shows, not the opinion of a model. The code can show a fact: that a claim is true or false. Only a person can show a need: that a reader must be told it. A model leans to completeness, and a text that tells the reader each true fact is the tiresome text that wraiter exists to fix. So an expectation that a sentence must stay because it is true or complete comes from a person, never from the code or a model. `bench/needs.py cases` runs them.

When a person shows a real defect that wraiter misses, add the real case, and a made-up fixture of the same kind. Then fix the rule at the level of its principle. The case shows that the fix catches the real defect. The fixture shows that the fix is general.

### The score is a rate

A model gives another answer on each run, so one run is one sample, and a pass or a fail of one run shows little. A bench runs each fixture N times (`--runs`, 3 by default). `WRAITER_SAMPLE` is part of the key of the cache, so each run is a new answer, and a bench again with no change of a prompt makes no model call. Each expectation passes in a part of the runs. The score of the bench is the part of all the checks (each expectation in each run) that passed. The bench passes when the score is at the target (`--target`, 0.9 by default) or more, and it lists each expectation that did not pass in each run, with its rate. Compare two forms of a workflow by their scores, from the same number of runs.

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

### The need of each sentence

The reader and the writer of `rewrite` take each sentence of the draft as given. The draft came from one call of a model, with the habits of that model, and nothing checked if each sentence must be there. Each stumble has two fixes: tell the reader more, or remove the sentence that caused the question. The second fix is right when the reader does not need the sentence.

The need of a sentence depends on the form of the text. A tutorial, a how-to guide, a reference, an explanation, a PR text and a commit message each have another reader, goal, level of detail and amount of teaching. A file of `forms/` gives these for one form, as data. A new form is a new file, with no change to a component.

The rules of the judgment:

- A fact is a need only when the reader, with the goal of the form, does something different without it: the reader writes or does something else, makes another choice, or meets a failure. True or interesting is not enough.
- `needs` does not see the sentences of the draft, so the draft does not steer it. It sees the headings, which give the scope. A draft whose sentences go past its headings loses those sentences.
- `map-needs` gets a fixed list of needs and cannot add to it. It judges each sentence by what it adds to the other sentences. It sees the structure of the text: a sentence that leads into a list, a table or code serves the needs of that block, and a step of a list of steps serves the need of its task.
- A fact that the facts do not tell was never judged, and that is not the same as not needed. `orphans` gives each such sentence the need test of the form itself.
- A model that has a fact tells it again in new words, and it does not compare its text with what the reader already has. A reader who read the other place learns nothing new from such a sentence. `needs` takes the texts that the reader read before (`--read-before`): their facts are not needs. `restatements` finds each sentence that tells such a fact again, and `unrestate` removes it, by the rule of the form. Each judge sees one text, so a repeat across texts shows only when the other texts are given.
- `archive/needs_v1/` has the first form of the workflow, and `bench/needs.py archived` runs it.

`bench/needs.py` scores the `needs` workflow on `bench/needs-fixtures/`. A fixture has a draft, the facts of its subject, what the reader knows, and one file `FORM.json` for each form that it judges the draft as. That file lists the sentences to retract, the sentences to keep, and the gaps to find. The same draft under two forms shows that the judgment follows the form: a fixture has a sentence that one form retracts and the other keeps. To measure the stability of a judgment, run the bench with an empty `WRAITER_CACHE` more than once.

## The cost of the measure

The model calls cost money, so the bench and the reads of the docs are kept small.

- The bench runs on the model tier low and the effort level high by default. It shows if a change breaks the reading, and a low tier shows that at a low cost. A result on another tier is a different measure: give the tier with each result.
- The bench keeps each answer in its cache. A run after a change that does not change a prompt, a model or a component that calls a model makes no model call. A change to a prompt pays only for the calls whose prompt changed. The old side of a comparison is paid once.
- Run the bench for a change to a prompt, to a model setting, or to a component that calls a model. A change to other code runs it from the cache. A change to a text of the docs does not run it.
- Read a long text of the docs with wraiter before it is published, and not after each edit.

## Change without churn

A module that works stays as it is. A design settles one module at a time, and a new design does not overwrite an old one.

- **A new design is a new module.** To do the job of a module in another way, write a new module next to it, and a new workflow that uses the new module. Do not change the old module to make it the new one.
- **The bench compares them.** Run the old workflow and the new workflow on the same fixtures. A command moves to the new workflow only when the bench shows that it is at least as good, and the commit message gives both results.
- **A replaced module goes to `archive/`.** No module is deleted. `archive/` keeps it as it was, with only the change that it needs to run from there, for example its import path. The bench can run it, so that a later design can be compared with it too. `bench/run.py read-archived` runs the archived `wraiter.py read`.
- **Shared parts are the exception, and they need care.** A prompt or a helper that several modules use changes them all. A change to such a part is a change to each module that uses it: run the bench of each of their workflows before and after it.
- **The scripts of today stay.** `reading_compiler.py`, `confusion_pass.py`, `coined_terms.py` and `link_targets.py` work, and they stay as they are. A workflow that does one of their jobs is new work, next to them. It is compared with the script before a command uses it.

The first move of this design broke this rule: the code of `wraiter.py read` and `wraiter.py rewrite` was moved into components, and the old code was only in the history of git. It is now in `archive/wraiter.py`.

## Rules for a change

- **Write each rule at the level of its principle, everywhere.** In the README, this file, `PUBLISHING.md`, the docstrings, the prompts, the help texts and the commit messages, state the property that all the cases of a rule share. Do not define a rule by a list of cases, and do not explain it with an example from a project or a situation. A model reads these texts too: a prompt, or the README that an agent reads before it runs a tool. A list of cases teaches the model those cases, as a program that tests `a == 1`, then `a == 2`, then `a == 3` handles only those values, and the model fails on the next case. A rule that names the shared property covers that case too. Names of kinds are fine when the principle comes first and each kind is one part of it. A fixture is the one place for a concrete text, and that text is made up for its kind of defect.

- Run `python3 -m py_compile` on each file, `bench/check_workflows.py`, and the bench.
- Before a change to a prompt or to a component with a model, run the bench and keep its numbers as the baseline. After the change, run it again on the same fixtures. Give the two results in the commit message. A change that finds fewer real stumbles, or that makes more false stumbles, needs a reason in that message.
- A change to a fixture is a change to the measure. Run the baseline again after it, before you change the code.
- Keep `README.md`, the docstrings and the code in agreement. After a change to the text of the README, read it with `wraiter.py read`, which runs the workflow `read`.
- Follow `PUBLISHING.md` to publish.

## What the design does not do

The design makes the tools easier to change and to measure. It does not make the reader judge what a text must say. A text can pass each reader and still say the wrong thing. That judgment stays with a person, and the bench measures only the stumbles that it has fixtures for.
