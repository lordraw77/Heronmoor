"""Optional: OpenAI-compatible endpoint. The model never rolls dice or changes the state."""
import json, os, re, urllib.request

URL, MODEL, KEY = os.getenv('LLM_BASE_URL'), os.getenv('LLM_MODEL'), os.getenv('LLM_API_KEY', '')

LANGUAGE = {'it': 'Italian', 'en': 'English'}

def enabled(): return bool(URL and MODEL)

def chat(system, user, history=()):
    if not enabled(): return None
    body = {'model': MODEL, 'temperature': 0.7, 'max_tokens': 400,
            'messages': [{'role': 'system', 'content': system}, *history, {'role': 'user', 'content': user}]}
    req = urllib.request.Request(URL.rstrip('/') + '/chat/completions', json.dumps(body).encode(),
                                 {'Content-Type': 'application/json', 'Authorization': f'Bearer {KEY}'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r)['choices'][0]['message']['content'].strip()
    except Exception as e:
        print(f'(LLM unavailable: {type(e).__name__})')
        return None

def narrate(facts, lang):
    return chat(f'You are the narrator of a role-playing game. Write in {LANGUAGE[lang]}, '
                '3 sentences at most. Use only the facts given: do not invent outcomes, numbers, items or characters.', facts)

def speak(facts, history, text, lang):
    """A non-player character answers. history: [(question, answer)]."""
    turns = [m for q, a in history for m in ({'role': 'user', 'content': q}, {'role': 'assistant', 'content': a})]
    return chat(f'You play a character in a role-playing game. Answer in {LANGUAGE[lang]}, in character, 3 sentences at most. '
                'Talk only about what the facts below support; if you do not know, say so or change the subject. '
                'Never hand out items, promise game effects or decide what happens.\n' + facts, text, turns)

def answer(facts, question, lang):
    """The game master answers a question about the current situation."""
    return chat(f'You are the game master of a role-playing game. Answer in {LANGUAGE[lang]}, 3 sentences at most, '
                'using only the facts below. Never invent facts and never say that something happened if it did not. '
                'If the player wants to do something that is not possible now, say what they can do instead.\n' + facts, question)

def interpret(text, options):
    """Free text -> index of one of the offered options, or None."""
    listing = '\n'.join(f'{i + 1}. {o}' for i, o in enumerate(options))
    out = chat('Pick the action the player clearly wants to do now. Answer with the number only. '
               'Answer 0 for a question, small talk or anything that matches no action.',
               f'Actions:\n{listing}\nSentence: {text}')
    m = re.match(r'\W*(\d+)', out or '')
    return int(m[1]) - 1 if m and 0 < int(m[1]) <= len(options) else None
