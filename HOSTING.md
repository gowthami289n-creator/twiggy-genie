# Hosting preparation · local review only

Hosted checks pending. The Docker recipe is unbuilt because Docker is unavailable on this Mac. Use a private staging environment only after permission. The build context excludes the six files, recordings, weights, local environments and credentials. Review derived files, especially food_index.json, before any public release.

## Staging configuration

1. Use a dedicated PostgreSQL database with TLS, backups and a private role. The application currently creates the accounts table and adds expires_at on startup. Review the migration with a backup and move it to a migration job before removing DDL privileges.
2. Supply DATABASE_URL as a runtime secret and TWIGGY_PUBLIC_ORIGIN as the single exact HTTPS origin without a trailing slash or port. Terminate TLS at a trusted proxy preserving the Host, Origin, Authorization and MCP headers. Disable response buffering for streaming. Set body limits and distributed rate limits at the edge. The application ignores forwarded headers, so the local rate limit may treat all proxied users as one client.
3. Mount the original data folder read-only at /app/data, readable by UID 10001. Checksums and schema validation must pass before startup. Mount the verified speech model read-only and set TWIGGY_WHISPER_MODEL to its path. Browser audio is processed on the application server. Disclose this before collecting any hosted audio.
4. Optional Linux inference uses a tool-capable Ollama model already provisioned in the same private network namespace at 127.0.0.1:11434. Set TWIGGY_OLLAMA_MODEL to its installed name. Only an eligible menu phrase from findFood is accepted. No external fallback, ordering capability or bearer is supplied. A real Qwen3 0.6B local smoke test returned two eligible tool calls across three prompts. Linux inference remains unverified. Verify actual inference, response times, model licensing and resources before enabling. Without a model the ordinary dialogue rules remain available.
5. Deploy one instance first. Check /healthz, UI assets, login, logout and the actual microphone over HTTPS. For a disposable staging database use BASE=https://YOUR-HOST python -m pytest -q and python evaluate.py https://YOUR-HOST. Test MCP Inspector with a fresh evaluation token. Follow SECURITY.md. Remove synthetic accounts under an agreed retention policy. Roll back to the prior image if auth, streaming or ordering regresses.

## Rehearsed locally

With the project environment and DATABASE_URL set, run python tls_check.py. It starts a separate HTTPS process on 127.0.0.1:18766, trusts a temporary certificate only in its own client, checks missing authorization, exercises all eight tools and cancels the simulated order. It shuts down and removes the temporary certificate and key. This does not test public DNS, a hosting proxy or internet reachability.

## Free Render candidate

The render.yaml blueprint requests free service and database plans. It needs a private source connection and a trusted HTTPS URL for a ZIP of the original six files in TWIGGY_DATA_ZIP_URL. Supply the URL through the host secret manager. The startup loader reads only the six expected names and checks every digest before writing. No source or dataset was uploaded. The service infers the HTTPS origin from RENDER_EXTERNAL_HOSTNAME. Confirm the free plan and database lifetime in the dashboard before using it. A free web container is intended for the rules-based fallback. No local Ollama or Whisper server is assumed available there.

On an authorized staging instance, set BASE to the HTTPS origin and INSPECTOR to the installed MCP Inspector executable. Run python inspector_check.py. The script creates a synthetic token and a temporary private configuration, checks the required names and D0001, and revokes its token.
