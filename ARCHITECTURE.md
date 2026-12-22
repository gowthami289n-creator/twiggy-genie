# Architecture and safety decisions

```mermaid
flowchart TD
  A[React chat and live cart] -->|HTTPS| B[FastAPI and bearer authentication]
  C[MCP client] -->|Streamable HTTP /mcp| B
  B --> D[Dialogue and clarification]
  D --> E[Shared MCP tools]
  B --> E
  E --> F[Commerce and confirmation checks]
  F --> G[(Neon PostgreSQL accounts and orders)]
  H[Validated competition menus] --> F
  B -->|Order events| A
```

## Follow one request

1. React in main.jsx collects a profile. The demo obtains a fresh bearer. Signup and login use a salted scrypt verifier. The browser stores its token in memory.
2. FastAPI in server.py hashes the bearer and resolves the account before protected routes. Login replaces the previous token. The official FastMCP Streamable HTTP routes share this check. Each database operation locks the account row with SELECT FOR UPDATE and writes its JSONB state in a transaction. Two simultaneous attempts to consume one confirmation serialize. Only the first can use it.
3. The accounts table stores token digest, unique optional username, salt, password verifier and state. State contains profile, temporary restrictions, dish quantities, pending preview and orders keyed by random ID. Each lookup starts inside the authenticated account. One row keeps a small demo atomic. Long order histories would make rewrites costly. Split orders, sessions and line items into separate tables before scaling.
4. agent.py interprets supported phrases, quantities, dish names and constraints. It asks if a quantity has no referent, searches eligible menus, ranks by rating then ETA then price and previews one choice. “Cheaper” prioritizes price. New successful searches replace the cart. “Clear” resets temporary restrictions. Explicit confirmation is a separate turn. Chat streams newline-delimited tool events, reply fragments and a final result. MCP clients invoke the same commerce operations directly.
5. commerce.py loads the immutable source files into process memory, dropping restaurant descriptions before menus or searches reach clients. validate.py checks CSV equivalence, IDs, ownership and counts. The runtime never reads intent expectations. Treat incoming data as untrusted even when its checksum matches.

## Invariants to explain

- Veg accepts veg only. Jain also requires the Jain flag. Eggetarian accepts veg and egg. Nonveg permits all categories. Any overlap with labelled allergens blocks the dish. This synthetic dataset cannot establish kitchen safety or cross-contact risk. Enter critical restrictions in the profile because free text recognition is limited.
- Checkout recomputes the complete cart using stored prices, quantities from 1 to 99, one open restaurant, matching city, diet and budget. No fees are assumed. The open flag is authoritative. Typed restrictions can tighten the profile.
- ETA is maximum preparation time plus travel at 20 km/h rounded up to whole minutes. Short distances use a latitude-adjusted planar approximation. Without coordinates, the mean restaurant position in the city is used. Address text is a label, not geocoded.
- A preview stores an unpredictable ID, expiry, full quote and stage. Cart or profile edits invalidate it. Placement checks all fields again and consumes the ID. Above ₹2,000 a second ID replaces the first before placement. A client must obtain human consent. Possession of an ID alone cannot prove that a separate human clicked.
- Order progress is calculated on read. It moves from PLACED to ACCEPTED at 15 seconds, then PREPARING at one minute, out for delivery halfway through the ETA and delivered at ETA. Cancellation is terminal. All actions are simulations.

## Assumptions and remaining risks

The local database uses a private Unix socket without TCP. The portable server expects a separate PostgreSQL connection. Accounts and orders persist until removed. Tokens currently last until login rotation. Use synthetic data only. The React profile form is for new accounts. Existing profiles can be replaced via authenticated PUT /api/profile, which clears cart and pending approval. GET /api/profile reads the profile. The agent uses one active cart per account, so separate tabs share state. Menu lookups scan a small catalogue and generate many traces. Batch matching or an indexed catalogue would reduce calls. The next language upgrade should produce typed search constraints and have no authority to issue confirmation IDs or override commerce rules.

## Round 2 review after the Bengaluru conversation

| Area | Evidence and gaps |
|---|---|
| M1 | Signup, login, profile, per-account cart and orders. The web form sets the profile on registration. Existing profile editing is API-only. |
| Commerce | Menu IDs, open status, quote, tracking and cancellation are implemented. A delivery pin enables great-circle distance. Text alone uses the restaurant centroid. |
| MCP contract | Fresh token endpoint, bearer authentication and eight named tools tested with the SDK. |
| Agent | Uses local rules and shared commerce functions. Apple Foundation Models can request a read-only food search on supported Macs. The web agent is an in-process MCP caller. It invokes the registered FastMCP tools via call_tool inside the existing user transaction, streams text and shows a live cart. |
| Guardrails | Profile constraints and confirmation IDs are enforced server-side. Natural language understanding remains limited. |
| M6 | All 40 sample requests exercised through HTTP. Alternative cards are checked for availability, price, diet and allergens. Hidden tests are unknown. |
| Submission | Local tests verified. Hosted checks pending. The additional screenshots supplied M2–M5. Inspector verified tool discovery and menu retrieval locally. |

For the Bengaluru eggetarian case, try “some good biriyani”, “chicken biriyani”, then “Sandwich”. The catalogue has zero Bengaluru biryanis and no sandwiches anywhere. The spelling is normalized before search. The discovery module ranks real options without placing anything. Choose “Option 1” to preview. A selected alternative replaces the current cart after validation. A separate confirmation is still required.


## Updated acceptance checks

- M2 — Search and menu filters cover cuisine on restaurants, rating, vegetarian status, dish price and prep plus distance. GET /api/restaurants, GET /api/restaurants/{restaurant_id}/menu and GET /api/cart read the shared commerce service. Mutations use MCP. The time-driven simulator computes PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED. Tracking recomputes elapsed time on read. The authenticated event stream checks every four seconds while subscribed.
- M3 — schemas.py defines the output fields. Checkout omits the order ID until placement. The Inspector CLI and independent Python client both worked. The SDK client exercises checkout, isolation and cancellation.
- M4 — The in-process SDK dispatch shares a locked PostgreSQL account row across a turn. An external client enters through /mcp. Chat masks confirmation IDs. If no milder dish exists at the same restaurant, the named swap keeps the original cart. Suggestions come from the local catalogue. 
- G1 and G3 — Trace, incremental text and status events are implemented. Only the most recently watched order is subscribed in a browser session. G2 ranks the signed-in user’s non-cancelled baskets by frequency and recency. My usual rechecks current prices and restrictions and requires a fresh preview. Optional features are described below.

## Food matching and multi-item recommendations

food_model.py fits a character TF-IDF nearest-neighbour model using only curated examples and dish names. Running python food_model.py rebuilds food_index.json. It learns weights for 1,502 character features from 120 labelled phrases across six categories. Neither the 40 intent expectations nor customer conversations are training inputs. A similarity cutoff of 0.42 is a heuristic, not a calibrated probability. This small classifier helps retrieve related foods. It cannot infer missing ingredients or guarantee an exact match.

language.py parses common English, Roman Hindi and selected Devanagari phrases, normalizes allergies and separates dish requests. The planner queries registered tools for the eligible restaurants and menus. It checks the combined price for up to five requested dishes at one restaurant and proposes the lowest-priced compatible variants there. If no combined order fits, it presents individual choices. An alternative requires selection, then confirmation. Profile restrictions apply in the commerce service regardless of model predictions.

Typed exclusions for supported allergens are added to the account profile. They survive clearing the cart and may remove conflicting items. Keep profiles synthetic. Catalogue labels cannot verify kitchen practices, cross-contact, unlisted ingredients or unsupported allergies. Free text can still be misunderstood. Check profile settings and preview details.

## Optional features

The composer captures audio only after a microphone click. A browser audio worklet collects mono audio. The client resamples to 16 kHz and posts at most 45 seconds to authenticated /api/transcribe. Local Whisper runs in memory on the server CPU and sends text back for review. Browser speech synthesis reads replies. It does not auto-submit or approve a purchase. The text controls work independently. India-time suggestions use four local meal periods. No weather service is contacted.

The host creates a random 30-minute invitation after adding a dish. The URL fragment carries the code and the database stores its digest. A separate authenticated guest in the same city can see compatible dishes at that restaurant and add one at a time. No host address, token or order ID is exposed. Guest profile restrictions apply to their additions. Every successful guest addition invalidates approval. The host must request a new preview. Clearing or replacing the cart, placing an order, creating a replacement link or closing an invitation invalidates the previous link. Anyone with a valid link and compatible account can contribute, so keep it private. Localhost links only work on this computer.

## Catalogue isolation

Commerce loads restaurants and dishes exclusively from the validated supplied files. On first use of a legacy demo profile, stale suggestions, invitations and confirmation state are cleared. Non-catalogue items leave the cart and affected prior orders are archived separately. The restaurant panel uses authenticated search and menu routes. Adding a dish through chat uses its official ID and requests a fresh preview.
