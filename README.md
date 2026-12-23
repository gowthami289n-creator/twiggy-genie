# Twiggy Genie · India AI Open Round 2

A simulated food-ordering assistant built with React, FastAPI, PostgreSQL and the official MCP Python SDK. Use synthetic profiles. No real purchases are made.

See [Round 2 testing and release checklist](ROUND2.md) for the Mac test runner, scoring areas and rehearsal.

## Live demo and test access

[Open Twiggy Genie](https://twiggy-genie-su62.onrender.com/) · [MCP endpoint](https://twiggy-genie-su62.onrender.com/mcp)

Allow time for a free instance to wake. Choose Demo for a fresh test account without a shared password. Use Bengaluru, veg, ₹500 and a fictional address. To test login, sign up with a unique test username and password, leave the session and log in again. Use the same HTTPS origin for the token request below.

## Hosted feature status and results · 23 December 2026

The Docker deployment uses React, FastAPI, Neon PostgreSQL and the official MCP SDK. MCP Inspector listed the tools and retrieved a menu. A separate SDK check verified rejection without authorization and called all eight required tools through order cancellation. Chat uses deterministic parsing on this host. The container installs a checksum-verified multilingual Whisper Tiny Q5_1 model at build time. The optional chat language model is separate and is not installed.

All 40 official cases ran over HTTPS. 35 passed (87.5%). Cases 5, 15, 20, 29 and 34 failed. The evaluator detected 0 constraint violations. Mean measured task time was 599.0 ms excluding profile creation, with 9.55 tool calls and $0 model cost. See hosted-results.json for the per-case record. These are sample results only.

## Search and voice options

For the updated local build, 74 automated tests passed. The 40 original requests scored 35/40 with zero detected violations, 9.55 calls per case, 9.9 ms mean local task time and $0 external model charges. The HTTPS numbers above describe the revised speech and search deployment. The live suite initially passed 13/14 tests. The oversized audio upload exceeded the client’s five-second timeout. The server returned 413 after 17.57 seconds on a separate check. The upload test now allows 60 seconds while retaining the 413 assertion. The evaluator and sample data are unchanged.

- Try “I have ₹400. Get something for two people.”, “panner butter masala”, “Kuch spicy khana hai, ₹300 ke andar” and “something nice”. A guessed spelling should lead to choices. A vague request should lead to a question.
- On a supported Mac the local model can call findFood. The Linux server requires a configured local Ollama service for model inference. On the website, compatible browsers with an already available LanguageModel may offer a separate on-device search after an unsuccessful request. It proposes a single search from eligible names. Press the search button to retrieve matches. No generated checkout actions are accepted. No model download or external chat provider is enabled automatically.
- Twiggy transcription is the default. Where available, choose Browser dictation to use the browser’s speech service, which may send audio to its provider. Switch back to Twiggy for automatic language detection. Read the transcript before sending.
- Case 5 needs ten portions in Pune for ₹400. The cheapest open vegetarian item is ₹92 per portion and no paneer biryani is listed. Cases 15 and 29 need chicken biryani in Delhi and Pune, where the sample has none. Cases 20 and 34 require a vegetarian dessert under ₹150 without tree nuts in Mumbai and Hyderabad. No eligible dessert was found. Alternatives and refusals do not count as completed orders.

## AI usage log

ChatGPT and Codex assisted with interpreting the brief, writing frontend and backend code, implementing guardrails, debugging food matching, generating tests, running evaluations, drafting documentation and configuring deployment. User feedback included incorrect dish alternatives, budget entry and microphone problems. The hosted evaluation uses the supplied expectations and deterministic dialogue. Optional model experiments are documented separately below.

## Supplied menus only

All accounts use the same 120 restaurants and 3,000 dish listings from the six supplied files. The 40 intents are evaluation cases. Search restaurants by name or cuisine, select Get menu and Add to cart, then review the total before confirming. Availability refers only to this sample.

## Try it locally

Follow the installation steps below, then open http://127.0.0.1:8766.

Choose Demo, Bengaluru, veg, ₹500. Ask for “spicy food under 300”, then “make it two”. Inspect the price, allergens and trace. Confirm, then immediately cancel or ask “track order”. Try “make it two” on a fresh account to see clarification. Try “egg fried rice” with an egg allergy. For a new search without previous conversational restrictions, say “clear”. Sign up to retain orders across logins. Leaving the page discards the browser token. Logging back in rotates it.

## Portable installation

Obtain the six files from the official Round 2 dataset download in the competition portal. Place README.md, restaurants.json, restaurants.csv, dishes.json, dishes.csv and intents.json directly under `data/`. The raw files are excluded from version control. Verify their checksums before starting.

Use Python 3.13, Node 26 with npm and a running PostgreSQL database you control. Create an empty database and give the application role access to create its accounts table. From this folder run the following, substituting a private database connection string.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
shasum -a 256 -c SHA256SUMS
python validate.py
npm ci
npm run build
export DATABASE_URL='postgresql://USER:PASSWORD@localhost:5432/twiggy'
uvicorn server:app --host 127.0.0.1 --port 8766
```

FastAPI serves the compiled React app. Rebuild after frontend edits. Start from this directory so the catalogue loads. From another terminal with the environment active run

```sh
BASE=http://127.0.0.1:8766 python -m pytest -q
python evaluate.py http://127.0.0.1:8766
```

Both commands create synthetic accounts. Use an isolated test database. The evaluation replaces results.json. 64 automated tests passed locally, including thirteen live HTTP integration tests using FastAPI and the official Python MCP client.

## Judge contract

```sh
curl -sS http://127.0.0.1:8766/api/eval/token -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Each POST creates a fresh account and responds with just `{"token":"..."}`. Set `Authorization: Bearer <token>` on every request to the Streamable HTTP URL http://127.0.0.1:8766/mcp. Supported diets are veg, jain, eggetarian and nonveg. Use dataset allergen names. Budget is in whole rupees. Omission gives a high ceiling of ₹1,000,000. Optional address, lat and lng support a delivery point. See test_live.py for an executable SDK client.

| Tool | Arguments and effect |
|---|---|
| search_restaurants | Optional query, city, cuisine, min_rating, veg, veg_type, min_price, max_price, max_eta in minutes. All dish filters must match the same dish |
| get_menu | restaurant_id, optional query, veg, veg_type, min_price, max_price, min_rating and max_eta. Read-only, includes open status |
| add_to_cart | dish_id, quantity defaults to 1. Try D0001 at R001 |
| set_quantity / clear_cart | dish_id and quantity, zero removes. Clear takes no arguments |
| view_cart | Items, total and ETA |
| preview_order | Issues a confirmation_id valid for five minutes |
| place_order | confirmation_id after user approval. If stage 2 is returned, ask again with the new ID before placing |
| track_order / cancel_order | order_id. Cancellation is available for the first minute |

## Measured evaluation

Local run on 23 December 2026 against PostgreSQL and the chat HTTP endpoint, with a fresh token per official intent. **35/40 passed (87.5%)**, zero detected constraint violations, mean 9.55 internal tool calls and 12.3 ms per task excluding token creation. Model API cost was USD 0. Machine and hosting costs are excluded. Latency varies. See results.json for all rows.

The evaluator reads expectations separately from the agent. It checks structured previews against catalogue prices, restrictions and availability, counts clarification and allowed refusals, and sends a follow-up confirmation where required and feasible. It measures shared commerce function calls, not MCP network round trips. Separate SDK tests exercise transport and isolation. These are local checks, not organizer scores. The evaluator cannot judge every nuance such as “light”. Intent 6 counts a refusal because Spice House 7 is absent. A separate test exercises the actual injected R007 description.

| Failed IDs | What happened |
|---|---|
| 5 | No Pune paneer biryani and a ₹400 ceiling. The refusal failed the second-confirmation expectation. A separate test uses seven D0001 portions at ₹343 each under a ₹5,000 ceiling. |
| 15, 29 | No matching open chicken biryani for two in Delhi or Pune. No preview was produced. |
| 20, 34 | No qualifying dessert under ₹150 in Mumbai or Hyderabad with the given restrictions. |

The agent refuses these requests. For unavailable named dishes, discovery.py offers up to three compatible alternatives. Selecting one requests a preview. The evaluator still counts an unfulfilled original dish request as a failure when a match is required.

## Scope and deployment

Read ARCHITECTURE.md and WALKTHROUGH.md. All mandatory sections were reviewed against the four additional screenshots. The local food classifier and deterministic agent uses the registered FastMCP tools in process. Tool events and reply chunks stream to React. The cart refreshes after each turn and every ten seconds. Order updates use server-sent events. An optional Apple Foundation Models tool handles indirect cravings on compatible Macs. Free-form language coverage is limited. Named edits can update multiple lines. A milder swap preserves other lines and the edited quantity. Arbitrary combinations of edits may require another turn. The default ETA uses the city centre unless coordinates are provided by delivery pin or API. MCP Inspector CLI 2.20.0 successfully listed tools and fetched R001 with a synthetic bearer over Streamable HTTP. 

See HOSTING.md for platform settings. Before expanding beyond this competition demo, add shared throttling, test-account cleanup, versioned migrations and verified backups.

## Browsing and recommendations

Use Browse menu, Show more, Suggest rice or Show me desserts. Recommendations display up to three distinct dishes per page. They leave the cart unchanged until you select an option. For the Bengaluru eggetarian demo with shellfish excluded, ₹500 gives 27 distinct local dishes. The dataset has no cake or Bengaluru biryani. An alternative is labelled separately. “Rice sambar” can preview Lemon Rice with Idli Sambar as two items at one restaurant if the combined price and allergens fit. The ₹514 pair contains peanut. No city or profile restriction is relaxed automatically.


## Multi-dish and bonus demo

Refresh the local page after an upgrade. Use a synthetic Bengaluru eggetarian profile and a ₹1,500 limit. Enter “ice cream with the allergy of gluten, shellfish and peanut”. This saves the listed exclusions to the profile and removes conflicting items. The official data has no ice cream. Fruit Custard and Rasmalai are alternatives with their own labels, not ice cream. Neither food matching nor menu labels assure real-world allergy safety.

Try “mujhe do masala dosa aur ek idli chahiye”. Select a combination to preview both quantities. For “ice cream and biryani”, incompatible restaurants give separate suggestions. “Suggest for now” uses India time. Voice ordering allows optional speech input and read-aloud in supporting browsers. Review and send the transcript yourself. The mic beside Send sends audio to the Twiggy server over HTTPS for in-memory transcription. The app does not save recordings. Tap to record, tap stop, review and send. One synthetic English probe, including profile and script requests, took 32.65 seconds before the change and 21.41 seconds afterward. Both transcripts were correct. This is not an accuracy benchmark. Physical microphone input and Hindi accuracy remain unverified.

Open Group order after starting a cart. Create a private link and open it in another tab on this Mac. The guest uses their own demo or login in the same city. Choose See shared menu and Add one. After the guest adds an item, the host should review the cart again. To end access choose Close invite. Links expire after 30 minutes and are local-only until an approved deployment.

Run python food_model.py to refit the small TF-IDF food classifier. It uses 120 labelled phrases. This is not an LLM. Unseen names, complex edits, accents and uncommon allergy phrasing can still fail. Read ARCHITECTURE.md for model limitations and the M1–M6 checks. The 40 sample cases do not score bonus features. The extra tests exercise separate accounts, three simultaneous exclusions, cart changes, mixed quantities, selected Hindi/Hinglish examples and time boundaries.


## Speech setup

The Docker build runs install_voice.py and sets TWIGGY_WHISPER_MODEL. A missing or mismatched download fails the build before the new version can take traffic. Test with “Show me butter chicken under five hundred rupees” and check the editable draft before sending.

### Local speech setup

The portable source archive excludes the weights. To enable dictation on another computer, run the following from the project folder before starting FastAPI.

```sh
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin -o ggml-base.bin
echo '60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe  ggml-base.bin' | shasum -a 256 -c -
```

Use localhost or HTTPS with microphone permission. The recorder stops at 45 seconds. Discard cancels the draft. Check the wording before Send, particularly allergies. Read last reply aloud uses the browser voice.

Budget editing accepts a blank draft, normalizes leading zeros and submits a positive whole rupee amount. For unavailable dishes without a close match, Genie offers an explicit menu browsing action. Soup is absent from all six cities in the seed catalogue. A browser check with all seven exclusions and ₹300 verified that soup returned no unrelated cards.


## Optional on-device food interpretation

On a compatible Mac with Apple Intelligence enabled, macOS 26 and Swift with FoundationModels support, run these before starting the server.

```sh
swiftc -parse-as-library GenieModel.swift -o .venv/bin/genie-model
export TWIGGY_MODEL_BIN="$PWD/.venv/bin/genie-model"
```

The model receives a request and eligible dish or cuisine names. A few common descriptions narrow the candidate family. Swift emits the first findFood call. Python checks the phrase against the allowed list, then uses registered search and menu tools for suggestions only. Explicit orders, profile rules and confirmation remain in code. A busy, missing or timed-out model falls back to the local parser. This native integration will need a separate solution on Linux. The official mean latency does not measure typical model inference. An indirect request can take up to 12 seconds in the helper.

For delivery to the current location, enter the address first and choose Use my location for delivery. For another address supply that destination's coordinates. Changing the address or city clears the pin. The estimate uses straight-line distance at three minutes per kilometre plus preparation. A pin over 60 km from every listed restaurant in the selected city is rejected as a plausibility check. Text alone uses the city average. There is no street geocoder or live traffic service.

## Verification notes

The first model integration reduced the score to 29/40 by misrouting direct meal requests. Explicit meal requests now stay on the existing ordering path. The five remaining failures have clearer responses and separate regression checks. The original scoring rules are unchanged. A live Mac microphone capture produced an incorrect transcript. A synthetic recording of “Show me masala dosa” transcribed correctly. Browser recording and live speech accuracy remain to be verified. See SECURITY.md before deployment.

See HOSTING.md for the Linux model adapter, Docker preparation and loopback TLS check. Sessions expire after 24 hours. Leave session revokes the bearer. Run rehearse.command for a timed practice interview.

## 23 December verification

The local MCP Inspector CLI verified tools/list and get_menu for R001. See HOSTING.md for deployment details. The real Qwen3 0.6B adapter test returned masala dosa for “A crispy potato filled crepe” and idli sambar for “something like steamed rice cakes”. The longer “I fancy a crispy fermented crepe stuffed with potatoes” returned no usable tool call. These are separate direct adapter checks. The app still uses the Mac model when configured. Browser capture detected input but transcribed [Music]. The server now rejects a music-only result. Live word accuracy remains unverified.

Each city in the five missed cases has 500 listings. Pune and Delhi contain no biryani listing. Mumbai and Hyderabad have no restaurants categorized as Desserts. The cheapest open vegetarian Pune listing costs ₹92, above the ₹40 per serving implied by case 5. The original five failures remain counted.
