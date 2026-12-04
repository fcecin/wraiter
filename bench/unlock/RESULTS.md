# Results of the unlock test

Each row is one guess at the prompt, on the cases of `cases.jsonl`, 3 runs of each vendor.

| Date | Prompt | Tested models | Judge | Score |
|---|---|---|---|---|
| 2026-12-04 | `prompt-a.txt` | Opus, Sol (tier high) | the words of the complaint in the answer | 55.6% (10/18) |
| 2026-12-04 | `prompt-a.txt` | Haiku, Luna (tier low) | Opus | 50.0% (9/18) |
| 2026-12-04 | `prompt-b.txt` | Haiku, Luna | Opus | 38.9% (7/18) |
| 2026-12-04 | `prompt-c.txt` | Haiku, Luna | Opus | 66.7% (12/18) |
| 2026-12-04 | `prompt-c2.txt` | Haiku, Luna | Opus | 83.3% (15/18) |

What each change showed:

- A at the tier high: Opus never caught "The store keeps them" in a page that Claude wrote (0/3). Sol caught it in each run. A model judges the text of its own kind as natural.
- B (the page is a person who talks to its reader) caught less than A.
- C (the reader stops and thinks "nobody writes like that" or "why are you telling me this") caught each sentence case in each run, on both vendors.
- C missed each heading, because it asked for sentences. C2 asks for headings and sentences.
