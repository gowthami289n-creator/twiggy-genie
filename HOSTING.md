# Hosting Twiggy Genie

Render runs the Docker image in Oregon with a pooled TLS connection to Neon in the same region. Both use free plans. Cold starts may delay the first request.

## Staging configuration

1. Use a dedicated PostgreSQL database with TLS, backups and a private role. The application currently creates the accounts table and adds expires_at on startup. Review the migration with a backup and move it to a migration job before removing DDL privileges.
2. Supply DATABASE_URL as a runtime secret and TWIGGY_PUBLIC_ORIGIN as the single exact HTTPS origin without a trailing slash or port. Terminate TLS at a trusted proxy preserving the Host, Origin, Authorization and MCP headers. Disable response buffering for streaming. Set body limits and distributed rate limits at the edge. The application ignores forwarded headers, so the local rate limit may treat all proxied users as one client.
3. Mount the original data folder read-only at /app/data, readable by UID 10001. Checksums and schema validation must pass before startup. Mount the verified speech model read-only and set TWIGGY_WHISPER_MODEL to its path. Browser audio is processed on the application server. Disclose this before collecting any hosted audio.
4. Optional Linux inference uses a tool-capable Ollama model already provisioned in the same private network namespace at 127.0.0.1:11434. Set TWIGGY_OLLAMA_MODEL to its installed name. Only an eligible menu phrase from findFood is accepted. No external fallback, ordering capability or bearer is supplied. A real Qwen3 0.6B local smoke test returned two eligible tool calls across three prompts. Linux inference remains unverified. Verify actual inference, response times, model licensing and resources before enabling. Without a model the ordinary dialogue rules remain available.
5. Deploy one instance first. Check /healthz, UI assets, login, logout and the actual microphone over HTTPS. For a disposable staging database use BASE=https://YOUR-HOST python -m pytest -q and python evaluate.py https://YOUR-HOST. Test MCP Inspector with a fresh evaluation token. Follow SECURITY.md. Remove synthetic accounts under an agreed retention policy. Roll back to the prior image if auth, streaming or ordering regresses.

## Rehearsed locally

With the project environment and DATABASE_URL set, run python tls_check.py. It starts a separate HTTPS process on 127.0.0.1:18766, trusts a temporary certificate only in its own client, checks missing authorization, exercises all eight tools and cancels the simulated order. It shuts down and removes the temporary certificate and key. This does not test public DNS, a hosting proxy or internet reachability.

## Render setup

Use the public repository as a Docker web service. Select Free and Oregon. Set DATABASE_URL to the private Neon pooled connection and TWIGGY_DATA_ZIP_URL to the organizer’s original HTTPS zip. The loader checks six file digests before writing. Render supplies RENDER_EXTERNAL_HOSTNAME. Set the health path to /healthz. The blueprint expects an external database. Check quota and expiry separately. Public Git URL deployments require a manual redeploy after source changes.

Set BASE to the HTTPS origin and INSPECTOR to the installed MCP Inspector executable. Run python inspector_check.py to list tools and fetch a menu. Run python evaluate.py "$BASE" from a checkout containing the original data. This writes results.json, so preserve earlier results first.
