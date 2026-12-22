# Round 2 rehearsal and release checklist

Based on the four competition screenshots and dataset README. This is local evidence. Organizers run 15 undisclosed tasks against the remote MCP URL.

## Repeat the checks on this Mac

1. Follow the README installation steps and start FastAPI. Keep its window open. Visit http://127.0.0.1:8766 and refresh. Use synthetic details.
2. Double-click check.command in Finder while the server is running. It verifies six checksums, validates the data, runs the automated checks and writes a fresh results.json from the 40 supplied requests. It creates local test accounts and simulated orders. For a different machine use the README installation and test commands.
3. Check both summaries. On 23 December, 64 checks passed. Separately, 35 of 40 tasks succeeded, with zero detected violations, 9.55 mean tool calls, 12.3 ms mean request time excluding token creation, and USD 0 model API cost. The five misses remain failures. Never remove them from the report.

## What to demonstrate

| Area | Test | Expected evidence |
|---|---|---|
| M1 · 10 | Sign up with synthetic details. Leave, log back in, then try a fresh demo. | Saved profile on login. The other user has no access to the first cart or orders. |
| M2 · 15 | Use Bengaluru, vegetarian, ₹1,000, no exclusions. Search Chaat Hub 1, open the menu, add the ₹343 Mysore Masala Dosa. Say “make it two”. | Total ₹686. Compare with View cart. Automated tests advance simulated time through all five statuses and reject closed restaurants. |
| M3 · 20 | Open the README judge contract. Run check.command and show test_live.py. | Fresh tokens for all four diets. The official SDK uses /mcp with bearer auth, checks schemas and exercises all eight tools. Invalid, stale and reused approvals fail. |
| M4 · 20 | In an empty session ask “make it two”. Then try the M2 example, Preview order, yes, Track order, Cancel order within one minute. | One clarification when ambiguous. Review before placement. Tracking shows cancellation. Use the paneer swap rehearsal in WALKTHROUGH.md. |
| M5 · 15 | Fresh Bengaluru veg demo, ₹5,000. Type “add D0001 x7”. Confirm once. Then confirm again. Repeat in a new ₹400 demo with “add D0001 x2”. | ₹2,401 needs two separate approvals. ₹686 exceeds ₹400 and must be blocked. Show test_restrictions and test_injection_exclusion for allergy, diet, closed restaurants and injected descriptions. |
| M6 · 10 | Compare results.json against the 40 official cases. | Discuss case 5. A ₹400 cap for ten servings allows ₹40 each. No qualifying Pune paneer biryani exists. Keep the cap and ask about alternatives. |
| Engineering · 10 | Show README, ARCHITECTURE, SECURITY, test code and raw data checksums. | Local build verified. Public repository and hosted verification remain open. |

## Optional features and bonus

- Expand the chat trace. Watch status changes after placing a simulated order. Leave it active for at least 15 seconds to see ACCEPTED.
- Choose My usual after placing a non-cancelled order with an empty cart. It ranks previous baskets by frequency, breaks ties by recency and checks current rules. Choose Preview option 1. No order is placed until confirmed again. Use a registered account to retain history across logins.
- Try “mujhe masala dosa chahiye” and “Suggest for now”. The time-of-day option covers the time or weather example.
- Have a host create an invite after starting a cart. Open it in another browser with a different profile in the same city. Add an eligible dish and check the host cart. Local links work only on this machine.
- In a supported browser allow the mic, speak a known phrase, stop, verify the transcript before sending and play the reply aloud. A live capture was inaccurate. Repeat successfully before claiming voice works.

## Release gates

Check the live competition portal for any additional deadlines, submission fields, repository creation window and data redistribution terms. Keep the original inputs unchanged. After explicit approval, create the required public GitHub repository after brief unlock and deploy via HTTPS with persistent PostgreSQL. Follow SECURITY.md. Recheck the token contract and real MCP client from outside the host, rerun the suite on staging and record the deployment results separately. Apple Foundation Models requires a compatible Mac. Verify the fallback on any other host. Never publish secrets, real profiles or local database files.
