"""Facoltativo: endpoint compatibile OpenAI. Il modello non tira dadi e non cambia lo stato."""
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
        print(f'(LLM non disponibile: {type(e).__name__})')
        return None

def narrate(facts, lang):
    return chat(f'Sei il narratore di un gioco di ruolo. Scrivi in {"italiano" if lang == "it" else "English"}, '
                'massimo 3 frasi. Usa solo i fatti dati: non inventare esiti, numeri, oggetti o personaggi.', facts)

def interpret(text, options):
    """Testo libero -> indice di una delle opzioni offerte, oppure None."""
    listing = '\n'.join(f'{i + 1}. {o}' for i, o in enumerate(options))
    out = chat('Scegli l\'azione che corrisponde alla frase. Rispondi solo col numero, 0 se nessuna.',
               f'Azioni:\n{listing}\nFrase: {text}')
    digits = ''.join(c for c in (out or '') if c.isdigit())
    return int(digits) - 1 if digits and 0 < int(digits) <= len(options) else None
