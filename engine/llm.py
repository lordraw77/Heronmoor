"""Optional: OpenAI-compatible endpoint. The model never rolls dice or changes the state."""
import json, os, urllib.request

URL, MODEL, KEY = os.getenv('LLM_BASE_URL'), os.getenv('LLM_MODEL'), os.getenv('LLM_API_KEY', '')

def chat(system, user):
    if not (URL and MODEL): return None
    body = {'model': MODEL, 'temperature': 0.7, 'max_tokens': 400,
            'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}
    req = urllib.request.Request(URL.rstrip('/') + '/chat/completions', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': f'Bearer {KEY}'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)['choices'][0]['message']['content'].strip()
    except Exception as e:
        print(f'(LLM unavailable: {type(e).__name__})')
        return None

def narrate(facts, lang):
    return chat(f'You are the narrator of a role-playing game. Write in {"Italian" if lang == "it" else "English"}, '
                '3 sentences at most. Use only the facts given: do not invent outcomes, numbers, items or characters.', facts)

def interpret(text, options):
    """Free text -> index of one of the offered options, or None."""
    listing = '\n'.join(f'{i + 1}. {o}' for i, o in enumerate(options))
    out = chat('Pick the action that matches the sentence. Answer with the number only, 0 if none.',
               f'Actions:\n{listing}\nSentence: {text}')
    digits = ''.join(c for c in (out or '') if c.isdigit())
    return int(digits) - 1 if digits and 0 < int(digits) <= len(options) else None
