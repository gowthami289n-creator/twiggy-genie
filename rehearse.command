#!/bin/zsh
set -eu
cd "${0:A:h}"
echo "Twiggy Genie · 20-minute mock interview. Keep the app open. Press Return after each answer."
start=$SECONDS
for prompt in  "0–2 | What did the organizers supply? Show how you validate both formats."  "2–5 | Show a fresh Bengaluru ₹5,000 veg cart. Add D0001 and D0005. Make dosa two and idli three. Remove idli. What stayed unchanged?"  "5–7 | Confirm the preview, track, then cancel within one minute. How do other users stay isolated?"  "7–10 | Show the eight MCP tools and fresh bearer contract. How does chat use the same operations?"  "10–13 | Add D0001 x7. Confirm once. Why has no order been placed? Explain expiry, replay and the second approval."  "13–15 | Show an ambiguous edit, an allergy conflict and the untrusted description handling."  "15–18 | Explain the five failed intents and one routing regression. What do the local tests actually measure?"  "18–20 | Explain browser voice limitations, the private hosting plan, and what is still unverified."
do
  echo "$prompt"
  read -r answer
  echo "Elapsed: $((SECONDS-start)) seconds of 1200"
done
echo "Review WALKTHROUGH.md. Use the measured numbers. Do not claim a hosted test."
