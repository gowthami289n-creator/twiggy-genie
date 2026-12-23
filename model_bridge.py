"""Optional local model. Only catalogue search phrases cross this boundary."""

import os, subprocess, re, httpx
from threading import BoundedSemaphore
from commerce import D, R, allowed

slot = BoundedSemaphore(1)
names = {d["name"].split(" (")[0].lower() for d in D.values()}
cuisines = {r["cuisine"].lower() for r in R.values()}


def interpret(text, profile):
    choices = set()
    for dish in D.values():
        r = R[dish["restaurant_id"]]
        if (
            r["city"] == profile["city"]
            and r["is_open"]
            and allowed(dish, profile)
            and (not profile.get("meat_only") or dish["veg_type"] == "nonveg")
            and dish["price"] <= profile["budget"]
        ):
            choices.update([dish["name"].split(" (")[0].lower(), r["cuisine"].lower()])
    # Bound common ambiguous descriptions to the right family before model selection.
    for pattern, family in [
        (r"\bcrepes?\b", "dosa"),
        (r"\bsteamed rice cakes?\b", "idli"),
        (r"\bflatbreads?\b", "paratha"),
    ]:
        if re.search(pattern, text, re.I):
            choices = {name for name in choices if family in name}
            break
    if not choices:
        return None
    exe = os.getenv("TWIGGY_MODEL_BIN")
    model = os.getenv("TWIGGY_OLLAMA_MODEL")
    if not (exe or model) or not slot.acquire(blocking=False):
        return None
    try:
        if model:
            # Only a loopback inference server may receive a chat phrase.
            with httpx.Client(timeout=12, trust_env=False) as client:
                response = client.post(
                    "http://127.0.0.1:11434/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "think": False,
                        "options": {"temperature": 0, "num_predict": 80},
                        "messages": [
                            {
                                "role": "system",
                                "content": "Use findFood exactly once for a food request. Choose one exact lowercase phrase from the allowed menu. For an unrelated request, ask for clarification without a tool.",
                            },
                            {"role": "user", "content": text},
                        ],
                        "tools": [
                            {
                                "type": "function",
                                "function": {
                                    "name": "findFood",
                                    "description": "Suggest an available dish",
                                    "parameters": {
                                        "type": "object",
                                        "properties": {
                                            "phrase": {
                                                "type": "string",
                                                "enum": sorted(choices),
                                            }
                                        },
                                        "required": ["phrase"],
                                    },
                                },
                            }
                        ],
                    },
                )
                calls = (
                    response.raise_for_status().json()["message"].get("tool_calls", [])
                )
                if len(calls) != 1:
                    return None
                fn = calls[0]["function"]
                if fn["name"] != "findFood":
                    return None
                phrase = fn["arguments"]["phrase"].strip().lower()
                return phrase if phrase in choices else None
        result = subprocess.run(
            [exe],
            input=" ".join(text.split()) + "\n" + ", ".join(sorted(choices)) + "\n",
            text=True,
            capture_output=True,
            check=True,
            timeout=12,
            env={"PATH": "/usr/bin:/bin", "HOME": os.path.expanduser("~")},
        )
        phrase = result.stdout.strip().lower()
        if phrase in choices:
            return phrase
    except (
        KeyError,
        AttributeError,
        TypeError,
        ValueError,
        httpx.HTTPError,
        OSError,
        subprocess.SubprocessError,
        UnicodeError,
    ):
        pass
    finally:
        slot.release()
