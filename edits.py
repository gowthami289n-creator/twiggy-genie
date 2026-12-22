"""Resolve edits against existing lines and validate the whole proposed basket first."""

import re
from discovery import base


def targets(items, phrase):
    words = set(re.findall(r"[a-z]+", phrase.lower())) - {
        "the",
        "my",
        "please",
        "to",
        "for",
        "a",
    }
    if not words:
        return []
    return [d for d in items if words <= set(re.findall(r"[a-z]+", base(d).lower()))]


def edit(items, text):
    if not re.match(r"^(?:remove|delete|make|change|set) ", text) or text.startswith(
        ("make it ", "change to ")
    ):
        return None
    proposed = {x["id"]: x["quantity"] for x in items}
    for part in re.split(r"\s+and\s+|,\s*", text):
        removal = re.fullmatch(r"(?:remove|delete) (.+)", part)
        change = re.fullmatch(
            r"(?:(?:make|change|set) )?(.+?) (?:to )?(one|two|three|four|five|\d+)",
            part,
        )
        if not removal and not change:
            return {}
        found = targets(items, (removal or change)[1])
        if len(found) != 1:
            return {}
        key = found[0]["id"]
        if removal:
            proposed[key] = 0
        else:
            q = change[2]
            proposed[key] = (
                int(q)
                if q.isdigit()
                else ("one", "two", "three", "four", "five").index(q) + 1
            )
    return proposed
