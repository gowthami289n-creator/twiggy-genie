"""Fit a local character TF-IDF nearest-neighbour classifier. No intent answer keys."""

import re, math, json
from collections import Counter
from pathlib import Path
from discovery import GROUPS, base, D
from datetime import datetime, timezone, timedelta

examples = [
    "ice cream|icecream|gelato|kulfi|frozen yogurt|sorbet|sundae|choco bar|black forest|cheesecake|mithai|jalebi|halwa|kheer|falooda|milkshake|donut|waffle|sweet dish|dessert|meetha|tiramisu|mousse|ladoo|barfi|gajar ka halwa",
    "pulao|pulav|biryani|curd rice|bisibele bath|bisi bele bath|pongal|tomato bath|chawal|fried rice|rajma chawal|dal rice|tamarind rice|khichdi",
    "burger|sandwich|frankie|kathi roll|wrap|pizza|shawarma|taco|panini|toast|snack|samosa|pakora|chaat|fries|evening snack",
    "uttapam|appam|poha|breakfast|nashta|idly|dosa|dosai|vada|tiffin|south indian|rava dosa|sambhar",
    "ramen|pasta|spaghetti|momos|noodles|chow mein|chinese|dumplings|wontons|pad thai|macaroni|lasagna",
    "naan|roti|chapati|phulka|parotta|kulcha|paratha|north indian|bhatura|puri|bread|dal roti",
]


def grams(text):
    text = " " + re.sub("[^a-z]+", " ", text.lower()).strip() + " "
    return Counter(text[i : i + n] for n in (2, 3, 4) for i in range(len(text) - n + 1))


def train():
    rows = [(name, k) for k, line in enumerate(examples) for name in line.split("|")]
    for k, (_, names) in enumerate(GROUPS):
        rows.extend(
            (name.lower(), k)
            for name in sorted(names)
            if any(base(d) == name for d in D.values())
        )
    rows = sorted(set(rows))
    df = Counter(g for name, _ in rows for g in grams(name))
    data = {
        "rows": rows,
        "idf": {
            g: round(math.log((1 + len(rows)) / (1 + n)) + 1, 6) for g, n in df.items()
        },
    }
    Path("food_index.json").write_text(json.dumps(data, sort_keys=True))
    print(len(rows), "labelled phrases,", len(df), "features")


if __name__ == "__main__":
    train()
model = json.loads(Path("food_index.json").read_text())


def vector(text):
    v = {g: n * model["idf"].get(g, 6) for g, n in grams(text).items()}
    size = math.sqrt(sum(x * x for x in v.values())) or 1
    return {g: n / size for g, n in v.items()}


index = [(vector(name), k) for name, k in model["rows"]]


def classify(text):
    x = vector(text)
    score, k = max(
        (sum(v * row.get(g, 0) for g, v in x.items()), k) for row, k in index
    )
    return k if score >= 0.42 else None


def meal_period(hour=None):
    if hour is None:
        hour = datetime.now(timezone(timedelta(hours=5, minutes=30))).hour
    if 5 <= hour < 11:
        return "breakfast", 3
    if 11 <= hour < 16:
        return "lunch", 1
    if 16 <= hour < 19:
        return "evening snacks", 2
    return "dinner", 5
