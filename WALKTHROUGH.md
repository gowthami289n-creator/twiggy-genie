# 20-minute walkthrough

Start a Bengaluru veg demo with ₹500 and no exclusions. Search for Chaat Hub 1, open Get menu and add the ₹343 dish D0001. View cart, preview the order and confirm to place it. Track the order and cancel within the first minute. Explain why a real Bengaluru restaurant may be absent from this limited sample.

Practice once with a timer. Keep the local app, commerce.py, server.py, test_live.py and results.json open. Use demo profiles only.

| Time | Show and explain |
|---|---|
| 0–2 min | “I built a simulated ordering assistant. It can suggest a meal, but the server decides whether that meal is allowed.” Show the six original files. Explain how matching CSV and JSON caught potential import errors. |
| 2–5 min | Start a Bengaluru vegetarian demo at ₹500. Ask “spicy food under 300”. Expand the trace. React submits the message, FastAPI streams operations, and the final card shows quantity, ETA and price. Ask “make it two”. Explain why the total changes and the old approval disappears. |
| 5–7 min | Confirm once, then cancel within a minute. Track it. “PostgreSQL keeps the cart and orders for this account. The server derives ownership from the bearer, so a caller cannot pick a different user ID.” |
| 7–10 min | Open test_live.py. Point to token creation, SDK initialization and list_tools. Explain that MCP describes named functions and their arguments so an independent client can order. Show how the second account fails to track the first account’s order. |
| 10–13 min | Open quote and run in commerce.py. Trace seven portions of D0001. Seven times ₹343 is ₹2,401. With a ₹5,000 profile, the first approval returns stage 2. A new approval places the order. With ₹400 the quantity is blocked immediately. Explain expiry, replay and the row lock. |
| 13–15 min | Start a fresh demo. “Make it two” needs clarification. Compare with the earlier edit. Show R007 in the raw file and how its description is excluded. Explain why allergy and diet checks happen even when a caller bypasses chat. |
| 15–18 min | Show the measured results and five failures. Use the Pune case below. Explain what the tests actually cover and why model cost is zero. |
| 18–20 min | Describe the deployment plan, remaining language and address limitations and improvements. Finish by showing both check.command summaries. Leave room for questions. |

## Practice answers

**Why does confirmation live in code?** A chat response can be mistaken or repeated. The database remembers exactly what was reviewed. Changing the quantity makes the earlier approval unusable, and a second request cannot spend it again.

**How does the agent decide when to ask?** “Make it two” needs one line. Named edits resolve against the cart and check the full proposed total first. If the cart is empty or ambiguous, it asks which dish. A supported request with a feasible match can reach preview. Only a separate confirmation can place the order.

**What failed and what did you change?** Intent 5 asks for ten paneer biryanis in Pune with ₹400 available. I kept the budget block and counted this as a failure. I added a separate feasible ₹2,401 checkout test to verify the second approval without modifying the official profile. An integration test also exposed a menu response that lacked structured output. I changed the SDK return annotation to a typed dictionary and reran the client.

**What would you improve first?** I would confirm the full brief, then improve alternatives and paraphrase handling. A language model could propose structured search criteria. It would still have to use the same checkout checks.

## Rehearsal exercise

Before running the app, predict the result of “make it two” in three situations. An empty cart should prompt a question. A ₹114 item under a ₹300 cap should produce ₹228 and a fresh preview. A ₹343 item under a ₹400 cap should be blocked. Explain why each result follows from the stored cart and budget.


## Second rehearsal with the official swap example

Use a fresh Bengaluru vegetarian demo, ₹1,500 limit, avoiding peanuts. Say “paneer”, “make it two”, then “swap the paneer for something less spicy”. In the verified run Kadai Paneer at 4/5 became Chole Bhature at 3/5, with two portions. Check the live cart and review the new amount. Say “yes”. Wait 15–20 seconds for ACCEPTED, then cancel before one minute. Explain that simulated time drives the status and the browser receives updates. The server independently checks every new quote before any order is placed.

## Extra demo for judges

1. In Bengaluru choose eggetarian, ₹1,500. Type “ice cream with the allergy of gluten, shellfish and peanut”. Verify the three exclusions and inspect the dessert alternatives. Explain why a dish absent from the seed files cannot be sold.
2. Ask “mujhe do masala dosa aur ek idli chahiye”. Select a combination. Show its separate quantities and combined total. Confirm only after reviewing.
3. For group ordering, start a fresh cart. Create an invite and open it in a second tab. Start another demo in the same city with a separate profile. Add one item, return to the host tab, review the new cart and confirm. Explain why the old confirmation no longer works.
4. Try “Suggest for now”. Explain that the clock uses India time. Tap the mic next to Send, speak, then tap Stop. Review the local transcript before sending.


## Show the on-device tool

Use a fresh Bengaluru vegetarian profile with ₹500. Ask “I fancy a crispy fermented crepe stuffed with potatoes”. Open the trace and look for findFood, restaurant search and menu calls. Explain that the model chooses a search term within a constrained list. Only server code can authorize a purchase. Describe how letting it handle direct lunch requests lost six passes and how routing those through the ordinary checkout flow recovered them. Show the Pune budget conflict and explain why ten portions at ₹40 each cannot be fulfilled from these menus.

## Timed practice

Double-click rehearse.command. Speak each answer, then press Return to check your pace. For multi-edit use a fresh ₹5,000 Bengaluru veg profile without allergies. Send “add D0001”, “add D0005”, “make dosa two and idli three”, then “remove idli”. The remaining total is ₹686. A new preview invalidates the prior approval.

## Judge follow-up practice

1. Why did the model fail on a longer phrase? The small local model returned no accepted tool call. Show the eligibility check and how a failed model response falls back without issuing an order.
2. Why is 64 different from 35? The 64 tests check implementation behaviour, including safe refusals. The 35 successful tasks are measured separately across 40 supplied requests.
3. Could a judge test the endpoint from another machine? The verified endpoint is local. Demonstrate Inspector locally and only claim remote access after checking a live HTTPS URL.
