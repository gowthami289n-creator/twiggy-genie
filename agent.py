"""Local, deterministic dialogue policy. No intent file or generative model access."""

import re
from language import translate, restrictions, plan, alternative_family
from commerce import run, allergens, R, quote
from discovery import tokens
from discovery import normalize, terms, alternatives, base, show, suggest


def respond(s, text, execute=run):
    t = text.strip().lower().rstrip(".!")

    def call(tool, **args):
        yield dict(
            tool=tool, args={k: v for k, v in args.items() if k != "confirmation_id"}
        )
        return execute(s, tool, **args)

    def answer(kind, message, **extra):
        return dict(kind=kind, message=message, **extra)

    def summary(x):
        if "order_id" in x:
            return answer("order", f"Order {x['status']} · ₹{x['total']}.", order=x)
        label = (
            "Please confirm again for an order above ₹2,000."
            if x["stage"] == 2
            else "Confirm this order?"
        )
        return answer(
            "preview",
            label,
            cart={k: v for k, v in x.items() if k != "confirmation_id"},
        )

    t = normalize(translate(t))
    t, excluded = restrictions(t)
    if excluded:
        s["profile"]["allergens"] = sorted(set(s["profile"]["allergens"]) | excluded)
        s.pop("options", None)
        s.pop("remaining", None)
        s["pending"] = None
        if "constraints" in s:
            s["constraints"]["allergens"] = sorted(
                set(s["constraints"]["allergens"]) | excluded
            )
        from commerce import D as catalogue, allowed

        s["cart"] = {
            k: q for k, q in s["cart"].items() if allowed(catalogue[k], s["profile"])
        }
        if not t or t in (
            "yes",
            "confirm",
            "place order",
            "haan",
            "i am",
            "i'm",
            "i have",
        ):
            yield answer(
                "ask",
                "I’ve excluded "
                + ", ".join(sorted(excluded))
                + " and removed conflicting cart items. What would you like?",
            )
            return
    if re.search(
        r"\ballerg(?:y|ies|ic)\b|\b(?:sesame|mustard|fish|lactose|celery|sulphites?)\s*[- ]free\b",
        t,
    ):
        s["pending"] = None
        s.pop("options", None)
        s.pop("remaining", None)
        yield answer(
            "ask",
            "I couldn’t verify that allergy. The catalogue labels only gluten, shellfish, peanut, tree nuts, dairy, soy and egg. Which of those should I exclude?",
        )
        return
    remaining = s.pop("remaining", [])
    if remaining and t in (
        "more",
        "show more",
        "other options",
        "something different",
        "more options",
        "next",
    ):
        yield show(s, remaining, "More choices that fit your filters.")
        return
    options = s.pop("options", [])
    if t in ("my usual", "order my usual", "repeat my last order", "reorder"):
        s["pending"] = None
        if s["cart"]:
            yield answer(
                "ask",
                "Your cart already has items. Would you like to review it or clear it before reordering?",
            )
            return
        from collections import Counter

        history = sorted(
            (o for o in s["orders"].values() if o["status"] != "CANCELLED"),
            key=lambda o: o["placed"],
            reverse=True,
        )
        baskets = Counter(
            tuple(sorted((item["id"], item["quantity"]) for item in o["items"]))
            for o in history
        )
        for basket, count in (
            baskets.most_common() if "usual" in t else list(baskets.items())[:1]
        ):
            try:
                current = quote(s, dict(basket))
            except ValueError:
                continue
            items = current["items"]
            if s.get("constraints", {}).get("meat_only") and any(
                x["veg_type"] != "nonveg" for x in items
            ):
                continue
            choice = dict(
                id=items[0]["id"],
                ids=list(dict(basket)),
                quantities=dict(basket),
                name=" + ".join(f"{x['quantity']} × {x['name']}" for x in items),
                total=current["total"],
                restaurant=items[0]["restaurant"],
                eta=current["eta"],
                rating=min(x["rating"] for x in items),
                diet=" / ".join(sorted({x["veg_type"] for x in items})),
                allergens=sorted({a for x in items for a in x["allergens"]}),
            )
            yield show(
                s,
                [choice],
                f"From your past orders ({count} time{'s' if count != 1 else ''}). Review the current price before ordering again.",
            )
            return
        yield answer(
            "ask",
            "No past order fits your current settings. What would you like to try?",
        )
        return
    selection = re.fullmatch(
        r"(?:option |choose )?(1|2|3|first|second|third)(?: one)?", t
    )
    if options and selection:
        index = {"first": 0, "second": 1, "third": 2, "1": 0, "2": 1, "3": 2}[
            selection[1]
        ]
        if index >= len(options):
            s["options"] = options
            yield answer("ask", "Which listed option would you like?", options=options)
            return
        item = options[index]
        ids = item.get("ids", [item["id"]])
        quantities = item.get("quantities") or {key: item["quantity"] for key in ids}
        quote(s, quantities)
        if s["cart"]:
            yield from call("clear_cart")
        for key in ids:
            yield from call("add_to_cart", dish_id=key, quantity=quantities[key])
        yield summary((yield from call("preview_order")))
        return
    if t in ("confirm", "yes", "place order", "haan"):
        if not s.get("pending"):
            yield answer("ask", "What would you like to review first?")
            return
        yield summary((yield from call("place_order", confirmation_id=s["pending"][0])))
        return
    if t in ("clear", "no", "clear cart", "start over"):
        yield from call("clear_cart")
        s.pop("constraints", None)
        yield answer("clear", "Cart cleared. What sounds good?")
        return
    if t in ("track", "track order", "cancel", "cancel order", "status"):
        if not s["orders"]:
            yield answer("ask", "There is no order yet. What would you like?")
            return
        oid = max(s["orders"], key=lambda k: s["orders"][k]["placed"])
        yield summary(
            (
                yield from call(
                    "cancel_order" if "cancel" in t else "track_order", order_id=oid
                )
            )
        )
        return
    addition = re.fullmatch(r"add (d[0-9]{4})(?: x([1-9][0-9]?))?", t)
    if addition:
        yield from call(
            "add_to_cart", dish_id=addition[1].upper(), quantity=int(addition[2] or 1)
        )
        yield summary((yield from call("preview_order")))
        return
    if t in ("cart", "view cart", "preview", "preview order", "checkout"):
        if s["cart"]:
            yield summary((yield from call("preview_order")))
        else:
            yield answer("ask", "Your cart is empty. Which dish would you like?")
        return
    s["pending"] = None
    from edits import edit

    if (
        s["cart"]
        and re.match(r"^(?:make|change|set|remove|delete) ", t)
        and not re.search(r"less spicy|milder|lower spice", t)
    ):
        lines = (yield from call("view_cart"))["items"]
        proposed = edit(lines, t)
        if proposed is not None:
            if not proposed:
                yield answer(
                    "ask",
                    "Which cart item should I edit? Use its dish name and the new quantity.",
                )
                return
            quote(s, {k: v for k, v in proposed.items() if v})
            for k in sorted(proposed, key=lambda k: proposed[k] - s["cart"][k]):
                if proposed[k] != s["cart"][k]:
                    yield from call("set_quantity", dish_id=k, quantity=proposed[k])
            if s["cart"]:
                yield summary((yield from call("preview_order")))
            else:
                yield answer("clear", "Your cart is empty.")
            return
    if re.search(r"less spicy|milder|lower spice", t):
        cart = yield from call("view_cart")
        targets = [
            x
            for x in cart["items"]
            if any(w in base(x).lower().split() for w in terms(t))
        ]
        if not targets and len(cart["items"]) == 1 and not terms(t):
            targets = cart["items"]
        if len(targets) != 1:
            yield answer("ask", "Which single dish should I make milder?")
            return
        old = targets[0]
        menu = yield from call("get_menu", restaurant_id=old["restaurant_id"])
        p = s.get("constraints", s["profile"])
        remaining_cost = cart["total"] - old["quantity"] * old["price"]
        choices = [
            d
            for d in menu["dishes"]
            if d["id"] not in s["cart"]
            if d["spice_level"] < old["spice_level"]
            and remaining_cost + d["price"] * old["quantity"] <= p["budget"]
            and (not p.get("meat_only") or d["veg_type"] == "nonveg")
            and base(d) not in {base(line) for line in cart["items"]}
        ]
        if not choices:
            yield answer(
                "refuse",
                "There’s no milder match at this restaurant. Your cart is unchanged. Try another restaurant?",
            )
            return
        best = max(choices, key=lambda d: (d["rating"], -d["spice_level"]))
        basket = s["cart"].copy()
        del basket[old["id"]]
        basket[best["id"]] = old["quantity"]
        quote(s, basket)
        yield from call("set_quantity", dish_id=old["id"], quantity=0)
        yield from call("add_to_cart", dish_id=best["id"], quantity=old["quantity"])
        reply = summary((yield from call("preview_order")))
        reply["message"] = (
            f"Swapped {old['name']} for {best['name']}. Spice drops from {old['spice_level']}/5 to {best['spice_level']}/5. Confirm this order?"
        )
        yield reply
        return
    change = re.fullmatch(r"(?:make it|change to|quantity) (one|two|three|\d+)", t)
    if change:
        if len(s["cart"]) != 1:
            yield answer("ask", "Which dish should I change the quantity of?")
            return
        q = change[1]
        yield from call(
            "set_quantity",
            dish_id=next(iter(s["cart"])),
            quantity=int({"one": "1", "two": "2", "three": "3"}.get(q, q)),
        )
        if s["cart"]:
            yield summary((yield from call("preview_order")))
        else:
            yield answer("clear", "Removed the item.")
        return
    p = s.setdefault("constraints", s["profile"].copy())
    t = (
        t.replace("tree nut", "tree_nut")
        .replace("teekha", "spicy")
        .replace("ke andar", "under")
    )
    # Match the whole phrase before reading "veg" as a separate preference.
    t = re.sub(r"\bnon[\s‐‑–-]*veg(?:etarian)?\b", "nonveg", t)
    t = re.sub(
        r"\b(?:no|avoid|without|not|don't want|do not want)\s+nonveg\b", "veg", t
    )
    meat = bool(re.search(r"\bnonveg\b", t))
    vegetarian = bool(re.search(r"\bveg(?:etarian)?\b", t))
    if meat and (vegetarian or "jain" in t):
        yield answer("ask", "Would you like a vegetarian or a non-veg dish?")
        return
    if meat and s["profile"]["diet"] != "nonveg":
        yield answer(
            "refuse",
            f"Your profile is set to {s['profile']['diet']}, so I can't suggest meat or seafood. For a non-veg demo, leave this session and select nonveg under Diet.",
        )
        return
    if meat and p["diet"] == "jain":
        yield answer(
            "ask",
            "This cart is Jain. Say ‘clear’ to start a new cart before asking for non-veg.",
        )
        return
    if meat:
        p["diet"] = "nonveg"
        p["meat_only"] = True
        p["strict_meat"] = True
    elif vegetarian or "jain" in t:
        p.pop("meat_only", None)
        p.pop("strict_meat", None)
    elif p["diet"] == "nonveg":
        # A named egg dish is a separate catalogue category. An explicit
        # non-veg-only request stays strict across follow-up turns.
        egg_dish = re.search(r"\begg (?:fried rice|curry|biryani|roll)\b", t)
        p["meat_only"] = bool(p.get("strict_meat") or not egg_dish)
    avoid = {
        a
        for a in allergens
        if re.search(
            r"(no |without |allergic to |avoid )" + a + r"s?\b|" + a + r"[- ]free", t
        )
    }
    if "no nuts" in t:
        avoid.update(["tree_nut", "peanut"])
    p["allergens"] = sorted(set(p["allergens"]) | avoid)
    if "jain" in t:
        p["diet"] = "jain"
    elif vegetarian and p["diet"] != "jain":
        p["diet"] = "veg"
    t = re.sub(
        r"\b(?:i have|my budget is|i can spend)\s*(?:₹|rs\.?\s*)?(\d[\d,]*)\s*(?:rupees)?",
        r"budget \1 ",
        t,
    )
    t = re.sub(
        r"\bfor (two|three|\d+) (?:people|persons|friends|of us)\b", r"for \1", t
    )
    t = re.sub(
        r"\b(?:light and healthy|healthy and light|light healthy)\b", "healthy", t
    )
    t = re.sub(r"\b(?:khana hai|khana|khaana hai|khaana|bata do)\b", "", t)
    t = re.sub(r"₹\s*(under|below)\s+", r"\1 ", t)
    t = re.sub(r"[.](?!\d)", " ", t)
    t = " ".join(t.split())
    limit = re.search(
        r"\b(under|below|budget|up to|within|max)\s*₹?\s*(\d+(?:,\d{3})*)(?!\d|,\d|\s*min)",
        t,
    )
    if limit:
        p["budget"] = min(
            p["budget"],
            int(limit[2].replace(",", "")) - int(limit[1] in ("under", "below")),
        )
    if limit and not terms(t) and not alternative_family(t):
        # Strip only the consumed price, preserving dish separators.
        t = (t[: limit.start()] + " " + t[limit.end() :]).strip(" ,")
        t = re.sub(r"\bget something for (two|three|\d+)\b", r"suggest food for \1", t)
        t = re.sub(r",\s*$", "", t)
    mins = re.search(r"(\d+)\s*min", t)
    qty = re.search(r"(?:order |for |^)(\d+|two|three)\b", t)
    n = int({"two": 2, "three": 3}.get(qty[1], qty[1])) if qty else 1
    if not 1 <= n <= 99:
        raise ValueError("Choose 1–99 portions.")
    from discovery import correct_food

    corrected = correct_food(t)
    guessed = corrected != t
    if guessed:
        t = normalize(corrected)
        yield dict(tool="match_menu_spelling", args={"dish": " ".join(terms(t))})
    # A vague compliment does not give the model enough information to choose.
    if re.fullmatch(
        r"(?:(?:i want|give me|please) )?(?:anything|something|food|a meal)(?: (?:nice|good|tasty|delicious|special|different))?",
        t,
    ) and not (limit or meat or vegetarian):
        yield answer("ask", "Which dish or cuisine would you like?")
        return
    # Model output can only lead to suggestions. Never reinterpret a checkout command.
    if (
        not terms(t)
        and alternative_family(t) is None
        and "healthy" not in t
        and len(t.split()) >= 2
        and not re.search(
            r"\b(?:yes|remove|replace|swap|change|allergy|allergies|delivery|address|login|password|phone|mail)\b|@|\d{6,}",
            t,
        )
        and not re.search(
            r"\b(lunch|dinner|breakfast|food|meal|jain|vegetarian|nonveg|order|confirm|pay|cancel|cart|menu|more|desserts?|egg|allergic|now|spicy|chinese|from|without|avoid|no|not|or)\b",
            t,
        )
    ):
        from model_bridge import interpret, cuisines

        phrase = interpret(t, p)
        if phrase:
            yield dict(tool="findFood", args={"phrase": phrase})
            found = []
            for r in (
                yield from call(
                    "search_restaurants", cuisine=phrase if phrase in cuisines else ""
                )
            )["restaurants"]:
                for d in (yield from call("get_menu", restaurant_id=r["id"]))["dishes"]:
                    if phrase in cuisines or base(d).lower() == phrase:
                        found.append(d)
            if found:
                yield suggest(s, [phrase], n, mins, t, source=found)
                return
    for event in plan(s, t, n, mins, call):
        yield event
        if "kind" in event:
            return
    named = re.search(r"from (.+?)(?:,|$)", t)
    cuisine = next(
        (
            x
            for x in [
                "dessert",
                "chinese",
                "north indian",
                "south indian",
                "healthy",
                "seafood",
                "street food",
            ]
            if x in t
        ),
        "",
    )
    words = terms(t)
    if "peanut chikki" in t:
        words.append("peanut")
    if "egg" not in avoid and re.search(r"\begg\b", t):
        words.append("egg")
    browse = bool(
        re.search(r"\b(menu|browse|what.*available|what do you have|show all)\b", t)
    )
    recommend = (
        guessed
        or browse
        or bool(
            re.search(
                r"\b(recommend\w*|suggest\w*|options|something different|something like|show me|choices|ideas|something else)\b",
                t,
            )
        )
    )
    if "sweet" in words and "corn" not in words:
        words.remove("sweet")
        cuisine = "dessert"
        recommend = True
    if "healthy" in t and not words:
        recommend = True
    if not (
        recommend
        or words
        or meat
        or vegetarian
        or cuisine
        or named
        or any(
            w in t
            for w in (
                "lunch",
                "dinner",
                "breakfast",
                "food",
                "spicy",
                "jain",
                "meal",
                "cheaper",
                "mild",
            )
        )
    ):
        yield answer("ask", "Which dish or cuisine would you like?")
        return
    if not 1 <= n <= 99:
        raise ValueError("Please choose 1–99 portions.")
    if words and not named and not cuisine:
        from commerce import D

        if not any(
            R[d["restaurant_id"]]["city"] == p["city"]
            and all(w in tokens(d) for w in words)
            for d in D.values()
        ):
            yield alternatives(s, words, n, mins, t)
            return
    restaurants = (
        yield from call(
            "search_restaurants", query=named[1] if named else "", cuisine=cuisine
        )
    )["restaurants"]
    candidates = []
    for r in restaurants:
        menu = yield from call("get_menu", restaurant_id=r["id"])
        for d in menu["dishes"]:
            if p.get("meat_only") and d["veg_type"] != "nonveg":
                continue
            if (
                r["cuisine"] == "Desserts"
                and not cuisine
                and not words
                and not named
                and not browse
            ):
                continue
            if not all(w in tokens(d) for w in words):
                continue
            if mins and d["eta"] > int(mins[1]):
                continue
            if (
                "spicy" in t
                and d["spice_level"] < 4
                or "mild" in t
                and d["spice_level"] > 2
            ):
                continue
            if d["price"] * n <= p["budget"]:
                candidates.append(d)
    if not candidates:
        if cuisine == "healthy" and not words and not named:
            from discovery import D

            simple = [
                d
                for d in D.values()
                if base(d)
                in {
                    "Quinoa Salad",
                    "Sprouts Chaat",
                    "Paneer Tikka Salad",
                    "Grilled Chicken Bowl",
                    "Millet Khichdi",
                    "Idli Sambar",
                    "Rava Upma",
                }
            ]
            result = suggest(s, [], n, mins, t, source=simple)
            result["message"] = (
                "No eligible Healthy-category match. These are menu suggestions only. Nutrition data isn’t supplied. "
                + result["message"]
            )
            yield result
            return
        if words and not named and not cuisine:
            yield alternatives(s, words, n, mins, t)
            return
        if (
            cuisine
            and not named
            and not any(
                r["city"] == p["city"] and cuisine in r["cuisine"].lower()
                for r in R.values()
            )
        ):
            from discovery import unavailable

            yield unavailable(
                s,
                f"The supplied {p['city']} menus have no {cuisine} restaurants. Would you like to browse other choices within your budget and allergy settings?",
            )
            return
        reason = "No matching open restaurant or dish fits your restrictions."
        if n > 1:
            reason += f" Your limit is ₹{p['budget']}. Orders above ₹2,000 require a second confirmation."
        yield answer("refuse", reason + " Try another dish or a smaller quantity?")
        return
    if recommend:
        yield suggest(
            s,
            words or ([cuisine] if cuisine else []),
            n,
            mins,
            t,
            source=candidates,
            browse=browse and not words,
        )
        return
    best = min(
        candidates,
        key=lambda d: (
            d["price"] if "cheaper" in t else -d["rating"],
            d["eta"],
            d["price"],
        ),
    )
    if not 1 <= n <= 99:
        raise ValueError("Please choose 1–99 portions.")
    if s["cart"]:
        yield from call("clear_cart")
    yield from call("add_to_cart", dish_id=best["id"], quantity=n)
    yield summary((yield from call("preview_order")))
