"""Check an authorized local or HTTPS staging endpoint with MCP Inspector CLI."""

import os, json, tempfile, subprocess
from pathlib import Path
from urllib.parse import urlsplit
import httpx

base = os.getenv("BASE", "http://127.0.0.1:8766").rstrip("/")
if base != "http://127.0.0.1:8766" and urlsplit(base).scheme != "https":
    raise ValueError("HTTPS required")
cli = os.getenv("INSPECTOR", "inspector")
with (
    httpx.Client(base_url=base, timeout=45, trust_env=False) as c,
    tempfile.TemporaryDirectory() as tmp,
):
    token = (
        c.post(
            "/api/eval/token",
            json=dict(city="Bengaluru", diet="veg", allergens=[], budget=500),
        )
        .raise_for_status()
        .json()["token"]
    )
    headers = {"Authorization": "Bearer " + token}
    try:
        config = Path(tmp) / "check.json"
        config.write_text(
            json.dumps(
                {
                    "mcpServers": {
                        "twiggy": {
                            "type": "http",
                            "url": base + "/mcp",
                            "headers": headers,
                        }
                    }
                }
            )
        )
        for method, args in [
            ("tools/list", []),
            (
                "tools/call",
                ["--tool-name", "get_menu", "--tool-arg", "restaurant_id=R001"],
            ),
        ]:
            res = subprocess.run(
                [
                    cli,
                    "--cli",
                    "--config",
                    str(config),
                    "--server",
                    "twiggy",
                    "--method",
                    method,
                    *args,
                ],
                timeout=60,
                text=True,
                capture_output=True,
            )
            if res.returncode:
                raise RuntimeError(res.stderr.replace(token, "[redacted]")[:250])
            expected = (
                "search_restaurants get_menu add_to_cart view_cart preview_order place_order track_order cancel_order".split()
                if not args
                else ["D0001"]
            )
            assert all(x in res.stdout for x in expected), method
            print("Inspector passed", method)
    finally:
        c.post("/api/logout", headers=headers)
