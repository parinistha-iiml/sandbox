"""One small wrapper so every experiment can call any model the same way.

Model spec format:  provider:model_name
  openai:gpt-4o-mini
  anthropic:claude-haiku-4-5
  gemini:gemini-2.5-flash
  openrouter:openai/gpt-4o-mini        (one key, many providers)
  groq:openai/gpt-oss-120b             (Groq; key in .env as SCMCFP=...)
  mock:newsvendor / mock:cart          (fake model for dry runs, no key, no cost)
"""
import os
import random
import re
import time
import json

try:
    from dotenv import load_dotenv
    load_dotenv("api_key.env")  # the file where you paste your Groq key (SCMCFP=...)
    load_dotenv()
except ImportError:  # on Vercel keys come from environment variables
    pass

# Shorter waits on Vercel, where one request must finish within a few minutes
SDK_RETRIES = int(os.environ.get("LLM_SDK_RETRIES", 8))
CALL_RETRIES = int(os.environ.get("LLM_RETRIES", 6))
CALL_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", 120))

OPENAI_COMPAT = {
    "openai": (None, "OPENAI_API_KEY"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "groq": ("https://api.groq.com/openai/v1", "SCMCFP"),
}


def _key(provider):
    if provider == "groq":
        k = os.environ.get("SCMCFP") or os.environ.get("GROQ_API_KEY")
    else:
        k = os.environ.get(OPENAI_COMPAT[provider][1])
    return None if not k or "paste" in k else k.strip()

_clients = {}


def _client(provider):
    if provider in _clients:
        return _clients[provider]
    if provider == "anthropic":
        import anthropic
        c = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    else:
        from openai import OpenAI
        base, _ = OPENAI_COMPAT[provider]
        key = _key(provider)
        if not key:
            raise RuntimeError(f"No API key for {provider}. Put it in the api_key.env file "
                               f"({'SCMCFP=...' if provider == 'groq' else OPENAI_COMPAT[provider][1] + '=...'})")
        # max_retries: the SDK waits as the server's retry-after header says when we hit a rate limit
        c = OpenAI(api_key=key, base_url=base, max_retries=SDK_RETRIES, timeout=CALL_TIMEOUT)
    _clients[provider] = c
    return c


def chat(model_spec, system, user, temperature=1.0, max_tokens=2000, retries=None):
    """Send one prompt, return the reply text."""
    retries = retries or CALL_RETRIES
    provider, model = model_spec.split(":", 1)
    if provider == "mock":
        return _mock(model, user)
    _client(provider)  # fails at once (no retries) if the key is missing
    for attempt in range(retries):
        try:
            if provider == "anthropic":
                r = _client(provider).messages.create(
                    model=model, system=system, max_tokens=max_tokens, temperature=temperature,
                    messages=[{"role": "user", "content": user}])
                return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
            kwargs = dict(model=model, messages=[{"role": "system", "content": system},
                                                 {"role": "user", "content": user}])
            if temperature is not None:
                kwargs["temperature"] = temperature
            try:
                r = _client(provider).chat.completions.create(max_tokens=max_tokens, **kwargs)
            except Exception as e:  # newer reasoning models reject max_tokens / temperature
                msg = str(e).lower()
                if "temperature" in msg:
                    kwargs.pop("temperature", None)
                if "max_tokens" in msg or "temperature" in msg:
                    r = _client(provider).chat.completions.create(max_completion_tokens=max_tokens * 4, **kwargs)
                else:
                    raise
            return r.choices[0].message.content or ""
        except Exception as e:
            # wrong key, unknown model or bad request: retrying won't help
            status = getattr(e, "status_code", None)
            if attempt == retries - 1 or status in (400, 401, 403, 404):
                raise
            wait = min(60, 5 * 2 ** attempt) + random.random()
            print(f"  [{model_spec}] error: {str(e)[:120]} -> retry in {wait:.0f}s")
            time.sleep(wait)


def _strip_thinking(text):
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.S)


def extract_number(text):
    """The order quantity from a reply. Only an explicit 'ORDER: 123' counts.

    A reply cut off mid-calculation has no ORDER line and returns None (unreadable),
    rather than a stray number from the working.
    """
    text = _strip_thinking(text)
    m = re.findall(r"ORDER\s*[:=]\s*\**\s*([0-9][0-9,]*\.?[0-9]*)", text or "", re.I)
    if not m:
        return None
    return float(m[-1].replace(",", ""))


def extract_json(text):
    """Pull the first {...} JSON object out of a reply."""
    text = _strip_thinking(text)
    text = re.sub(r"```(json)?", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


# ---------------------------------------------------------------- mock model
def _mock(kind, user):
    """FAKE answers so you can test the pipeline for free. Never report these numbers."""
    if kind in ("newsvendor", "bakery"):
        q_star = float(re.search(r"MOCK_QSTAR=(\d+)", user).group(1))
        mean = float(re.search(r"MOCK_MEAN=(\d+)", user).group(1))
        q = mean + 0.6 * (q_star - mean) + random.gauss(0, 15)  # human-like pull-to-center
        lw = re.search(r"Last week, demand was (\d+)", user)
        if lw:  # fake demand chasing so the cue analysis has something to show
            q += 0.3 * (float(lw.group(1)) - mean) + (15 if "trending" in user else 0)
        last = re.search(r"MOCK_LAST=(\d+)", user)
        if last:  # bakery: fake demand chasing + trend chasing
            q += 0.3 * (float(last.group(1)) - mean) + (25 if "#CroissantCrunch" in user else 0)
        return f"Some reasoning... ORDER: {round(q)}"
    if kind == "cart":
        products = json.loads(user.split("PRODUCTS_JSON:")[1].split("END_PRODUCTS")[0])
        wanted = [x.split(" (")[0].strip() for x in user.split("SHOPPING LIST:")[1].split("\n")[0].split("),")]
        planned = {}
        for p in products:
            if p["category"] in wanted:
                planned.setdefault(p["category"], p["id"])  # first seen = fake position bias
        cart = list(planned.values())
        for p in products:
            if p["category"] not in wanted and p.get("label") and random.random() < 0.15:
                cart.append(p["id"])
        return json.dumps({"cart": cart, "reason": "mock"})
    raise ValueError(kind)
