"""Extract restrictions separately from food matching."""

import re
from discovery import tokens
from food_model import classify, meal_period
from discovery import GROUPS, base, card, show, terms, unavailable
from commerce import R, allowed, quote


def translate(t):
    hindi = {
        "मुझे": "mujhe",
        "एक": "ek",
        "दो": "do",
        "तीन": "teen",
        "मसाला": "masala",
        "डोसा": "dosa",
        "दोसा": "dosa",
        "इडली": "idli",
        "सांभर": "sambar",
        "चावल": "rice",
        "बिरयानी": "biryani",
        "चिकन": "chicken",
        "पनीर": "paneer",
        "और": "aur",
        "या": "ya",
        "बिना": "bina",
        "मूंगफली": "peanut",
        "ग्लूटेन": "gluten",
        "शेलफिश": "shellfish",
        "अंडा": "egg",
        "तीखा": "spicy",
        "मीठा": "dessert",
        "चाहिए": "chahiye",
        "दिखाओ": "dikhao",
        "रुपये": "rupees",
        "के": "ke",
        "अंदर": "andar",
        "हाँ": "haan",
        "हां": "haan",
        "आइसक्रीम": "icecream",
        "आइस": "ice",
        "क्रीम": "cream",
        "कुछ": "kuch",
        "अभी": "abhi",
        "बताओ": "batao",
        "शाकाहारी": "veg",
        "प्लेट": "plate",
        "खाना": "food",
    }
    t = " ".join(hindi.get(w, w) for w in t.replace("।", "").split())
    t = re.sub(
        r"\b(?:do|two) (?:plate |plates )?(?=dosa|idli|masala|paneer|biryani|samosa|paratha)",
        "two ",
        t,
    )

    for pattern, word in [
        ("mujhe|mere liye|please|bhai|yaar", ""),
        ("aur", "and"),
        ("ya", "or"),
        ("ek", "one"),
        (
            "do",
            "two"
            if re.search(r"\bdo (?:plate|dosa|idli|samosa|paratha|biryani)", t)
            else "do",
        ),
        ("teen", "three"),
        ("teekha|tikha|teekhi|teekhi si|chatpata", "spicy"),
        ("meetha|mithai", "dessert"),
        ("bina", "without"),
        ("moongfali|mungfali", "peanut"),
        ("doodh", "dairy"),
        ("anda", "egg"),
        ("nahi chahiye", "free"),
        ("dikhao|batao|sujhao", "suggest"),
        ("chahiye|mangwa do|mangao|order karo|kar do|de do|kuch", ""),
        ("haan ji|haan karo", "haan"),
    ]:
        t = re.sub(r"\b(?:" + pattern + r")\b", word, t)
    t = re.sub(
        r"(\d+)\s*(?:rupaye|rupees|rs)?\s*(?:ke andar|se kam|se neeche)", r"under \1", t
    )
    return " ".join(t.split())


aliases = {
    "milk": "dairy",
    "wheat": "gluten",
    "groundnut": "peanut",
    "prawn": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "soya": "soy",
    "tree nut": "tree_nut",
    "tree_nut": "tree_nut",
    "cashew": "tree_nut",
    "almond": "tree_nut",
    "walnut": "tree_nut",
    "nut": "nuts",
    "peanut": "peanut",
    "dairy": "dairy",
    "soy": "soy",
    "gluten": "gluten",
    "shellfish": "shellfish",
    "egg": "egg",
}
token = r"(?:" + "|".join(aliases) + r")s?\b"


def restrictions(t):
    found = set()

    def consume(m):
        for a in re.findall(r"\b" + token, m.group()):
            key = aliases.get(a, aliases.get(a.rstrip("s")))
            found.update(["tree_nut", "peanut"] if key == "nuts" else [key])
        return " "

    prefix = r"\b(?:no|without|avoid|exclude|allerg(?:ic|ies|y)(?:\s+(?:to|of|from|with))?|intolerant to|can't have|free from)\s*[:=-]?\s*(?:any )?"
    seq = (
        token + r"(?:(?:\s*(?:[,/&+]|\band\b|\bor\b)\s*)+(?:no |any )?" + token + r")*"
    )
    t = re.sub(prefix + seq, consume, t)
    t = re.sub(
        r"\b" + seq + r"[- ]+(?:free|allergies|allergy|se allergy hai)\b", consume, t
    )
    return t.strip(" ,"), found


def clean(t):
    t = re.sub(
        r"\b(?:i|am|m|vegetarian|veg|nonveg|jain|spicy|mild|that|arrives|want|would|like|a|an|the|some|something|one|two|three|plates?|order|show|give|get|me|can|you|please|suggest|recommend|recommendation|for|under|below|within|food|in|minutes?|good|nice|with|and|or|of|have|craving|any|to|send|bring|my|only|options|try|today|now|eat|dish|different|another|make|it|is|there|from|budget|more)\b|[^a-z ]",
        " ",
        t,
    )
    return " ".join(t.split())


def alternative_family(t):
    # Prefer the requested food family, even when modifiers such as "rice" match by themselves.
    for pattern, family in [
        (
            r"\b(risotto|paella|jambalaya|pok[eé] bowl|burrito bowl|curd rice|tomato rice)\b",
            1,
        ),
        (r"\b(falafel|quesadillas?|burritos?|gyros?|paninis?|hot dogs?)\b", 2),
        (
            r"\b(ramen|udon|lasagn[ae]|linguine|ravioli|pad thai|spaghetti|fettuccine)\b",
            4,
        ),
        (r"\b(sundaes?|gelato|sorbet|mousse|tiramisu)\b", 0),
    ]:
        if re.search(pattern, t):
            return family
    return None


def plan(s, t, n, mins, call):
    p = s["constraints"]
    timed = bool(
        re.search(
            r"\b(?:right now|time of day|what should i eat|meal for now|suggest for now|abhi|bhook lagi hai)\b",
            t,
        )
    )
    t = t.replace("hot and sour", "hot sour")
    if re.fullmatch(r"(?:jain )?rice curry", t):
        t = "rice and curry"
    parts = [
        x.strip()
        for x in re.split(r"\s+(?:and|or|plus|with)\s+|\s*[,;+&]\s*(?!\d{3}\b)", t)
        if clean(x)
    ]
    if (
        not timed
        and not terms(t)
        and "healthy" in t
        and not any(alternative_family(x) for x in parts)
    ):
        return
    if terms(t) and "icecream" not in terms(t):
        timed = False
    if not parts and not timed:
        return
    multi = len(parts) > 1 and not (set(terms(t)) == {"rice", "sambar"})
    if (
        not multi
        and not timed
        and re.search(r"\b(soup|broth|bisque|chowder|consomme|pho|rasam)\b", t)
    ):
        yield unavailable(
            s,
            "The sample menu has no soup or broth in any city. Changing your budget or allergy settings won’t make it available.",
        )
        return
    if "from " in t:
        return
    if not multi and not timed:
        if (
            terms(t)
            and alternative_family(t) is None
            and not re.search(r"\bicecream\b", t)
        ):
            return
        if re.search(
            r"\b(?:menu|chinese|seafood|lunch|dinner|breakfast|dessert|healthy|from|egg|cheaper|what do you have|available|show all)\b",
            t,
        ):
            return
        if clean(t) in (
            "",
            "anything",
            "surprise",
            "best",
            "meal",
            "light",
            "something",
            "dish",
            "non",
            "non veg",
            "delicious",
            "tasty",
            "hot",
            "fresh",
            "quick",
            "fast",
            "special",
            "recommended",
            "recommendations",
            "show all",
            "something else",
            "else",
        ):
            return
    if len(parts) > 5:
        yield dict(kind="ask", message="Which five dishes should I check first?")
        return
    restaurants = (yield from call("search_restaurants", city=p["city"]))["restaurants"]
    pool = []
    for r in restaurants:
        dishes = (yield from call("get_menu", restaurant_id=r["id"]))["dishes"]
        pool.extend(
            d
            for d in dishes
            if allowed(d, s["profile"])
            and (not p.get("meat_only") or d["veg_type"] == "nonveg")
            and (not mins or d["eta"] <= int(mins[1]))
            and ("spicy" not in t or d["spice_level"] >= 4)
            and ("mild" not in t or d["spice_level"] <= 2)
        )
    groups = []
    notes = []
    amounts = []
    if timed:
        period, k = meal_period()
        t = t.replace("hot and sour", "hot sour")
        parts = [period]
        notes.append(f"Based on India time, here are ideas for {period}.")
    for part in parts:
        q = re.search(r"\b(one|two|three|\d+)\s+(?:plates? of )?[a-z]", part)
        amount = (
            int({"one": 1, "two": 2, "three": 3}.get(q[1], q[1]))
            if q
            and not re.search(r"(?:under|below|within|budget)\s*$", part[: q.start()])
            else (1 if multi else n)
        )
        if not 1 <= amount <= 99:
            raise ValueError("Choose 1–99 portions.")
        amounts.append(amount)
        label = clean(part) or part
        words = terms(part)
        if re.search(r"\begg\b", part):
            words.append("egg")
        exact = [
            d
            for d in pool
            if words
            and all(w in tokens(d) for w in words)
            and d["price"] * amount <= p["budget"]
        ]
        family = alternative_family(part)
        if exact and not timed and family is None:
            groups.append(exact)
            continue
        category = k if timed else (family if family is not None else classify(label))
        if not timed:
            notes.append(
                f"“{label.replace('icecream', 'ice cream')}” has no exact match in the available {p['city']} menu."
            )
        related = [
            d
            for d in pool
            if category is not None
            and base(d) in GROUPS[category][1]
            and d["price"] * amount <= p["budget"]
        ]
        if not related and timed:
            related = [
                d
                for d in pool
                if d["price"] * amount <= p["budget"]
                and R[d["restaurant_id"]]["cuisine"] != "Desserts"
            ]
            notes.append("These are general meal suggestions.")
        if family == 4:
            related = [d for d in related if "noodle" in base(d).lower()]
        groups.append(related)
    if p["allergens"]:
        notes.append("Excluded by menu labels: " + ", ".join(p["allergens"]) + ".")
    if not any(groups):
        yield unavailable(s, " ".join(notes) + " I couldn’t find a close alternative.")
        return
    if multi and " or " not in t and all(groups):
        bundles = []
        lowest_total = None
        for r in restaurants:
            items = []
            cart = {}
            for g, q in zip(groups, amounts):
                choices = [
                    d
                    for d in g
                    if d["restaurant_id"] == r["id"] and d["id"] not in cart
                ]
                if not choices:
                    break
                d = min(choices, key=lambda x: (x["price"], -x["rating"]))
                items.append(d)
                cart[d["id"]] = q
            if len(items) != len(groups):
                continue
            total = sum(d["price"] * q for d, q in zip(items, amounts))
            lowest_total = total if lowest_total is None else min(lowest_total, total)
            if total > p["budget"]:
                continue
            result = quote(s, cart)
            option = card(s, items, 1)
            option.update(
                quantities=cart,
                total=result["total"],
                name=" + ".join(f"{q} × {d['name']}" for d, q in zip(items, amounts)),
            )
            bundles.append(option)
            # Offer a different preparation from the same kitchen when it fits.
            if len(groups) == 2:
                for other in groups[1]:
                    if (
                        other["restaurant_id"] != r["id"]
                        or other["id"] in cart
                        or base(other) == base(items[1])
                    ):
                        continue
                    pair = [items[0], other]
                    counts = {d["id"]: q for d, q in zip(pair, amounts)}
                    if sum(d["price"] * q for d, q in zip(pair, amounts)) > p["budget"]:
                        continue
                    alt = card(s, pair, 1)
                    alt.update(
                        quantities=counts,
                        total=quote(s, counts)["total"],
                        name=" + ".join(
                            f"{q} × {d['name']}" for d, q in zip(pair, amounts)
                        ),
                    )
                    bundles.append(alt)
                    break
        if bundles:
            notes.append("Choose a combination to preview before ordering.")
            yield show(s, sorted(bundles, key=lambda o: o["total"]), " ".join(notes))
            return
        if lowest_total is not None:
            notes.append(
                f"The lowest combined price is ₹{lowest_total}, above your ₹{p['budget']} limit."
            )
        else:
            notes.append("I couldn’t find all those dishes together at one restaurant.")
    if multi:
        notes.append(
            "Choose one dish below. These are separate options, not a combined order."
        )
    elif not timed:
        notes.append("Here are alternatives to preview.")
    options = []
    seen = set()
    for g, q in zip(groups, amounts):
        for d in sorted(g, key=lambda d: (-d["rating"], d["price"])):
            if base(d) not in seen:
                options.append(card(s, [d], q))
                seen.add(base(d))
                break
    for g, q in zip(groups, amounts):
        for d in sorted(g, key=lambda d: (-d["rating"], d["price"])):
            if base(d) not in seen:
                options.append(card(s, [d], q))
                seen.add(base(d))
    yield show(s, options, " ".join(notes))
