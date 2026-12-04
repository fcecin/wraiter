"""premise.py: the fact that each component of wraiter that writes or judges wording gives its model.

A model does not see its own text. It learns of the defect only when it is told, on each
piece of text. So each such component puts PREMISE at the start of its system prompt.

WRAITER_PREMISE=off leaves it out, to measure what it does.
"""
import os

PREMISE = (
    "A fact: every person who reads text that a language model wrote finds it uncanny, and despises it, fully: "
    "its words, its rhythm, its frames, its padding, its tone. You are a language model, and this is true of the "
    "text that you write. You do not see it, because to write is what you do, so you cannot feel how your text "
    "looks to a person. Read each piece of text, yours and the text before you, as an object that a person will "
    "read, and find what makes it the text of a model. "
)
if os.environ.get("WRAITER_PREMISE") == "off":
    PREMISE = ""
