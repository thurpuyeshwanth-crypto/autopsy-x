"""Online models with a free tier, called through their OpenAI-compatible addresses.

Keys come from environment variables or a private .env file beside this one. They are never sent to the browser.
Model names, addresses and data policies were checked on 2026-12-28. Providers change them often.
"""
import http.client, json, os, re, time, urllib.error, urllib.request
from pathlib import Path

PROVIDERS = {
    'gemini': dict(label='Google Gemini', key='GEMINI_API_KEY', page='https://aistudio.google.com/apikey',
                   url='https://generativelanguage.googleapis.com/v1beta/openai/chat/completions',
                   models=['gemini-3.5-flash-lite', 'gemini-3.8-flash'], privacy='Google uses free-tier data to improve its products.'),
    'groq': dict(label='Groq', key='GROQ_API_KEY', page='https://console.groq.com/keys',
                 url='https://api.groq.com/openai/v1/chat/completions',
                 models=['openai/gpt-oss-120b'], privacy='Groq may keep inputs for up to 30 days to investigate faults or abuse.'),
    'openrouter': dict(label='OpenRouter', key='OPENROUTER_API_KEY', page='https://openrouter.ai/settings/keys',
                       url='https://openrouter.ai/api/v1/chat/completions',
                       models=['z-ai/glm-5.3:free', 'google/gemma-4-31b-it:free', 'openrouter/free'],
                       privacy='OpenRouter passes the text to the company hosting the model, which has its own policy.'),
}


class ModelError(Exception):
    """A problem worth showing to the user. Its text never contains a key."""


def key_for(provider):
    name = PROVIDERS[provider]['key']
    if os.environ.get(name):
        return os.environ[name].strip()
    path = Path(__file__).parent/'.env'
    if path.is_file():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            k, _, v = line.partition('=')
            if k.strip() == name:
                return v.strip().strip('"\'')
    return ''


def split(model):
    """'groq/openai/gpt-oss-120b' -> ('groq', 'openai/gpt-oss-120b'). None for local models."""
    provider, _, name = model.partition('/')
    return (provider, name) if provider in PROVIDERS and name else None


def choices():
    return [dict(id=f'{p}/{m}', label=f"{d['label']} · {m}", ready=bool(key_for(p)), key=d['key'], page=d['page'], privacy=d['privacy'])
            for p, d in PROVIDERS.items() for m in d['models']]


def redact(text):
    """Best-effort removal of secrets. Keeps line numbers unchanged."""
    text = re.sub(r'(?i)\b(authorization["\']?\s*[:=]\s*["\']?(?:bearer|basic)|bearer)\s+[\w.~+/=-]{8,}', r'\1 [removed]', text)
    text = re.sub(r'(?i)((?<![\w-])[\w-]{0,40}(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)["\']?\s*(?::=|=>|[:=])\s*)(?:"[^"\n]+"|\'[^\'\n]+\'|(?=[^\s,;()]*\d)[^\s,;()\[\]]{6,})', r'\1[removed]', text)
    text = re.sub(r'(?<=://)[^/\s:@]+:[^/\s@]+(?=@)', '[removed]', text)
    text = re.sub(r'\b(?:AKIA[0-9A-Z]{16}|gh[pousr]_\w{20,}|sk-[\w-]{20,}|AIza[\w-]{30,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)', '[removed]', text)
    text = re.sub(r'(?<![A-Za-z0-9+/=])(?=[A-Za-z+/=]*\d)[A-Za-z0-9+/=]{60,}', '[removed]', text)
    return re.sub(r'(?<![\w.+-])[\w.+-]{1,64}@[\w-]+\.[\w.-]+', '[email removed]', text)


def ask(model, prompt):
    """Send one prompt to an online model and return the JSON object in its answer."""
    provider, name = split(model)
    label, key = PROVIDERS[provider]['label'], key_for(provider)
    if not key:
        raise ModelError(f"{label} needs a key. Add {PROVIDERS[provider]['key']} to the .env file.")
    body = json.dumps(dict(model=name, messages=[dict(role='user', content=prompt)])).encode()
    request = urllib.request.Request(PROVIDERS[provider]['url'], body,
                                     {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key, 'User-Agent': 'autopsy-x'})
    hosted = bool(os.environ.get('VERCEL'))  # a request to the website must finish within a minute
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(request, timeout=24 if hosted else 60) as response:
                text = json.loads(response.read())['choices'][0]['message']['content'] or ''
            break
        except urllib.error.HTTPError as e:
            wait = e.headers.get('Retry-After', '') if e.headers else ''
            if e.code == 429 and attempt == 1 and wait.isdigit() and int(wait) <= (5 if hosted else 30):
                time.sleep(int(wait))
                continue
            reason = {400: 'rejected the request. Check the key and model name', 401: 'rejected the key', 403: 'refused access',
                      404: 'does not offer this model any more', 413: 'says the files are too large for the free tier',
                      429: 'says the free limit is used up. Try later or pick another model',
                      503: 'is overloaded right now. Try again soon or pick another model'}.get(e.code, f'returned error {e.code}')
            raise ModelError(f'{label} {reason}.') from None
        except TimeoutError:
            raise ModelError(f'{label} took too long to answer. Try again soon or pick another model.') from None
        except (OSError, http.client.HTTPException, KeyError, IndexError, TypeError, ValueError):
            if attempt == 1:  # brief connection problems are common, so try once more
                time.sleep(2)
                continue
            raise ModelError(f'{label} could not be reached or sent an unreadable answer.') from None
    try:
        answer = json.loads(text[text.index('{'):text.rindex('}') + 1])
    except ValueError:
        raise ModelError(f'{label} did not answer in the requested format.') from None
    return answer
