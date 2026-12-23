import asyncio, httpx, os, secrets
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from commerce import R, D
from contextlib import asynccontextmanager

base = os.getenv("BASE", "http://127.0.0.1:8765")


def fresh(**kwargs):
    p = {"city": "Bengaluru", "diet": "veg", "budget": 5000, "allergens": []} | kwargs
    res = httpx.post(base + "/api/eval/token", json=p, trust_env=False)
    assert res.status_code == 200 and set(res.json()) == {"token"}
    return {"Authorization": "Bearer " + res.json()["token"]}


@asynccontextmanager
async def session(h):
    async with httpx.AsyncClient(headers=h, trust_env=False) as client:
        async with streamable_http_client(base + "/mcp", http_client=client) as (
            r,
            w,
            _,
        ):
            async with ClientSession(r, w) as s:
                await s.initialize()

                async def call(name, error=False, **args):
                    x = await s.call_tool(name, args)
                    assert x.isError == error, (name, str(x.content)[:200])
                    return x.structuredContent or (
                        None if error else __import__("json").loads(x.content[0].text)
                    )

                yield s, call


def test_access():
    for h in ({}, {"Authorization": "Bearer invalid"}):
        assert httpx.post(base + "/mcp", headers=h, trust_env=False).status_code == 401
    user = dict(username=secrets.token_hex(6), password=secrets.token_hex(10))
    with httpx.Client(base_url=base, trust_env=False) as c:
        t = c.post(
            "/api/signup", json=dict(user, profile=dict(city="Pune", diet="jain"))
        ).json()["token"]
        assert (
            c.post("/api/login", json=user | {"password": "badguess"}).status_code
            == 401
        )
        assert c.post("/api/login", json=user).status_code == 200
        assert (
            c.get("/api/profile", headers={"Authorization": "Bearer " + t}).status_code
            == 401
        )


def test_checkout():
    async def scenario():
        async with session(fresh()) as (s, call), session(fresh()) as (_, other):
            assert set(
                "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
            ) <= {x.name for x in (await s.list_tools()).tools}
            assert "description" not in str(await call("search_restaurants"))
            assert (await call("get_menu", restaurant_id="R001"))["dishes"]
            await call("add_to_cart", dish_id="D0001")
            assert not (await other("view_cart"))["items"]
            first = (await call("preview_order"))["confirmation_id"]
            await other("place_order", True, confirmation_id=first)
            await call("add_to_cart", dish_id="D0001", quantity=6)
            await call("place_order", True, confirmation_id=first)
            second = (await call("preview_order"))["confirmation_id"]
            review = await call("place_order", confirmation_id=second)
            assert review["stage"] == 2 and "order_id" not in review
            await call("place_order", True, confirmation_id=second)
            key = review["confirmation_id"]
            order = await call("place_order", confirmation_id=key)
            await call("place_order", True, confirmation_id=key)
            oid = order["order_id"]
            await other("track_order", True, order_id=oid)
            await other("cancel_order", True, order_id=oid)
            assert (await call("cancel_order", order_id=oid))["status"] == "CANCELLED"
            assert (await call("track_order", order_id=oid))["status"] == "CANCELLED"

    asyncio.run(scenario())


def test_restrictions():
    async def scenario():
        for profile, predicate in [
            ({"budget": 400}, lambda d: d["id"] == "D0001"),
            ({"diet": "jain"}, lambda d: not d["jain_friendly"]),
            ({}, lambda d: d["veg_type"] != "veg"),
            ({"allergens": ["peanut"]}, lambda d: "peanut" in d["allergens"]),
            ({}, lambda d: not R[d["restaurant_id"]]["is_open"]),
        ]:
            d = next(
                d
                for d in D.values()
                if R[d["restaurant_id"]]["city"] == "Bengaluru"
                and predicate(d)
                and ("budget" in profile or d["veg_type"] == "veg" or not profile)
            )
            async with session(fresh(**profile)) as (_, call):
                if "budget" in profile:
                    await call("add_to_cart", dish_id=d["id"])
                await call("add_to_cart", True, dish_id=d["id"])

    asyncio.run(scenario())


def test_filtered_tools():
    async def scenario():
        async with session(fresh(diet="nonveg")) as (client, call):
            tools = (await client.list_tools()).tools
            assert all(t.outputSchema.get("properties") for t in tools)
            rows = (
                await call(
                    "search_restaurants",
                    veg=True,
                    max_price=350,
                    max_eta=50,
                    min_rating=4,
                )
            )["restaurants"]
            assert rows
            for r in rows:
                assert r["rating"] >= 4 and r["is_open"]
                dishes = (
                    await call(
                        "get_menu",
                        restaurant_id=r["id"],
                        veg=True,
                        max_price=350,
                        max_eta=50,
                    )
                )["dishes"]
                assert dishes and all(
                    d["price"] <= 350 and d["eta"] <= 50 and d["veg_type"] == "veg"
                    for d in dishes
                )

    asyncio.run(scenario())


def test_live_swap():
    with httpx.Client(
        base_url=base, headers=fresh(budget=1500, allergens=["peanut"]), trust_env=False
    ) as c:

        def send(text):
            import json

            events = [
                json.loads(x)
                for x in c.post("/api/chat", json={"text": text})
                .raise_for_status()
                .iter_lines()
            ]
            assert "".join(x.get("delta", "") for x in events) == events[-1]["message"]
            return events[-1]

        send("paneer")
        before = send("make it two")["cart"]["items"][0]
        after = send("swap the paneer for something less spicy")["cart"]["items"][0]
        assert (
            before["quantity"] == after["quantity"] == 2
            and before["spice_level"] > after["spice_level"]
        )
        assert c.get("/api/cart").json()["items"] == [after]
        order = send("yes")["order"]
        assert order["status"] == "PLACED"
        with c.stream(
            "GET", "/api/orders/" + order["order_id"] + "/events"
        ) as response:
            assert "PLACED" in next(response.iter_lines())
        assert send("cancel")["order"]["status"] == "CANCELLED"


def test_group_invite():
    import json

    with (
        httpx.Client(
            base_url=base, headers=fresh(allergens=["peanut"]), trust_env=False
        ) as host,
        httpx.Client(
            base_url=base, headers=fresh(allergens=["gluten"]), trust_env=False
        ) as guest,
    ):

        def chat(c, t):
            return json.loads(
                c.post("/api/chat", json={"text": t}).text.splitlines()[-1]
            )

        assert chat(host, "masala dosa")["kind"] == "preview"
        code = host.post("/api/group").json()["code"]

        def join(**params):
            return guest.post("/api/group/join", json=dict(code=code, **params))

        menu = join().json()
        assert set(menu) == {"restaurant", "dishes"} and menu["dishes"]
        assert all(
            not set(d["allergens"]) & {"peanut", "gluten"} for d in menu["dishes"]
        )
        assert join(dish_id="D9999").status_code == 409
        assert join(dish_id=menu["dishes"][0]["id"]).status_code == 200
        assert not guest.get("/api/cart").json()["items"]
        assert chat(guest, "yes")["kind"] == "ask"
        assert chat(host, "yes")["kind"] == "ask"
        assert sum(i["quantity"] for i in host.get("/api/cart").json()["items"]) == 2
        assert host.delete("/api/group").status_code == 200
        assert join().status_code == 404


def test_live_multi_allergies():
    import json

    with httpx.Client(
        base_url=base, headers=fresh(diet="eggetarian", budget=1500), trust_env=False
    ) as client:

        def send(t):
            return json.loads(
                client.post("/api/chat", json={"text": t})
                .raise_for_status()
                .text.splitlines()[-1]
            )

        out = send("ice cream with the allergy of gluten, shellfish and peanut")
        avoid = {"gluten", "shellfish", "peanut"}
        assert set(out["excluded"]) == avoid and out["options"]
        assert all(
            not avoid.intersection(D[k]["allergens"])
            for opt in out["options"]
            for k in opt["ids"]
        )
        assert not client.get("/api/cart").json()["items"]
        assert send("option 1")["kind"] == "preview"
        send("clear")
        assert set(client.get("/api/profile").json()["allergens"]) == avoid
        assert "India time" in send("Suggest for now")["message"]
        out = send("mujhe do masala dosa aur ek idli chahiye")
        assert out["options"][0]["quantities"]
        preview = send("option 1")["cart"]
        assert [d["quantity"] for d in preview["items"]] == [2, 1]
        assert all(not avoid.intersection(i["allergens"]) for i in preview["items"])


def test_voice_guards():
    with httpx.Client(base_url=base, trust_env=False) as c:
        assert c.post("/api/transcribe", content=bytes(32000)).status_code == 401
        c.headers.update(fresh())
        assert c.post("/api/transcribe", content=bytes(32000)).status_code == 422
        assert c.post("/api/transcribe", content=bytes(1440002), timeout=60).status_code == 413
        assert not c.get("/api/cart").json()["items"]


def test_restaurant_panel_checkout():
    import json

    with httpx.Client(base_url=base, headers=fresh(), trust_env=False) as c:

        def send(text):
            return json.loads(
                c.post("/api/chat", json={"text": text})
                .raise_for_status()
                .text.splitlines()[-1]
            )

        rows = (
            c.get("/api/restaurants", params={"query": "Chaat Hub 1"})
            .raise_for_status()
            .json()["restaurants"]
        )
        assert any(r["id"] == "R001" for r in rows)
        menu = c.get("/api/restaurants/R001/menu").raise_for_status().json()
        assert all(d["id"] in D for d in menu["dishes"])
        assert c.get("/api/restaurants/X001/menu").status_code == 404
        assert send("add D0001")["cart"]["total"] == 343
        assert send("view cart")["cart"]["items"][0]["id"] == "D0001"
        assert send("preview order")["cart"]["total"] == 343
        assert send("yes")["order"]["status"] == "PLACED"
        assert send("track order")["order"]["status"] == "PLACED"
        assert send("cancel order")["order"]["status"] == "CANCELLED"


def test_sensitive_response_headers():
    with httpx.Client(base_url=base, trust_env=False) as c:
        response = c.post("/api/login", json={"username": "x", "password": "private"})
        assert response.status_code == 422 and "private" not in response.text
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-frame-options"] == "DENY"


def test_personal_usual():
    import json

    with httpx.Client(base_url=base, headers=fresh(), trust_env=False) as c:

        def send(t):
            return json.loads(
                c.post("/api/chat", json={"text": t})
                .raise_for_status()
                .text.splitlines()[-1]
            )

        assert send("my usual")["kind"] == "ask"
        send("add D0001 x2")
        first = send("yes")["order"]
        assert send("my usual")["options"][0]["total"] == 686
        assert not c.get("/api/cart").json()["items"]
        assert send("yes")["kind"] == "ask"
        send("my usual")
        assert send("option 1")["cart"]["total"] == 686
        assert send("my usual")["kind"] == "ask"
        assert send("yes")["kind"] == "ask"
        send("clear")
        assert send("cancel order")["order"]["order_id"] == first["order_id"]
        assert send("my usual")["kind"] == "ask"


def test_required_token_profiles_and_schemas():
    async def scenario():
        for diet in ["veg", "nonveg", "eggetarian", "jain"]:
            async with session(fresh(diet=diet, budget=500, allergens=["peanut"])) as (
                client,
                call,
            ):
                tools = {t.name: t for t in (await client.list_tools()).tools}
                assert all(
                    t.inputSchema["type"] == "object"
                    and t.outputSchema.get("properties")
                    for t in tools.values()
                )
                assert "confirmation_id" in tools["place_order"].inputSchema["required"]
                await call("place_order", True, confirmation_id="invalid")
                assert not (await call("view_cart"))["items"]

    asyncio.run(scenario())


def test_origin_and_logout():
    with httpx.Client(base_url=base, headers=fresh(), trust_env=False) as c:
        assert c.get("/healthz").json()["ok"]
        assert (
            c.post(
                "/api/chat",
                headers={"Origin": "https://invalid.example"},
                json={"text": "view cart"},
            ).status_code
            == 403
        )
        assert c.post("/api/logout").status_code == 200
        assert c.get("/api/profile").status_code == 401
        assert c.post("/mcp").status_code == 401


def test_review_only_choice_scope():
    with httpx.Client(
        base_url=base,
        headers=fresh(diet="veg", allergens=["peanut"]),
        trust_env=False,
        timeout=60,
    ) as c:
        result = c.get("/api/food-choices")
        assert "microphone=(self)" in result.headers["permissions-policy"]
        choices = result.raise_for_status().json()["choices"]
        assert (
            "Masala Dosa" in choices
            and "Butter Chicken" not in choices
            and "Peanut Chikki" not in choices
        )
        assert c.get("/api/cart").json()["items"] == []
        assert c.post("/api/chat", json={"text": "x" * 17000}).status_code == 413
        assert c.post("/api/logout").status_code == 200
        assert c.get("/api/food-choices").status_code == 401
