import json
import re
import time
import requests

import config

_anthropic_client = None
if config.ANTHROPIC_API_KEY:
    try:
        from anthropic import Anthropic
        _anthropic_client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    except ImportError:
        pass

_last_call_time = 0.0
_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "qwen/qwen3.6-27b",
    "openai/gpt-oss-20b",
    "groq/compound",
    "groq/compound-mini",
]


def call_llm(system, user, max_tokens=2000, model_override=None, return_meta=False):
    global _last_call_time

    if _anthropic_client:
        print("  [LLM] Calling Anthropic Claude API...")
        message = _anthropic_client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        parts = [block.text for block in message.content if block.type == "text"]
        text = "".join(parts).strip()
        return (text, message.stop_reason) if return_meta else text
    elif config.GROQ_API_KEY:
        models_to_try = (
            [model_override]
            if model_override
            else [config.GROQ_MODEL] + [m for m in _GROQ_MODELS if m != config.GROQ_MODEL]
        )

        last_response = None
        for model in models_to_try:
            print(f"  [LLM] Calling Groq API ({model})...")
            for attempt in range(4):
                # Enforce minimum 2.5 seconds between API calls to prevent RPM spikes
                elapsed = time.time() - _last_call_time
                if elapsed < 2.5:
                    time.sleep(2.5 - elapsed)
                _last_call_time = time.time()

                try:
                    response = requests.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {config.GROQ_API_KEY}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": model,
                            "max_tokens": max_tokens,
                            "messages": [
                                {"role": "system", "content": system},
                                {"role": "user", "content": user},
                            ],
                        },
                        timeout=60,
                    )
                    last_response = response

                    if response.status_code == 200:
                        data = response.json()
                        choice = data["choices"][0]
                        text = choice["message"]["content"].strip()
                        stop_reason = (
                            "max_tokens"
                            if choice.get("finish_reason") == "length"
                            else choice.get("finish_reason")
                        )
                        return (text, stop_reason) if return_meta else text

                    elif response.status_code == 429:
                        retry_after_hdr = response.headers.get("retry-after")
                        wait_time = 0.0
                        if retry_after_hdr:
                            try:
                                wait_time = float(retry_after_hdr)
                            except ValueError:
                                pass
                        if wait_time <= 0:
                            wait_time = (2 ** attempt) * 5.0 + 1.0
                        wait_time = min(wait_time, 60.0)
                        print(
                            f"  [LLM] ⚠️ Rate limit (429) on {model}. Waiting {wait_time:.1f}s "
                            f"(attempt {attempt + 1}/4)..."
                        )
                        time.sleep(wait_time)

                    elif response.status_code == 413:
                        print(f"  [LLM] ⚠️ Payload Too Large (413) on {model}. Truncating input prompt...")
                        user = user[: int(len(user) * 0.7)]
                        time.sleep(1.0)

                    elif response.status_code in (500, 502, 503, 504):
                        wait_time = (2 ** attempt) * 3.0 + 1.0
                        print(
                            f"  [LLM] ⚠️ Server error ({response.status_code}) on {model}. "
                            f"Waiting {wait_time:.1f}s (attempt {attempt + 1}/4)..."
                        )
                        time.sleep(wait_time)

                    else:
                        print(
                            f"  [LLM] ⚠️ HTTP {response.status_code} error on {model}: "
                            f"{response.text[:200]}"
                        )
                        break  # Non-retryable HTTP error on this model; try next model

                except requests.exceptions.RequestException as net_err:
                    print(f"  [LLM] ⚠️ Network request failed on {model}: {net_err}")
                    time.sleep(3.0)

            print(f"  [LLM] ⚠️ Model {model} retries exhausted or invalid. Rotating to next model...")

        # If all retries & models failed, raise final status
        if last_response is not None:
            last_response.raise_for_status()
        raise RuntimeError("All configured Groq LLM models failed to complete request.")
    else:
        raise RuntimeError("No LLM API key configured (neither ANTHROPIC_API_KEY nor GROQ_API_KEY)")


def _strip_code_fence(text):
    match = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def call_llm_json(system, user, max_tokens=2000, model_override=None):
    raw, stop_reason = call_llm(system, user, max_tokens=max_tokens, model_override=model_override, return_meta=True)

    if stop_reason == "max_tokens":
        # The response was cut off by the budget, not malformed - retrying
        # at the same budget almost always gets cut off at the same place
        # again, so this needs a bigger budget, not a "please fix this"
        # follow-up. Capped so one pathological page can't run away.
        grown_tokens = min(max_tokens * 2, 8000)
        print(f"  [LLM] Response was truncated at {max_tokens} tokens (finish reason: max_tokens). Retrying with {grown_tokens}...")
        raw, stop_reason = call_llm(system, user, max_tokens=grown_tokens, model_override=model_override, return_meta=True)
        if stop_reason == "max_tokens":
            print(f"  [LLM] Still truncated at {grown_tokens} tokens - proceeding with what was returned; it may fail to parse below.")

    cleaned = _strip_code_fence(raw)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        print("  [LLM] JSON parse warning, requesting format repair from LLM...")
        repair_user = (
            "The following text was supposed to be valid JSON but failed to parse. "
            "Return only corrected valid JSON, nothing else.\n\n" + raw
        )
        repaired = call_llm(system, repair_user, max_tokens=max_tokens, model_override=model_override)
        try:
            return json.loads(_strip_code_fence(repaired))
        except json.JSONDecodeError as final_error:
            # Don't let one unparseable response take down the whole run -
            # every caller in this pipeline already treats "no data back"
            # as a valid, handleable outcome. Callers that need to tell
            # this apart from "genuinely nothing found" can check the logs.
            print(f"  [LLM] JSON repair also failed to parse ({final_error}); returning empty result for this call.")
            return {}