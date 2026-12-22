# Local security review · 22 December 2026

Keep the demo on loopback. This was a source review and local functional test, not a production sign-off.

## Controls checked

The app hashes random bearers and uses salted scrypt for login. A new login rotates the token. The authenticated account owns the cart and order history. The server locks its row and rechecks the current quote, availability and expiring confirmation before checkout. The language helper has no payment or order operation and receives no database credentials. Restaurant descriptions are excluded. Speech is processed locally.

This revision limits login, signup, evaluation-token creation and transcription by client IP within one worker. Validation responses omit rejected secrets. API and MCP responses request no storage. The app denies framing and disables referrers and MIME sniffing. Local tests check sensitive validation responses, isolation and checkout safeguards.

## Required work before public access

- Use HTTPS with an explicit allowed host and origin list. Configure trusted proxies, streaming support, request-size limits and shared rate limits for all routes, including chat and MCP. Retest MCP with the deployed hostname.
- Verify 24-hour bearer expiry and logout revocation on staging. Keep public evaluation accounts separate from real accounts, expire test data, limit account creation and redact addresses, tokens, pins and transcripts from logs. Restrict access to database backups.
- Add cancellation and resource limits for speech, inference and streaming connections. Model inference can hold an account lock. The current in-memory limiter resets on restart and is not shared by workers.
- Audit pinned dependencies and repository history before publication. Exclude private environment files, recordings, local database, model binaries and credentials. Verify redistribution terms for supplied data.
- Repeat real-browser microphone, privacy, invitation, checkout concurrency and full evaluation checks on the intended host. Confirm the inference backend there. Obtain explicit approval before creating a public repository or deploying.
