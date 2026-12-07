"""All Groq API calls. Each prompt receives only the fields it needs."""
import json
import os
from pathlib import Path

from logic import BUCKETS, check_message, fallback_message

DEFAULT_MODEL = "openai/gpt-oss-20b"
PROMPTS = Path(__file__).parent / "prompts"
MAX_ATTEMPTS = 3


def load_prompt(name):
    return (PROMPTS / name).read_text(encoding="utf-8")


def make_client(api_key):
    from groq import Groq
    return Groq(api_key=api_key, max_retries=4, timeout=30)


def _chat(client, system, user, json_mode=False, temperature=0.4):
    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    kwargs = dict(
        model=model,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        temperature=temperature,
        max_completion_tokens=2000,
    )
    if "gpt-oss" in model:
        kwargs["reasoning_effort"] = "low"
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    response = client.chat.completions.create(**kwargs)
    return (response.choices[0].message.content or "").strip()


def classify_reasons(client, notes):
    """Map each unique note to a bucket. Returns (mapping, number_unclassified)."""
    unique = sorted({n for n in notes if n})
    mapping = {"": "Other"}
    failed = 0
    system = load_prompt("classify.txt").replace("{buckets}", json.dumps(BUCKETS))

    for start in range(0, len(unique), 20):
        batch = unique[start:start + 20]
        payload = json.dumps({"notes": [{"id": i, "note": n} for i, n in enumerate(batch)]})
        found = {}
        for _ in range(2):
            try:
                data = json.loads(_chat(client, system, payload, True, 0))
                for item in data["results"]:
                    i, bucket = item["id"], item["bucket"]
                    if isinstance(i, int) and 0 <= i < len(batch) and bucket in BUCKETS:
                        found[i] = bucket
            except (json.JSONDecodeError, KeyError, TypeError):
                continue  # invalid AI output: try again
            if len(found) == len(batch):
                break
        for i, note in enumerate(batch):
            mapping[note] = found.get(i, "Other")
        failed += len(batch) - len(found)
    return mapping, failed


def write_message(client, status, bucket, couriers, note, prompt_file="message.txt"):
    """Generate, check, and regenerate. The note is used only for the leak check."""
    system = load_prompt(prompt_file)
    state = ("already delivered, but late" if status == "Delivered"
             else "not delivered yet and past the promised time")
    user = f"Order status: {state}\nGeneral delay category: {bucket}"
    rejected = []

    for attempt in range(1, MAX_ATTEMPTS + 1):
        text = _chat(client, system, user).strip('"')
        problems = check_message(text, couriers, note)
        if not problems:
            return {"message": text, "source": "AI", "attempts": attempt,
                    "rejected": "; ".join(rejected)}
        rejected.extend(problems)
        user += f"\nYour last draft was rejected: {', '.join(problems)}. Write a new one."

    return {"message": fallback_message(status), "source": "Safe template",
            "attempts": MAX_ATTEMPTS, "rejected": "; ".join(rejected)}


def summarise(client, courier_stats, city_stats):
    user = ("COURIERS\n" + courier_stats.to_csv(index=False) +
            "\nCITIES\n" + city_stats.head(8).to_csv(index=False))
    text = _chat(client, load_prompt("summary.txt"), user, temperature=0.2)
    if not text:
        raise ValueError("The AI returned an empty summary. Please try again.")
    return text
