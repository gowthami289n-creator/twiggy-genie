import os, json, secrets, hashlib, hmac, contextlib
from contextvars import ContextVar
from typing import Literal, Any
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator
from mcp.server.fastmcp import FastMCP
from commerce import run, cities, allergens
from agent import respond
from schemas import Search, Menu, Cart, Preview, Order, Checkout
import anyio
from mcp.server.fastmcp.exceptions import ToolError

active_state = ContextVar("active_state", default=None)


async def registered(state, tool, args):
    token = active_state.set(state)
    try:
        result = await mcp.call_tool(tool, args)
        return result[1] if isinstance(result, tuple) else result
    except ToolError as exc:
        raise ValueError(str(exc)) from exc
    finally:
        active_state.reset(token)


def dispatch(state, tool, **args):
    return anyio.from_thread.run(registered, state, tool, args)


def db():
    return psycopg.connect(os.environ["DATABASE_URL"])


def digest(t):
    return hashlib.sha256(t.encode()).hexdigest()


def password(p, salt):
    return hashlib.scrypt(p.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


identity = ContextVar("identity")
from mcp.server.transport_security import TransportSecuritySettings
from urllib.parse import urlsplit
from starlette.middleware.trustedhost import TrustedHostMiddleware

public = os.getenv("TWIGGY_PUBLIC_ORIGIN", "")
if not public and os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    public = "https://" + os.environ["RENDER_EXTERNAL_HOSTNAME"]
hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
origins = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]
if public:
    url = urlsplit(public)
    if (
        url.scheme != "https"
        or not url.hostname
        or public != "https://" + url.hostname
        or "*" in public
    ):
        raise RuntimeError(
            "Set TWIGGY_PUBLIC_ORIGIN to a single HTTPS origin without a path"
        )
    hosts.append(url.hostname)
    origins.append(public)
mcp = FastMCP(
    "Twiggy Genie",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=hosts,
        allowed_origins=origins,
    ),
)
transport = mcp.streamable_http_app()


@contextlib.asynccontextmanager
async def lifespan(app):
    with db() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS accounts (token text primary key, username text unique, salt text, password text, state jsonb not null)"
        )
        c.execute(
            "ALTER TABLE accounts ADD COLUMN IF NOT EXISTS expires_at timestamptz DEFAULT (now()+interval '24 hours')"
        )
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    lifespan=lifespan,
    docs_url=None if public else "/docs",
    redoc_url=None,
    openapi_url=None if public else "/openapi.json",
)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1"] + ([url.hostname] if public else []),
)


@app.get("/healthz")
def health():
    with db() as c:
        c.execute("SELECT 1")
    return {"ok": True}


@app.post("/api/logout")
def logout():
    with db() as c:
        c.execute(
            "UPDATE accounts SET expires_at=now() WHERE token=%s AND expires_at>now()",
            (identity.get(),),
        )
    return {"signed_out": True}


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    city: str
    budget: int = Field(1000000, gt=0, le=1000000)
    address: str = Field("City centre", max_length=250)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    @model_validator(mode="after")
    def valid(self):
        if (
            self.city not in cities
            or set(self.allergens) - allergens
            or (self.lat is None) != (self.lng is None)
        ):
            raise ValueError("Check city, allergens and coordinate pair")
        if self.lat is not None:
            from commerce import distance

            if (
                min(
                    distance(r, self.lat, self.lng)
                    for r in R.values()
                    if r["city"] == self.city
                )
                > 60
            ):
                raise ValueError("Delivery pin is outside the selected city")
        return self


class Login(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)


class Signup(Login):
    profile: Profile


def create(p, user=None):
    t = secrets.token_urlsafe(32)
    salt = secrets.token_hex(16)
    state = dict(profile=p.model_dump(), cart={}, orders={})
    try:
        with db() as c:
            c.execute(
                "INSERT INTO accounts(token,username,salt,password,state) VALUES (%s,%s,%s,%s,%s)",
                (
                    digest(t),
                    user.username if user else None,
                    salt,
                    password(user.password, salt) if user else None,
                    json.dumps(state),
                ),
            )
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Username taken")
    return {"token": t}


@app.post("/api/eval/token")
def token(profile: Profile):
    return create(profile)


@app.post("/api/signup")
def signup(user: Signup):
    return create(user.profile, user)


@app.post("/api/login")
def login(user: Login):
    with db() as c:
        row = c.execute(
            "SELECT salt,password FROM accounts WHERE username=%s", (user.username,)
        ).fetchone()
        if not row or not hmac.compare_digest(password(user.password, row[0]), row[1]):
            raise HTTPException(401, "Invalid credentials")
        t = secrets.token_urlsafe(32)
        c.execute(
            "UPDATE accounts SET token=%s, expires_at=now()+interval '24 hours' WHERE username=%s",
            (digest(t), user.username),
        )
        return {"token": t}


from collections import OrderedDict
from fastapi.exceptions import RequestValidationError

attempts = OrderedDict()


def throttled(path, host):
    key = (path, host)
    now = time.monotonic()
    recent = [x for x in attempts.pop(key, []) if now - x < 60]
    limit = {"/api/login": 15, "/api/signup": 15, "/api/transcribe": 20}.get(path, 180)
    blocked = len(recent) >= limit
    if not blocked:
        recent.append(now)
    attempts[key] = recent
    if len(attempts) > 4096:
        attempts.popitem(last=False)
    return blocked


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    error = exc.errors()[0]
    field = error["loc"][-1]
    detail = {
        "lat": "Latitude must be between −90 and 90. Enter postal codes in the PIN code field.",
        "lng": "Longitude must be between −180 and 180. Enter postal codes in the PIN code field.",
        "address": "Keep the delivery address and PIN code within 250 characters.",
        "budget": "Enter a whole rupee limit between 1 and 1,000,000.",
        "username": "Enter a username of 3 to 80 characters.",
        "password": "Enter a password of 8 to 128 characters.",
    }.get(field, "Check the required fields and try again.")
    if "outside the selected city" in error["msg"]:
        detail = "The GPS location is outside the selected city. Change the city or clear GPS coordinates."
    elif "coordinate pair" in error["msg"]:
        detail = "Choose a supported city and allergens. Enter both GPS coordinates or leave both blank."
    return JSONResponse({"detail": detail}, 422)


@app.middleware("http")
async def auth(request: Request, call_next):
    path = request.url.path
    origin = request.headers.get("origin")
    if origin and origin not in (
        public or None,
        "http://" + request.headers.get("host", ""),
    ):
        return JSONResponse({"detail": "Origin not allowed"}, 403)
    if public and origin and origin != public:
        return JSONResponse({"detail": "Origin not allowed"}, 403)
    if path.startswith(("/api/", "/mcp")):
        size = request.headers.get("content-length")
        maximum = (
            MAX_BYTES
            if path == "/api/transcribe"
            else (262144 if path.startswith("/mcp") else 16384)
        )
        if size and (not size.isdecimal() or len(size) > 10 or int(size) > maximum):
            return JSONResponse({"detail": "Request too large"}, 413)
    if request.method == "POST" and path in (
        "/api/login",
        "/api/signup",
        "/api/eval/token",
        "/api/transcribe",
        "/api/chat",
        "/api/group",
        "/api/group/join",
        "/mcp",
    ):
        if throttled(path, request.client.host if request.client else "unknown"):
            return JSONResponse(
                {"detail": "Please retry in a minute."},
                429,
                headers={"Retry-After": "60"},
            )
    if (
        path.startswith("/mcp")
        or path.startswith("/api/")
        and path not in ("/api/login", "/api/signup", "/api/eval/token")
    ):
        scheme, _, t = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not t or len(t) > 256:
            return JSONResponse(
                {"detail": "Invalid bearer"},
                401,
                headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
            )
        key = digest(t)
        with db() as c:
            if (
                scheme.lower() != "bearer"
                or not c.execute(
                    "SELECT 1 FROM accounts WHERE token=%s AND expires_at>now()", (key,)
                ).fetchone()
            ):
                return JSONResponse(
                    {"detail": "Invalid bearer"},
                    401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
        identity.set(key)
    response = await call_next(request)
    if path.startswith(("/api/", "/mcp")):
        response.headers["Cache-Control"] = "no-store"
    response.headers["Permissions-Policy"] = (
        "camera=(), microphone=(self), geolocation=(self)"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    )
    if public:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@contextlib.contextmanager
def transaction():
    with db() as c:
        key = identity.get()
        row = c.execute(
            "SELECT state FROM accounts WHERE token=%s AND expires_at>now() FOR UPDATE",
            (key,),
        ).fetchone()
        if not row:
            raise HTTPException(401)
        use_official_catalogue(row[0])
        yield row[0]
        c.execute(
            "UPDATE accounts SET state=%s WHERE token=%s AND expires_at>now()",
            (json.dumps(row[0]), key),
        )


def invoke(tool, **args):
    if active_state.get() is not None:
        return run(active_state.get(), tool, **args)
    with transaction() as s:
        return run(s, tool, **args)


@mcp.tool()
def search_restaurants(
    query: str = "",
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    veg: bool = False,
    veg_type: Literal["veg", "egg", "nonveg"] | None = None,
    min_price: int = 0,
    max_price: int = 1000000,
    max_eta: int | None = None,
) -> Search:
    """Find open restaurants in your city by name, cuisine and rating."""
    return invoke("search_restaurants", **locals())


@mcp.tool()
def get_menu(
    restaurant_id: str,
    query: str = "",
    max_price: int = 1000000,
    min_price: int = 0,
    veg: bool = False,
    veg_type: Literal["veg", "egg", "nonveg"] | None = None,
    min_rating: float = 0,
    max_eta: int | None = None,
) -> Menu:
    """List profile-compatible dishes with price and arrival minutes."""
    return invoke("get_menu", **locals())


@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1) -> Cart:
    """Add a positive quantity to this user's cart."""
    return invoke("add_to_cart", **locals())


@mcp.tool()
def set_quantity(dish_id: str, quantity: int) -> Cart:
    """Replace quantity, or remove with zero."""
    return invoke("set_quantity", **locals())


@mcp.tool()
def clear_cart() -> Cart:
    return invoke("clear_cart")


@mcp.tool()
def view_cart() -> Cart:
    return invoke("view_cart")


@mcp.tool()
def preview_order() -> Preview:
    """Review total and obtain a five-minute confirmation ID."""
    return invoke("preview_order")


@mcp.tool()
def place_order(confirmation_id: str) -> Checkout:
    """Only after explicit consent. Stage 2 requires new consent above INR 2000."""
    return invoke("place_order", **locals())


@mcp.tool()
def track_order(order_id: str) -> Order:
    return invoke("track_order", **locals())


@mcp.tool()
def cancel_order(order_id: str) -> Order:
    """Cancel during the first minute."""
    return invoke("cancel_order", **locals())


app.router.routes.extend(transport.routes)


@app.get("/api/cart")
def current_cart():
    try:
        return view_cart()
    except ValueError as exc:
        raise HTTPException(409, str(exc))


@app.get("/api/restaurants")
def restaurants(
    query: str = "",
    city: str = "",
    cuisine: str = "",
    min_rating: float = 0,
    veg: bool = False,
    min_price: int = 0,
    max_price: int = 1000000,
    max_eta: int | None = None,
):
    return search_restaurants(**locals())


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(restaurant_id: str):
    try:
        return get_menu(restaurant_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))


@app.get("/api/profile")
def profile():
    with transaction() as s:
        return s["profile"]


@app.put("/api/profile")
def update(p: Profile):
    with transaction() as s:
        s.update(
            profile=p.model_dump(),
            cart={},
            pending=None,
        )
        s.pop("group", None)
        s.pop("constraints", None)
        s.pop("options", None)
        s.pop("remaining", None)
        return s["profile"]


@app.get("/api/orders/{order_id}/events")
async def watch_order(order_id: str):
    async def events():
        last = None
        while True:
            try:
                order = await anyio.to_thread.run_sync(track_order, order_id)
            except (ValueError, HTTPException):
                return
            if order["status"] != last:
                last = order["status"]
                yield "data: " + json.dumps(order) + "\n\n"
            else:
                yield ": keepalive\n\n"
            if last in ("DELIVERED", "CANCELLED"):
                return
            await anyio.sleep(4)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


import time
from commerce import D, R, allowed, quote, use_official_catalogue


@app.post("/api/group")
def invite():
    with transaction() as s:
        if not s["cart"]:
            raise HTTPException(409, "Start a cart before inviting friends.")
        code = secrets.token_urlsafe(32)
        s["group"] = {
            "hash": digest(code),
            "expires": time.time() + 1800,
            "restaurant": D[next(iter(s["cart"]))]["restaurant_id"],
        }
        return {"code": code}


@app.delete("/api/group")
def revoke():
    with transaction() as s:
        s.pop("group", None)
    return {"closed": True}


class Join(BaseModel):
    code: str = Field(min_length=32, max_length=80)
    dish_id: str | None = None


@app.post("/api/group/join")
def join(payload: Join):
    # Guests can add one item at a time, never view private host details or check out.
    with db() as c:
        guest = c.execute(
            "SELECT state FROM accounts WHERE token=%s AND expires_at>now()",
            (identity.get(),),
        ).fetchone()
        row = c.execute(
            "SELECT token,state FROM accounts WHERE state->'group'->>'hash'=%s AND expires_at>now() FOR UPDATE",
            (digest(payload.code),),
        ).fetchone()
        if not guest or not row or row[1]["group"]["expires"] <= time.time():
            raise HTTPException(404, "Invite expired or closed.")
        owner, s = row
        if owner == identity.get():
            raise HTTPException(
                409, "Open this invitation with a separate guest profile."
            )
        g = guest[0].get("constraints", guest[0]["profile"])
        rid = s["group"]["restaurant"]
        if rid not in R:
            raise HTTPException(404, "This invitation has expired.")
        if not s["cart"] or R[rid]["city"] != g["city"] or not R[rid]["is_open"]:
            raise HTTPException(409, "Choose the same delivery city as the host.")
        dishes = []
        for d in run(s, "get_menu", restaurant_id=rid)["dishes"]:
            if (
                not allowed(d, g)
                or (
                    g.get("meat_only", g["diet"] == "nonveg")
                    and d["veg_type"] != "nonveg"
                )
                or not allowed(d, guest[0]["profile"])
                or d["price"] > g["budget"]
            ):
                continue
            candidate = s["cart"].copy()
            candidate[d["id"]] = candidate.get(d["id"], 0) + 1
            try:
                quote(s, candidate)
            except ValueError:
                continue
            dishes.append(d)
        if payload.dish_id:
            if not any(d["id"] == payload.dish_id for d in dishes):
                raise HTTPException(409, "Item unavailable or exceeds the cart limit.")
            run(s, "add_to_cart", dish_id=payload.dish_id, quantity=1)
            s.pop("options", None)
            s.pop("remaining", None)
            c.execute(
                "UPDATE accounts SET state=%s WHERE token=%s AND expires_at>now()",
                (json.dumps(s), owner),
            )
            return {"added": payload.dish_id}
        return {"restaurant": R[rid]["name"], "dishes": dishes}


from speech import transcribe, MAX_BYTES


@app.post("/api/transcribe")
async def voice(request: Request, language: Literal["en", "hi", "auto"] = "en"):
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, "Recording exceeds 45 seconds.")
        audio.extend(chunk)
    return await anyio.to_thread.run_sync(transcribe, bytes(audio), language)


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@app.get("/api/food-choices")
def food_choices():
    from discovery import base

    with transaction() as s:
        names = set()
        for restaurant in run(s, "search_restaurants")["restaurants"]:
            for dish in run(s, "get_menu", restaurant_id=restaurant["id"])["dishes"]:
                if allowed(dish, s["profile"]):
                    names.add(base(dish))
        return {"choices": sorted(names)}


@app.post("/api/chat")
def chat(message: Message):
    def events():
        try:
            with transaction() as s:
                try:
                    for event in respond(s, message.text, dispatch):
                        if "tool" in event:
                            yield json.dumps(event) + "\n"
                        else:
                            final = event
                except ValueError as e:
                    s["pending"] = None
                    final = dict(kind="blocked", message=str(e))
            final["excluded"] = s["profile"]["allergens"]
            for i in range(0, len(final["message"]), 24):
                yield json.dumps({"delta": final["message"][i : i + 24]}) + "\n"
            yield json.dumps(final) + "\n"
        except ValueError as e:
            yield json.dumps(dict(kind="blocked", message=str(e))) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


if os.path.isdir("dist"):
    app.mount("/", StaticFiles(directory="dist", html=True))
