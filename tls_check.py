"""Exercise a separate, loopback-only HTTPS process with a temporary certificate."""

import asyncio, os, ssl, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def verify(cert):
    base = "https://127.0.0.1:18766"
    async with httpx.AsyncClient(
        base_url=base,
        verify=ssl.create_default_context(cafile=str(cert)),
        trust_env=False,
    ) as client:
        for _ in range(60):
            try:
                (await client.get("/healthz")).raise_for_status()
                break
            except httpx.ConnectError:
                await asyncio.sleep(0.2)
        else:
            raise RuntimeError("TLS server unavailable")
        assert (await client.post("/mcp")).status_code == 401
        r = await client.post(
            "/api/eval/token",
            json=dict(city="Bengaluru", diet="veg", budget=500, allergens=[]),
        )
        client.headers["Authorization"] = (
            "Bearer " + r.raise_for_status().json()["token"]
        )
        async with streamable_http_client(base + "/mcp", http_client=client) as (
            read,
            write,
            _,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                required = set(
                    "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
                )
                assert required <= {t.name for t in (await session.list_tools()).tools}

                async def call(tool, **args):
                    response = await session.call_tool(tool, args)
                    assert not response.isError, tool
                    return response.structuredContent

                assert (await call("search_restaurants", query="Chaat Hub 1"))[
                    "restaurants"
                ]
                assert (await call("get_menu", restaurant_id="R001"))["dishes"]
                await call("add_to_cart", dish_id="D0001")
                assert (await call("view_cart"))["total"] == 343
                preview = await call("preview_order")
                order = await call(
                    "place_order", confirmation_id=preview["confirmation_id"]
                )
                oid = order["order_id"]
                assert (await call("track_order", order_id=oid))["status"] == "PLACED"
                assert (await call("cancel_order", order_id=oid))[
                    "status"
                ] == "CANCELLED"
                print(
                    "Local HTTPS verified: certificate, unauthorized rejection, eight MCP tools."
                )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        key, cert, config = [root / name for name in ("key.pem", "cert.pem", "tls.cnf")]
        config.write_text(
            "[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n[dn]\nCN=127.0.0.1\n[ext]\nsubjectAltName=IP:127.0.0.1\nbasicConstraints=critical,CA:TRUE\n"
        )
        subprocess.run(
            [
                "openssl",
                "req",
                "-new",
                "-x509",
                "-nodes",
                "-newkey",
                "rsa:2048",
                "-days",
                "1",
                "-config",
                str(config),
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
            stderr=subprocess.PIPE,
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "server:app",
                "--host",
                "127.0.0.1",
                "--port",
                "18766",
                "--ssl-keyfile",
                str(key),
                "--ssl-certfile",
                str(cert),
                "--log-level",
                "warning",
            ],
            env={**os.environ, "TWIGGY_PUBLIC_ORIGIN": "https://127.0.0.1"},
        )
        try:
            asyncio.run(verify(cert))
        finally:
            proc.terminate()
            proc.wait(timeout=10)
