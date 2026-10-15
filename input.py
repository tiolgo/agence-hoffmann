"""Réception des mails : lit la source configurée et ne garde que les mails jamais traités.

Un mail est un dict :
    {"message_id", "expediteur", "reply_to" (liste), "sujet", "corps", "recu_le" (datetime)}
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from config import MAIL_SOURCE
from db import query, query_one

FICHIER_DEV = Path(__file__).parent / "data" / "mails_dev.json"


def lire_mails_locaux(chemin=FICHIER_DEV):
    """Mails de développement. Sans date, un mail est considéré reçu "maintenant",
    pour que les dates relatives ("samedi prochain") restent dans le futur."""
    maintenant = datetime.now(timezone.utc)
    mails = []
    for m in json.loads(Path(chemin).read_text(encoding="utf-8")):
        recu = m.get("recu_le")
        mails.append({
            "message_id": m["message_id"],
            "expediteur": m["expediteur"],
            "reply_to": m.get("reply_to", []),
            "sujet": m.get("sujet", ""),
            "corps": m["corps"],
            "recu_le": datetime.fromisoformat(recu) if recu else maintenant,
        })
    return mails


def lire_nouveaux_mails():
    """Mails pas encore présents dans `mails_traites` (idempotence : un redémarrage
    ne crée jamais deux brouillons pour le même mail)."""
    if MAIL_SOURCE == "graph":
        import outlook
        mails = outlook.lire_mails(depuis=datetime.now(timezone.utc) - timedelta(days=2))
    else:
        mails = lire_mails_locaux()
    return [m for m in mails if not deja_traite(m["message_id"])]


def deja_traite(message_id):
    return query_one("SELECT 1 FROM mails_traites WHERE message_id = %s", (message_id,)) is not None


def marquer_traite(message_id, statut, detail=None):
    query(
        """INSERT INTO mails_traites (message_id, statut, detail) VALUES (%s, %s, %s)
           ON CONFLICT (message_id) DO NOTHING""",
        (message_id, statut, detail),
    )
