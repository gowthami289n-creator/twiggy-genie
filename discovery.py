"""Catalogue vocabulary and fallback suggestions. Never use restaurant descriptions."""

import re
from commerce import D, R, allowed, eta, quote


def base(d):
    return d["name"].split(" (")[0]


vocabulary = {w for d in D.values() for w in base(d).lower().split()} - {
    "veg",
    "egg",
    "healthy",
    "peanut",
}
vocabulary.update({"pulao", "sweet"})
vocabulary.update(
    "cake pastry cheesecake cupcake icecream pudding sandwich pizza burger pasta momos shawarma sushi roti naan soup wrap coffee tea".split()
)


def normalize(t):
    for pattern, replacement in [
        (r"\b(?:dosai|dhosas?|dosha)\b", "dosa"),
        (r"\b(?:idlis?|iddli|idly)\b", "idli"),
        (r"\b(?:panir|panneer|paneeer)\b", "paneer"),
        (r"\b(?:noodles?|noodls|nudles)\b", "noodles"),
        (r"\b(?:rice with sambhar|rice with sambar|sambar with rice)\b", "rice sambar"),
    ]:
        t = re.sub(pattern, replacement, t)
    t = re.sub(
        r"\b(?:potato[- ]filled|potato stuffed|stuffed potato) (?:indian |south indian )?crepes?\b",
        "masala dosa",
        t,
    )
    t = re.sub(r"\b(?:cottage cheese|indian cheese)\b", "paneer", t)
    t = re.sub(r"\b(?:curd|yoghurt|yogurt) rice\b", "curd rice", t)
    t = re.sub(r"\bsteamed rice cakes?\b", "idli", t)
    t = re.sub(
        r"\b(soup|pizza|burger|taco|burrito|wrap|sandwich|coffee|pasta|ice cream)(?:es|s)\b",
        r"\1",
        t,
    )
    t = re.sub(r"\btaco\b", "tacos", t)
    t = re.sub(r"\b(?:bangalore|bengaluru) style\b", "", t)
    t = re.sub(r"\b(?:chiken|chikn|chkn)\b", "chicken", t)
    # Resolve common menu wording before scoring partial matches.
    t = re.sub(
        r"\b(?:chicken butter(?: masala)?|butter chicken masala|murgh makhani)\b",
        "butter chicken",
        t,
    )
    t = re.sub(r"\bmasala\s*d[ao]sas?\b", "masala dosa", t)
    t = re.sub(r"\bidl(?:y|ies)\b", "idli", t)
    for pattern, word in [
        (r"\bsamb(?:h)?a+r(?:u)?\b", "sambar"),
        (r"\b(?:choc|choco)\b", "chocolate"),
        (r"\b(?:cakes|pastries|brownies|desserts|sweets|dosas|idlis)\b", None),
        (r"\bice cream\b", "icecream"),
        (r"\b(?:anna|chawal|saadam|sadham)\b", "rice"),
    ]:
        t = re.sub(
            pattern,
            word or (lambda m: "pastry" if m[0] == "pastries" else m[0][:-1]),
            t,
        )

    t = re.sub(
        r"\b(?:biriyani|briyani|biryani|biriani|biryaani|biryanii)s?\b", "biryani", t
    )
    t = re.sub(r"\b(?:sambar|sambhar)rice\b", "sambar rice", t)
    t = re.sub(r"\b(?:chocolate|choco)cake\b", "chocolate cake", t)
    return re.sub(r"\b(sandwich)es\b", r"\1", t)


# Only correct an unambiguous single edit to a long menu word. Never correct
# diet, allergy or checkout vocabulary. Corrections produce suggestions only.
SPELLINGS = sorted(
    {w for w in vocabulary if len(w) >= 5} - {"peanut", "sweet", "healthy"}
)


def correct_food(t):
    from difflib import SequenceMatcher

    def replace(match):
        word = match[0]
        if word in vocabulary or word in {
            "butter",
            "better",
            "water",
            "bread",
            "cream",
            "fruit",
            "dairy",
            "gluten",
            "shellfish",
            "peanut",
            "peanuts",
            "almond",
            "cashew",
            "allergy",
            "vegan",
            "vegetarian",
            "nonveg",
            "chilli",
            "chilly",
            "order",
            "clear",
            "cancel",
            "confirm",
            "remove",
            "other",
            "lower",
            "under",
            "cheaper",
        }:
            return word
        matches = []
        for target in SPELLINGS:
            if target[0] != word[0] or abs(len(word) - len(target)) > 1:
                continue
            if len(word) == len(target):
                diff = [i for i, c in enumerate(word) if c != target[i]]
                if len(diff) == 1 or (
                    len(diff) == 2
                    and diff[1] == diff[0] + 1
                    and word[diff[0] : diff[1] + 1][::-1]
                    == target[diff[0] : diff[1] + 1]
                ):
                    matches.append(target)
            elif sum(
                b.size
                for b in SequenceMatcher(None, word, target).get_matching_blocks()
            ) == min(len(word), len(target)):
                matches.append(target)
        return matches[0] if len(matches) == 1 else word

    return re.sub(r"\b[a-z]{5,}\b", replace, t)


def tokens(d):
    return base(d).lower().replace("ice cream", "icecream").split()


def terms(t):
    return [w for w in dict.fromkeys(re.findall(r"[a-z]+", t)) if w in vocabulary]


def alternatives(s, words, n, minutes, t):
    p = s["constraints"]
    label = " ".join(words)
    matching = [d for d in D.values() if all(w in tokens(d) for w in words)]
    local = [d for d in matching if R[d["restaurant_id"]]["city"] == p["city"]]
    opened = [d for d in local if R[d["restaurant_id"]]["is_open"]]
    compatible = [
        d for d in opened if not p.get("meat_only") or d["veg_type"] == "nonveg"
    ]
    eligible = [d for d in compatible if allowed(d, p)]
    reasons = []
    if (
        set(words) & {"chicken", "mutton", "prawn", "fish", "crab"}
        and p["diet"] != "nonveg"
    ):
        reasons.append(f"Your {p['diet']} diet excludes meat and seafood.")
    menu = "competition sample"
    if not matching:
        reasons.append(f"I couldn't find “{label}” in the catalogue.")
    elif not local:
        reasons.append(
            f"The {menu} menu for {p['city']} doesn’t include {label}. This app doesn’t check live restaurant listings."
        )
    elif not opened:
        reasons.append(f"The restaurants serving {label} are closed.")
    elif not compatible:
        reasons.append(
            f"{label.title()} has no non-veg listing in the {p['city']} sample menu."
        )
    elif not eligible:
        if not reasons:
            conflicts = sorted(
                set(p["allergens"]).intersection(
                    a for d in compatible for a in d["allergens"]
                )
            )
            if conflicts:
                reasons.append(
                    f"No eligible {label} remains. Matching listings flag {', '.join(conflicts)} among your exclusions."
                )
            else:
                reasons.append(f"No {label} matches your {p['diet']} diet.")
    elif min(d["price"] for d in eligible) * n > p["budget"]:
        reasons.append(
            f"The lowest total for {n} × {label} is ₹{min(d['price'] for d in eligible) * n}, above your ₹{p['budget']} limit."
        )
    else:
        affordable = [d for d in eligible if d["price"] * n <= p["budget"]]
        fastest = min(eta(R[d["restaurant_id"]], d, p) for d in affordable)
        if minutes and fastest > int(minutes[1]):
            reasons.append(
                f"The fastest eligible {label} takes {fastest} minutes. Your limit is {minutes[1]} min."
            )
        else:
            reasons.append(f"No {label} matches all your filters.")
    if n > 1:
        reasons.append(f"I checked {n} portions.")
        if p["budget"] < 2000:
            reasons.append(
                f"Your ₹{p['budget']} limit allows ₹{p['budget'] / n:g} per portion on average."
            )
        if n * min(d["price"] for d in D.values()) > p["budget"]:
            reasons.append(
                "Even the cheapest listing exceeds this per-person amount. Would you like fewer portions? Orders above ₹2,000 require a second confirmation."
            )
        elif "biryani" in words:
            reasons.append(
                "Would another rice dish for the same number of people work?"
            )
    return suggest(s, words, n, minutes, t, reasons)


SWEETS = {
    "Chocolate Brownie",
    "Fruit Custard",
    "Gulab Jamun",
    "Rasmalai",
    "Peanut Chikki",
}
BAKERY = {
    "cake",
    "pastry",
    "cheesecake",
    "cupcake",
    "icecream",
    "pudding",
    "brownie",
    "chocolate",
}
RICE = {
    "Jeera Rice",
    "Lemon Rice",
    "Egg Fried Rice",
    "Schezwan Fried Rice",
    "Millet Khichdi",
}
GROUPS = [
    (BAKERY | {"dessert", "sweet", "jamun", "rasmalai", "custard", "chikki"}, SWEETS),
    ({"biryani", "rice", "pulao", "khichdi"}, RICE),
    (
        {"sandwich", "burger", "wrap", "roll"},
        {"Dabeli", "Vada Pav", "Pav Bhaji", "Chicken Kathi Roll", "Aloo Paratha"},
    ),
    (
        {"idli", "sambar", "dosa", "upma", "vada", "breakfast"},
        {"Idli Sambar", "Masala Dosa", "Mysore Masala Dosa", "Medu Vada", "Rava Upma"},
    ),
    (
        {"noodles", "pasta", "momos", "manchurian"},
        {"Veg Hakka Noodles", "Veg Manchurian", "Schezwan Fried Rice", "Chilli Paneer"},
    ),
    (
        {"roti", "naan", "paratha", "bhature"},
        {"Aloo Paratha", "Chole Bhature", "Pav Bhaji"},
    ),
]


def card(s, items, n):
    q = quote(s, {d["id"]: n for d in items})
    return dict(
        id=items[0]["id"],
        ids=[d["id"] for d in items],
        quantity=n,
        name=" + ".join(d["name"] for d in items),
        total=q["total"],
        restaurant=q["items"][0]["restaurant"],
        diet=" / ".join(dict.fromkeys(d["veg_type"] for d in items)),
        allergens=sorted({a for d in items for a in d["allergens"]}),
        eta=q["eta"],
        rating=min(d["rating"] for d in items),
    )


def unavailable(s, message):
    s.pop("options", None)
    s.pop("remaining", None)
    s["pending"] = None
    return dict(
        kind="refuse",
        message=message + " Your cart hasn’t changed.",
        options=[],
        more=False,
        browse=True,
    )


def show(s, options, message, kind="suggest"):
    s["options"] = options[:3]
    s["remaining"] = options[3:]
    if not options:
        message += " No choices fit your current filters. Which preference would you like to change?"
    return dict(kind=kind, message=message, options=options[:3], more=bool(options[3:]))


def suggest(s, words, n, minutes, t, reasons=None, source=None, browse=False):
    p = s["constraints"]
    keys = set(words)
    combo = {"sambar", "rice"} <= keys
    dessert = bool(
        keys & (BAKERY | {"sweet", "dessert", "jamun", "custard", "rasmalai", "chikki"})
    )
    related = set().union(*(names for group, names in GROUPS if keys & group))
    if combo:
        related = RICE | {"Idli Sambar"}
    choices = {}
    pairs = {}
    for d in D.values() if source is None else source:
        r = R[d["restaurant_id"]]
        name = base(d)
        if r["city"] != p["city"] or not r["is_open"]:
            continue
        if not allowed(d, p) or not allowed(d, s["profile"]):
            continue
        if p.get("meat_only") and d["veg_type"] != "nonveg":
            continue
        if minutes and eta(r, d, p) > int(minutes[1]):
            continue
        if (
            "spicy" in t
            and d["spice_level"] < 4
            or "mild" in t
            and d["spice_level"] > 2
        ):
            continue
        if combo and name in ("Idli Sambar", "Lemon Rice"):
            pair = pairs.setdefault(r["id"], {})
            if name not in pair or pair[name]["price"] > d["price"]:
                pair[name] = d
        if d["price"] * n > p["budget"]:
            continue
        if (
            not browse
            and source is None
            and (name in SWEETS or r["cuisine"] == "Desserts") != dessert
        ):
            continue
        overlap = len(keys.intersection(name.lower().split()))
        if (
            reasons
            and "biryani" in keys
            and name not in related
            and "Biryani" not in name
            and not (
                p.get("meat_only") and "chicken" in keys and "chicken" in tokens(d)
            )
        ):
            continue
        if (
            reasons
            and keys & {"naan", "roti", "chapati", "paratha"}
            and name not in related
        ):
            continue
        if reasons and name not in related and not overlap:
            continue
        if combo and name not in related:
            continue
        rank = (
            0
            if combo
            and name == "Idli Sambar"
            or dessert
            and name == "Chocolate Brownie"
            and keys & BAKERY
            else 1,
            -overlap,
            -d["rating"],
            d["price"],
            eta(r, d, p),
        )
        if name not in choices or rank < choices[name][0]:
            choices[name] = (rank, d)
    options = [card(s, [d], n) for _, d in sorted(choices.values(), key=lambda x: x[0])]
    if combo:
        reasons = [
            "Rice with sambar isn’t listed as a single dish. Sambar comes with idli."
        ]
        bundles = [list(pair.values()) for pair in pairs.values() if len(pair) == 2]
        if bundles:
            best = min(bundles, key=lambda ds: sum(d["price"] for d in ds))
            cost = n * sum(d["price"] for d in best)
            if cost <= p["budget"]:
                options.insert(0, card(s, best, n))
                reasons.append(
                    "The first option combines two separate dishes from one restaurant."
                )
            else:
                reasons.append(
                    f"Lemon Rice plus Idli Sambar costs ₹{cost}, above your ₹{p['budget']} limit. The choices below are individual dishes."
                )
    if reasons:
        if not options:
            return unavailable(s, " ".join(reasons))
        if (
            "cake" in keys
            and p["city"] == "Bengaluru"
            and (
                p["diet"] in ("veg", "jain")
                or set(p["allergens"]) & {"egg", "gluten", "dairy"}
            )
        ):
            reasons.append(
                "The local Chocolate Brownie contains egg, gluten and dairy, so it doesn’t fit your profile."
            )
        if options and not combo:
            reasons.append(
                "You might like these desserts instead."
                if dessert
                else "Here are other dishes you can preview."
            )
        return show(s, options, " ".join(reasons), "refuse")
    return show(
        s,
        options,
        f"{len(options)} distinct dishes match in {p['city']}. Choose one to preview."
        if options
        else "I checked open restaurants in " + p["city"] + ".",
    )
