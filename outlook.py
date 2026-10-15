"""Connexion à Outlook 365 via Microsoft Graph (lecture des mails, création de brouillons).

Pré-requis côté client : une "App registration" dans Entra ID avec les permissions
d'application Mail.Read (boîte de l'agence) et Mail.ReadWrite (boîtes des agents,
pour créer les brouillons). Idéalement limitées à ces boîtes par une
"application access policy" Exchange.

ATTENTION : ce module n'a pas été testé contre un vrai tenant Microsoft 365.
En développement, MAIL_SOURCE=local utilise data/mails_dev.json et les brouillons
restent dans la table `brouillons`.
"""
import json
import urllib.parse
import urllib.request
from datetime import datetime

from config import BOITE_AGENCE, GRAPH_CLIENT_ID, GRAPH_CLIENT_SECRET, GRAPH_TENANT_ID

GRAPH = "https://graph.microsoft.com/v1.0"


def _token():
    """Jeton d'application (client credentials)."""
    data = urllib.parse.urlencode({
        "client_id": GRAPH_CLIENT_ID,
        "client_secret": GRAPH_CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials",
    }).encode()
    url = f"https://login.microsoftonline.com/{GRAPH_TENANT_ID}/oauth2/v2.0/token"
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as r:
        return json.loads(r.read())["access_token"]


def _appel(methode, chemin, corps=None):
    req = urllib.request.Request(
        GRAPH + chemin,
        method=methode,
        data=json.dumps(corps).encode() if corps is not None else None,
        headers={
            "Authorization": "Bearer " + _token(),
            "Content-Type": "application/json",
            # corps des mails en texte brut plutôt qu'en HTML
            "Prefer": 'outlook.body-content-type="text"',
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def lire_mails(depuis):
    """Mails reçus dans la boîte de l'agence depuis `depuis` (datetime avec fuseau)."""
    filtre = urllib.parse.quote(f"receivedDateTime ge {depuis.isoformat()}")
    chemin = (
        f"/users/{BOITE_AGENCE}/mailFolders/inbox/messages"
        f"?$filter={filtre}&$orderby=receivedDateTime&$top=50"
        "&$select=id,subject,from,replyTo,body,receivedDateTime"
    )
    mails = []
    for m in _appel("GET", chemin).get("value", []):
        mails.append({
            "message_id": m["id"],
            "expediteur": m["from"]["emailAddress"]["address"],
            "reply_to": [r["emailAddress"]["address"] for r in m.get("replyTo", [])],
            "sujet": m.get("subject") or "",
            "corps": m["body"]["content"],
            "recu_le": datetime.fromisoformat(m["receivedDateTime"].replace("Z", "+00:00")),
        })
    return mails


def creer_brouillon(boite_agent, destinataire, sujet, corps):
    """Crée un brouillon (non envoyé) dans le dossier Brouillons de l'agent."""
    return _appel("POST", f"/users/{boite_agent}/messages", {
        "subject": sujet,
        "body": {"contentType": "Text", "content": corps},
        "toRecipients": [{"emailAddress": {"address": destinataire}}] if destinataire else [],
    })
