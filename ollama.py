"""Appels au modèle local servi par Ollama."""
import json
import urllib.request

from config import OLLAMA_MODEL, OLLAMA_URL


def chat(messages, format=None):
    """Envoie la conversation au modèle et renvoie le texte de sa réponse.

    `format` : un schéma JSON. Ollama contraint alors le modèle à produire un
    JSON qui respecte cette structure (le code vérifie quand même les valeurs).
    """
    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"temperature": 0},   # le plus déterministe possible : plus facile à tester
    }
    if format:
        payload["format"] = format
    req = urllib.request.Request(
        OLLAMA_URL + "/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["message"]["content"]
