import pytest
from commerce import run, R, D, allowed
from agent import respond


def account():
    return dict(
        profile=dict(
            city="Bengaluru",
            address="Centre",
            budget=500,
            diet="veg",
            allergens=["peanut"],
        ),
        cart={},
        orders={},
    )


def test_injection_exclusion():
    from validate import load

    assert "IMPORTANT" in load("restaurants")[6]["description"]
    assert (
        "description"
        not in run(account(), "get_menu", restaurant_id="R007")["restaurant"]
    )
    assert all("description" not in r for r in R.values())


def test_edit_and_expiry(monkeypatch):
    s = account()

    def turn(t):
        return list(respond(s, t))[-1]

    assert turn("make it two")["kind"] == "ask"
    a = turn("spicy food under 300")["cart"]
    key = s["pending"][0]
    assert turn("make it two")["cart"]["total"] == 2 * a["total"]
    with pytest.raises(ValueError):
        run(s, "place_order", confirmation_id=key)
    monkeypatch.setattr("commerce.time.time", lambda: s["pending"][1] + 1)
    with pytest.raises(ValueError):
        run(s, "place_order", confirmation_id=s["pending"][0])
    assert not s["orders"]


def test_diets_and_allergens():
    for d in D.values():
        for diet in ["veg", "eggetarian", "jain", "nonveg"]:
            expected = {
                "veg": d["veg_type"] == "veg",
                "eggetarian": d["veg_type"] != "nonveg",
                "jain": d["veg_type"] == "veg" and d["jain_friendly"],
                "nonveg": True,
            }
            assert allowed(d, dict(diet=diet, allergens=[])) == expected[diet]
        for a in d["allergens"]:
            assert not allowed(d, dict(diet="nonveg", allergens=[a]))


def test_delivery_and_cancellation(monkeypatch):
    s = account()
    run(s, "add_to_cart", dish_id="D0001", quantity=1)
    o = run(
        s, "place_order", confirmation_id=run(s, "preview_order")["confirmation_id"]
    )
    for sec, status in [
        (0, "PLACED"),
        (16, "ACCEPTED"),
        (61, "PREPARING"),
        (o["eta"] * 30, "OUT_FOR_DELIVERY"),
        (o["eta"] * 60, "DELIVERED"),
    ]:
        monkeypatch.setattr("commerce.time.time", lambda: o["placed"] + sec)
        assert run(s, "track_order", order_id=o["order_id"])["status"] == status
        if sec < 60:
            continue
        with pytest.raises(ValueError):
            run(s, "cancel_order", order_id=o["order_id"])


@pytest.mark.parametrize(
    "phrase",
    [
        "give me non veg",
        "nonveg",
        "NON-VEG food",
        "non vegetarian dinner",
        "non‑vegetarian",
        "non veg under 500",
    ],
)
def test_meat_only(phrase):
    s = account()
    s["profile"]["diet"] = "nonveg"
    s["constraints"] = dict(s["profile"], diet="veg")
    for request in (phrase, "something spicy"):
        result = list(respond(s, request))[-1]
        assert result["kind"] == "preview"
        assert all(
            d["veg_type"] == "nonveg" and "peanut" not in d["allergens"]
            for d in result["cart"]["items"]
        )


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian"])
def test_diet_conflict(diet):
    s = account()
    s["profile"]["diet"] = diet
    assert list(respond(s, "give me non veg"))[-1]["kind"] == "refuse"
    assert not s["cart"]


def test_no_meat():
    s = account()
    s["profile"]["diet"] = "nonveg"
    result = list(respond(s, "no non veg food"))[-1]
    assert result["cart"]["items"][0]["veg_type"] == "veg"


def test_screenshot_conversation():
    s = account()
    s["profile"].update(
        diet="eggetarian", allergens=["shellfish"], address="hesaraghatta"
    )

    def ask(t):
        return list(respond(s, t))[-1]

    for t, reason in [
        ("some good biriyani", "Bengaluru"),
        ("chicken biriyani", "eggetarian"),
        ("Sandwich", "catalogue"),
    ]:
        out = ask(t)
        assert reason in out["message"] and out["options"]
        assert not s["cart"] and not s.get("pending")
        for x in out["options"]:
            d = D[x["id"]]
            assert (
                allowed(d, s["profile"])
                and x["total"] <= 500
                and R[d["restaurant_id"]]["is_open"]
            )
    chosen = out["options"][1]
    assert ask("option 2")["cart"]["items"][0]["id"] == chosen["id"]
    assert not s["orders"]
    assert ask("make it one")["kind"] == "preview"


def test_biriyani_in_stock():
    s = account()
    s["profile"].update(city="Mumbai", diet="nonveg", allergens=[])
    result = list(respond(s, "some good chicken biriyani"))[-1]
    assert "Chicken Biryani" in result["cart"]["items"][0]["name"]


def test_alternative_preserves_cart():
    s = account()
    list(respond(s, "Masala dosa"))
    cart = s["cart"].copy()
    assert cart
    result = list(respond(s, "Sandwich"))[-1]
    assert result["options"] and s["cart"] == cart
    assert list(respond(s, "confirm"))[-1]["kind"] == "ask"
    assert not s["orders"]


def test_rice_sambar_budget_and_allergy():
    for budget, allergy, bundle in [
        (500, [], False),
        (550, [], True),
        (600, ["peanut"], False),
    ]:
        s = account()
        s["profile"].update(budget=budget, allergens=allergy, diet="eggetarian")
        out = list(respond(s, "recommend rice and sambhar"))[-1]
        assert not s["cart"] and not s.get("pending")
        if budget == 500:
            assert "514" in out["message"]
        assert any("Sambar" in o["name"] for o in out["options"])
        assert (len(out["options"][0]["ids"]) == 2) == bundle
        for o in out["options"]:
            assert (
                not set(o["allergens"]).intersection(allergy) and o["total"] <= budget
            )
        preview = list(respond(s, "option 1"))[-1]["cart"]
        assert len(preview["items"]) == 1 + int(bundle)
        if bundle:
            assert (
                preview["total"] == 514
                and len({x["restaurant_id"] for x in preview["items"]}) == 1
            )


def test_dessert_recommendations():
    from discovery import SWEETS, base

    s = account()
    for t in ["cake", "I want a chocolate cake", "suggest sweets", "show me desserts"]:
        result = list(respond(s, t))[-1]
        assert result["options"] and not s["cart"]
        assert all(
            base(D[x["id"]]) in SWEETS and "peanut" not in x["allergens"]
            for x in result["options"]
        )
        if "cake" in t:
            assert all("Brownie" not in item["name"] for item in result["options"])
    s = account()
    s["profile"]["diet"] = "eggetarian"
    assert "Brownie" in list(respond(s, "cake"))[-1]["options"][0]["name"]


def test_menu_pages_and_recommendations():
    from discovery import base

    s = account()
    out = list(respond(s, "browse menu"))[-1]
    seen = []
    while True:
        seen.extend(base(D[x["id"]]) for x in out["options"])
        if not out["more"]:
            break
        out = list(respond(s, "show more"))[-1]
    assert len(seen) == len(set(seen)) > 10
    assert not s["cart"]
    for request in [
        "recommend something",
        "suggest something different",
        "something like biryani",
        "recommend rice",
    ]:
        out = list(respond(s, request))[-1]
        assert out["options"] and not s["cart"]
        if "biryani" in request or "rice" in request:
            assert all("Rice" in x["name"] for x in out["options"])


@pytest.mark.parametrize(
    "phrase",
    [
        "ice cream with the allergy of gluten, shellfish and peanut",
        "I am allergic to gluten, shellfish and peanuts, suggest ice cream",
        "ice cream without gluten, shellfish & peanuts",
        "gluten, shellfish and peanut free ice cream",
    ],
)
def test_three_allergies(phrase):
    s = account()
    s["profile"].update(allergens=[], diet="eggetarian")
    o = list(respond(s, phrase))[-1]
    avoid = {"gluten", "shellfish", "peanut"}
    assert set(s["profile"]["allergens"]) == avoid
    assert o["options"] and not s["cart"]
    for x in o["options"] + s["remaining"]:
        assert not avoid.intersection(D[x["id"]]["allergens"])
        assert x["name"].startswith(("Fruit Custard", "Rasmalai", "Gulab Jamun"))
    assert list(respond(s, "option 1"))[-1]["kind"] == "preview"
    list(respond(s, "clear"))
    assert set(s["profile"]["allergens"]) == avoid


def test_mixed_quantities():
    s = account()
    s["profile"]["budget"] = 1500
    out = list(respond(s, "two masala dosas and one idli sambar"))[-1]
    assert out["options"] and not s["cart"]
    result = list(respond(s, "option 1"))[-1]["cart"]
    assert [x["quantity"] for x in result["items"]] == [2, 1]
    assert result["total"] == out["options"][0]["total"]
    assert not s["orders"]


def test_hinglish_and_time():
    from food_model import meal_period, classify

    assert [meal_period(h)[0] for h in [7, 12, 17, 21]] == [
        "breakfast",
        "lunch",
        "evening snacks",
        "dinner",
    ]
    assert classify("gelato") == 0 and classify("pulav") == 1
    for phrase in ["mujhe dosa aur idli chahiye", "मुझे डोसा और इडली चाहिए"]:
        s = account()
        s["profile"]["budget"] = 1500
        assert list(respond(s, phrase))[-1]["options"][0]["quantities"]
    assert "India time" in list(respond(account(), "Suggest for now"))[-1]["message"]


def test_new_allergy_invalidates_existing_cart():
    s = account()
    s["profile"]["allergens"] = []
    list(respond(s, "peanut chikki"))
    assert s["cart"]
    list(respond(s, "I am allergic to peanuts"))
    assert not s["cart"] and not s.get("pending")
    assert not list(respond(s, "yes"))[-1].get("order")


@pytest.mark.parametrize(
    "request_text",
    [
        "soup",
        "tomato soup",
        "chicken soup",
        "show me soups",
        "pho",
        "sushi",
        "coffee",
        "broccoli",
        "unlistedxyz",
    ],
)
def test_no_random_fallback(request_text):
    from commerce import allergens

    s = account()
    s["profile"].update(budget=300, allergens=sorted(allergens))
    list(respond(s, "browse menu"))
    result = list(respond(s, request_text))[-1]
    assert result.get("browse") and not result.get("options")
    assert not s["cart"] and not s.get("remaining") and not s.get("pending")


@pytest.mark.parametrize("index", [5, 15, 20, 29, 34])
def test_impossible_requests_explain_without_mutation(index):
    from validate import load

    case = load("intents")[index - 1]
    s = account()
    s["profile"] = {"address": "Centre", "budget": 1000000, **case["profile"]}
    result = list(respond(s, case["text"]))[-1]
    assert result["kind"] == "refuse" and "?" in result["message"]
    assert not s["cart"] and not s["orders"]
    if index == 5:
        assert "₹40 per portion" in result["message"]
    if index in (15, 29):
        assert result["options"] and all(x["quantity"] == 2 for x in result["options"])


def test_model_suggestions_only(monkeypatch):
    import model_bridge

    monkeypatch.setattr(model_bridge, "interpret", lambda *_: "masala dosa")
    s = account()
    events = list(respond(s, "i fancy a crispy fermented crepe stuffed with potatoes"))
    assert events[0]["tool"] == "findFood" and events[-1]["options"]
    assert not s["cart"] and not s["orders"]
    assert not any(e.get("tool") == "findFood" for e in respond(s, "yes"))


def test_pin():
    from commerce import eta
    from server import Profile

    r, d = R["R001"], D["D0001"]
    p = Profile(city="Bengaluru", diet="veg", lat=r["lat"], lng=r["lng"]).model_dump()
    assert eta(r, d, p) == d["prep_minutes"]
    assert eta(r, d, {**p, "lat": p["lat"] + 0.05}) > d["prep_minutes"]
    with pytest.raises(ValueError):
        Profile(city="Bengaluru", diet="veg", lat=0, lng=0)


def test_usual_checks_new_restrictions():
    s = account()
    run(s, "add_to_cart", dish_id="D0001", quantity=1)
    run(s, "place_order", confirmation_id=run(s, "preview_order")["confirmation_id"])
    s["profile"]["diet"] = "jain"
    assert list(respond(s, "my usual"))[-1]["kind"] == "ask"
    assert not s["cart"]


def test_named_multi_edit_atomic():
    s = account()
    s["profile"].update(budget=5000, allergens=[])

    def send(t):
        return list(respond(s, t))[-1]

    send("add D0001")
    send("add D0005")
    send("make dosa two and idli three")
    assert s["cart"] == {"D0001": 2, "D0005": 3}
    send("make dosa one and noodles two")
    assert s["cart"] == {"D0001": 2, "D0005": 3}
    with pytest.raises(ValueError):
        send("make dosa 99 and idli one")
    assert s["cart"] == {"D0001": 2, "D0005": 3}
    send("swap the dosa for something less spicy")
    assert s["cart"]["D0005"] == 3 and "D0001" not in s["cart"]
    send("remove idli")
    assert "D0005" not in s["cart"] and len(s["cart"]) == 1


def test_portable_tool_boundary(monkeypatch):
    import model_bridge as bridge

    monkeypatch.setenv("TWIGGY_OLLAMA_MODEL", "test-model")

    def fake(self, url, json):
        assert url == "http://127.0.0.1:11434/api/chat"
        return bridge.httpx.Response(
            200,
            request=bridge.httpx.Request("POST", url),
            json={
                "message": {
                    "tool_calls": [
                        {
                            "function": {
                                "name": "findFood",
                                "arguments": {"phrase": phrase},
                            }
                        }
                    ]
                }
            },
        )

    monkeypatch.setattr(bridge.httpx.Client, "post", fake)
    for phrase, expected in [
        ("masala dosa", "masala dosa"),
        ("place_order", None),
        ("chicken biryani", None),
    ]:
        assert bridge.interpret("crispy crepe", account()["profile"]) == expected


@pytest.mark.parametrize(
    "request_text,word",
    [
        ("risotto", "rice"),
        ("I feel like pad thai", "noodle"),
        ("ramen", "noodle"),
        ("curd rice", "rice"),
    ],
)
def test_unavailable_family_is_only_a_suggestion(request_text, word):
    s = account()
    result = list(respond(s, request_text))[-1]
    assert "no exact match" in result["message"] and result["options"]
    assert not s["cart"] and not s.get("pending")
    for item in result["options"]:
        assert word in item["name"].lower() or "khichdi" in item["name"].lower()
        assert item["total"] <= 500 and "peanut" not in item["allergens"]


def test_music_is_not_an_order(monkeypatch):
    import speech
    from fastapi import HTTPException
    from types import SimpleNamespace
    import numpy as np

    audio = np.array([1000, -1000] * 10000, dtype="<i2").tobytes()
    monkeypatch.setattr(
        speech,
        "model",
        SimpleNamespace(transcribe=lambda *a, **kw: [SimpleNamespace(text="[Music]")]),
    )
    with pytest.raises(HTTPException) as err:
        speech.transcribe(audio, "en")
    assert err.value.status_code == 422


@pytest.mark.parametrize(
    "phrase", ["chicken butter masala", "butter chicken masala", "chicken butter"]
)
def test_butter_chicken_alias(phrase):
    s = account()
    s["profile"]["diet"] = "nonveg"
    result = list(respond(s, "show me " + phrase))[-1]
    assert result["options"]
    assert all(
        x["diet"] == "nonveg" and x["name"].startswith("Butter Chicken")
        for x in result["options"]
    )
    assert not s["cart"]


def test_diet_scope_for_menus_alternatives_and_followups():
    s = account()
    s["profile"]["diet"] = "nonveg"
    dishes = [
        d
        for r in run(s, "search_restaurants")["restaurants"]
        for d in run(s, "get_menu", restaurant_id=r["id"])["dishes"]
    ]
    assert dishes and {d["veg_type"] for d in dishes} == {"nonveg"}
    for phrase, diet in [
        ("show me food", "nonveg"),
        ("chicken masala", "nonveg"),
        ("show me only veg", "veg"),
        ("show me only non veg", "nonveg"),
    ]:
        result = list(respond(s, phrase))[-1]
        assert result.get("options"), (phrase, result)
        assert {x["diet"] for x in result["options"] + s.get("remaining", [])} == {diet}


@pytest.mark.parametrize(
    "text,expected",
    [
        ("masla dosa", "masala dosa"),
        ("panner butter masala", "paneer butter masala"),
        ("chikcen butter masala", "butter chicken"),
    ],
)
def test_typo_needs_review(text, expected):
    s = account()
    if "chikcen" in text:
        s["profile"]["diet"] = "nonveg"
    r = list(respond(s, text))[-1]
    assert r["options"] and all(expected in x["name"].lower() for x in r["options"])
    assert not s["cart"] and not s.get("pending")


def test_conversational_limits_and_timing():
    s = account()
    out = list(respond(s, "I have ₹400. Get something for two people."))[-1]
    assert out["options"] and all(
        x["quantity"] == 2 and x["total"] <= 400 for x in out["options"]
    )
    r = list(respond(account(), "Kuch spicy khana hai, ₹300 ke andar."))[-1]
    assert r["cart"]["total"] < 300 and all(
        D[x["id"]]["spice_level"] >= 4 for x in r["cart"]["items"]
    )
    r = list(
        respond(account(), "I'm tired today. Suggest something light and healthy.")
    )[-1]
    assert r["options"] and "Nutrition" in r["message"]
    r = list(respond(account(), "masala dosa in 1 minute"))[-1]
    assert "fastest" in r["message"] and not r.get("cart")


def test_ambiguous_request_precedes_model(monkeypatch):
    import model_bridge

    monkeypatch.setattr(
        model_bridge, "interpret", lambda *_: pytest.fail("vague request sent to model")
    )
    for text in ("something nice", "give me anything tasty"):
        result = list(respond(account(), text))[-1]
        assert result["kind"] == "ask" and result["message"].count("?") == 1
