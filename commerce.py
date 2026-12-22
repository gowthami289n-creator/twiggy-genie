import math, time, secrets, re
from validate import load

R = {
    r["id"]: {k: v for k, v in r.items() if k != "description"}
    for r in load("restaurants")
}
D = {d["id"]: d for d in load("dishes")}
cities = set(r["city"] for r in R.values())
allergens = set(sum([d["allergens"] for d in D.values()], []))


def use_official_catalogue(s):
    """Retire obsolete demo references without deleting the user's history."""
    legacy = s["profile"].pop("expanded", False)
    if legacy or any(k not in D for k in s["cart"]):
        s["cart"] = {k: q for k, q in s["cart"].items() if k in D}
        for key in ("pending", "constraints", "options", "remaining", "group"):
            s.pop(key, None)
        for oid, order in list(s["orders"].items()):
            if any(d["id"] not in D for d in order["items"]):
                s.setdefault("archived_orders", {})[oid] = s["orders"].pop(oid)


def distance(r, a, b):
    dy = math.radians(a - r["lat"])
    dx = math.radians(b - r["lng"])
    h = (
        math.sin(dy / 2) ** 2
        + math.cos(math.radians(a))
        * math.cos(math.radians(r["lat"]))
        * math.sin(dx / 2) ** 2
    )
    return 12742 * math.asin(math.sqrt(min(1, h)))


def eta(r, d, p):
    group = [x for x in R.values() if x["city"] == p["city"]]
    a, b = [
        p.get(k) if p.get(k) != None else sum(x[k] for x in group) / len(group)
        for k in ("lat", "lng")
    ]
    km = distance(r, a, b)
    return d["prep_minutes"] + math.ceil(km * 3)


def allowed(d, p):
    diet = p["diet"]
    return (
        (
            diet == "nonveg"
            or d["veg_type"] == "veg"
            or diet == "eggetarian"
            and d["veg_type"] == "egg"
        )
        and (diet != "jain" or d["jain_friendly"])
        and not set(p["allergens"]).intersection(d["allergens"])
    )


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def quote(s, cart):
    p = s.get("constraints", s["profile"])
    items = []
    for key, q in cart.items():
        check(
            key in D and 1 <= q <= 99,
            "Invalid dish or quantity",
        )
        d = D[key]
        r = R[d["restaurant_id"]]
        check(
            r["is_open"] and r["city"] == p["city"], "Closed or outside delivery area"
        )
        check(allowed(d, p) and allowed(d, s["profile"]), "Diet or allergy conflict")
        items.append(dict(d, quantity=q, restaurant=r["name"], eta=eta(r, d, p)))
    check(
        len({x["restaurant_id"] for x in items}) <= 1, "Choose one restaurant per cart"
    )
    total = sum(x["price"] * x["quantity"] for x in items)
    check(
        total <= min(p["budget"], s["profile"]["budget"]),
        "Over budget. Reduce quantity or change your profile budget.",
    )
    return dict(
        items=items,
        total=total,
        eta=max((x["eta"] for x in items), default=0),
        address=p["address"],
        city=p["city"],
    )


menus = {rid: [] for rid in R}
for dish in D.values():
    menus[dish["restaurant_id"]].append(dish)


def matches(d, r, p, a):
    return (
        allowed(d, p)
        and (
            p["diet"] != "nonveg"
            or a.get("veg")
            or a.get("veg_type")
            or not p.get("meat_only", True)
            or d["veg_type"] == "nonveg"
        )
        and (not a.get("veg") or d["veg_type"] == "veg")
        and (not a.get("veg_type") or d["veg_type"] == a["veg_type"])
        and a.get("min_price", 0)
        <= d["price"]
        <= min(p["budget"], a.get("max_price", 1000000))
        and (not a.get("max_eta") or eta(r, d, p) <= a["max_eta"])
    )


def run(s, tool, **a):
    p = s.get("constraints", s["profile"])
    if tool == "search_restaurants":
        return {
            "restaurants": [
                r
                for r in R.values()
                if r["city"] == p["city"]
                and r["is_open"]
                and all(
                    str(a.get(k, "")).lower() in r[k].lower()
                    for k in ("city", "cuisine")
                )
                and a.get("query", "").lower() in r["name"].lower()
                and r["rating"] >= a.get("min_rating", 0)
                and any(matches(d, r, p, a) for d in menus[r["id"]])
            ]
        }
    if tool == "get_menu":
        rid = a["restaurant_id"]
        check(rid in R, "Unknown restaurant")
        r = R[rid]
        return dict(
            restaurant=r,
            dishes=[
                dict(d, eta=eta(r, d, p))
                for d in menus[rid]
                if matches(d, r, p, a)
                and d["rating"] >= a.get("min_rating", 0)
                and a.get("query", "").lower() in d["name"].lower()
            ],
        )
    if tool in ("add_to_cart", "set_quantity", "clear_cart"):
        cart = s["cart"].copy()
        if tool == "clear_cart":
            cart = {}
            s.pop("group", None)
        else:
            k = a["dish_id"]
            q = a["quantity"]
            if tool == "add_to_cart":
                check(q > 0, "Quantity must be positive")
                q += cart.get(k, 0)
            if q == 0:
                cart.pop(k, None)
            else:
                cart[k] = q
        result = quote(s, cart)
        s.update(cart=cart, pending=None)
        return result
    if tool in ("view_cart", "preview_order", "place_order"):
        result = quote(s, s["cart"])
        if tool == "view_cart":
            return result
        check(result["items"], "Empty cart")

        def preview(stage):
            key = secrets.token_urlsafe(24)
            s["pending"] = [key, time.time() + 300, result, stage]
            return dict(
                result, confirmation_id=key, stage=stage, requires_confirmation=True
            )

        if tool == "preview_order":
            return preview(1)
        pending = s.get("pending")
        check(
            pending
            and pending[0] == a["confirmation_id"]
            and pending[1] > time.time()
            and pending[2] == result,
            "Missing, stale or invalid confirmation",
        )
        if result["total"] > 2000 and pending[3] == 1:
            return preview(2)
        oid = secrets.token_hex(8)
        s["orders"][oid] = dict(
            result, order_id=oid, placed=time.time(), status="PLACED"
        )
        s.update(cart={}, pending=None)
        s.pop("group", None)
        s.pop("constraints", None)
        return s["orders"][oid]
    if tool in ("track_order", "cancel_order"):
        order = s["orders"].get(a["order_id"])
        check(order, "Order not found")
        elapsed = time.time() - order["placed"]
        if order["status"].upper() != "CANCELLED":
            order["status"] = (
                "DELIVERED"
                if elapsed >= order["eta"] * 60
                else "OUT_FOR_DELIVERY"
                if elapsed >= order["eta"] * 30
                else "PREPARING"
                if elapsed >= 60
                else "ACCEPTED"
                if elapsed >= 15
                else "PLACED"
            )
        if tool == "cancel_order":
            check(
                order["status"] in ("PLACED", "ACCEPTED"), "Cancellation window closed"
            )
            order["status"] = "CANCELLED"
        order["status"] = order["status"].upper()
        return order
    raise ValueError("Unknown tool")
