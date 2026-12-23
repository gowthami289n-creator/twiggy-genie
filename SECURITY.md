# Competition demo security review

Use synthetic profiles only. This review covers code, dependency advisories and functional tests. It does not certify the service for real commerce.

The revision adds declared request length limits, group-route throttling, an early bearer format check and a browser permissions policy. Server-side checks restrict the on-device model’s menu to the account. Its only UI action is a user-reviewed search. The optional browser speech service may process audio off-device.

The registry audit reported no npm vulnerabilities. All 47 pinned Python versions returned no active advisories in the PyPI version lookup. A pattern check of the first four public commits found no matching private keys, common access keys or non-example database URLs. These point-in-time checks do not detect all vulnerabilities or secrets.

## Controls checked

The app hashes random bearers and uses salted scrypt for login. A new login rotates the token. The authenticated account owns the cart and order history. The server locks its row and rechecks the current quote, availability and expiring confirmation before checkout. The language helper has no payment or order operation and receives no database credentials. Restaurant descriptions are excluded. Default speech is processed in memory on the application server.

This revision limits login, signup, evaluation-token creation and transcription by client IP within one worker. Validation responses omit rejected secrets. API and MCP responses request no storage. The app denies framing and disables referrers and MIME sniffing. Local tests check sensitive validation responses, isolation and checkout safeguards.

## Remaining production work

- Use HTTPS with an explicit allowed host and origin list. Configure trusted proxies, streaming support, request-size limits and shared rate limits for all routes, including chat and MCP. Retest MCP with the deployed hostname.
- Verify 24-hour bearer expiry and logout revocation on staging. Keep public evaluation accounts separate from real accounts, expire test data, limit account creation and redact addresses, tokens, pins and transcripts from logs. Restrict access to database backups.
- Add cancellation and resource limits for speech, inference and streaming connections. Model inference can hold an account lock. The current in-memory limiter resets on restart and is not shared by workers.
- Audit pinned dependencies and repository history before publication. Exclude private environment files, recordings, local database, model binaries and credentials. Verify redistribution terms for supplied data.
- Repeat real-browser microphone, privacy, invitation, checkout concurrency and full evaluation checks on the intended host. Confirm the inference backend there. Obtain explicit approval before creating a public repository or deploying.
