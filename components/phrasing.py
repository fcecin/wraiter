"""phrasing: finds the phrases that a person who works in the field would not write.

A model rates the wording of a model as natural, because to it that wording is the most
likely one. The judge does not get the premise of premise.py: with it, the judge flagged
plain wording too (bench/phrasing.py, 6 runs at the tier low: 89.4% with it, 98.5% without). So the judge is, by default, a model of the other vendor than the one that runs
the tool (WRAITER_PHRASING_AGENT sets another). It gets the form of the text, its headings
and its sentences. For each phrase that a person of the field, who writes this form, would
not write, it gives the words that such a person writes. A replacement with more words than
its phrase is dropped: the plain name of a thing is short, and a longer replacement brings
jargon in place of plain words. It adds `phrasing`
[{"phrase", "plain", "why"}] to each heading record and to each sentence.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from components.needs import form  # noqa: E402
from pipe import ask, setting  # noqa: E402

SYSTEM = ("You edit technical text that a language model wrote. You know the field of the text and how its "
          "practitioners write. You have no tools.")

TASK = """The form of the text: {name}. Its reader: {reader}. The reader knows {knows}.

===== the headings and the sentences of the text, in order =====
{units}

Find each phrase that a person who works in this field, and who writes this form of text, would not write.

Such a phrase puts a frame over the content instead of naming it: a figure of speech for a plain thing, an abstract noun where the field has a plain name, a name made up for a step or a part, a dramatic or a promotional turn, or words that the reader must turn into the plain words of the subject to understand them. A heading must name its content in the words of the field.

Plain words are not such a phrase. A phrase in everyday words that such a person would accept stays, even when that person might choose other words: do not put terms of the trade, longer words or a more formal turn in place of plain words. Do not report a phrase only to change its style, its grammar or its length.

For each such phrase, give the words that such a person would write, from the vocabulary of the subject. They are as short as the phrase or shorter: the plain name of a thing is short. Keep the meaning, and keep each name of the code and each term of the field. Copy each phrase exactly as the text has it.

Answer with one JSON object and nothing else:
{{"phrases": [{{"id": "H1", "phrase": "...", "plain": "...", "why": "..."}}]}}
"""


def run(records, form_name, knows):
    records = list(records)
    profile = form(form_name)
    units, by_id = [], {}
    for r in records:
        if r["kind"] in ("title", "heading"):
            hid = f"H{len([u for u in by_id if u.startswith('H')]) + 1}"
            by_id[hid] = r
            units.append(f"{hid} (heading): {r.get('current', r['text']).lstrip('# ')}")
        for s in r.get("sentences", []):
            by_id[s["id"]] = s
            units.append(f"{s['id']}: {s['text']}")
    answer = ask(SYSTEM, TASK.format(name=profile["name"], reader=profile["reader"], knows=knows,
                                     units="\n".join(units)), "phrasing",
                 agent=setting("WRAITER_PHRASING_AGENT", "other"))
    n = 0
    for m in answer.get("phrases", []):
        unit = by_id.get(m.get("id"))
        text = unit.get("text", "") if unit else ""
        if unit is None or not m.get("phrase") or m["phrase"] not in text or not m.get("plain"):
            continue
        if len(m["plain"].split()) > len(m["phrase"].split()):
            continue  # a frame names a plain thing, and the plain name is not longer
        unit.setdefault("phrasing", []).append({k: m.get(k, "") for k in ("phrase", "plain", "why")})
        n += 1
    print(f"phrasing: {n} phrases", file=sys.stderr, flush=True)
    yield from records
