"""Point d'entrée.

    python main.py mails      # traite les nouveaux mails (à lancer toutes les 5 minutes)
    python main.py alertes    # détecte nouveaux biens / baisses / retours (toutes les heures)
    python main.py purge      # RGPD : supprime les prospects inactifs (une fois par jour)
    python main.py brouillons # affiche les derniers brouillons (démo)
"""
import sys
import traceback

from db import query


def cmd_mails():
    from input import lire_nouveaux_mails
    from workflow import traiter_mail
    for mail in lire_nouveaux_mails():
        try:
            res = traiter_mail(mail)
        except Exception:
            # Le mail n'est pas marqué comme traité : il sera retenté au prochain passage
            print(f"[ERREUR] {mail['message_id']}")
            traceback.print_exc()
            continue
        if res:
            print(f"[{res['statut']}] {mail['message_id']} – {mail['sujet'][:60]}"
                  + (f" -> brouillon #{res['brouillon_id']} pour {res['agent']}" if "brouillon_id" in res else ""))


def cmd_alertes():
    import relance
    print(f"{relance.lancer()} brouillon(s) d'alerte créé(s)")


def cmd_purge():
    import relance
    print(f"{relance.purger()} prospect(s) supprimé(s)")


def cmd_brouillons(n=5):
    for b in query("""SELECT b.*, a.nom AS agent FROM brouillons b JOIN agents a ON a.id = b.agent_id
                      ORDER BY b.id DESC LIMIT %s""", (n,)):
        print("=" * 78)
        print(f"#{b['id']} [{b['type']} / {b['statut']}] pour {b['agent']} -> {b['destinataire']}")
        print(f"Objet : {b['sujet']}")
        if b["note_agent"]:
            print("--- note interne ---\n" + b["note_agent"] + "\n--------------------")
        print(b["corps"])


if __name__ == "__main__":
    commandes = {"mails": cmd_mails, "alertes": cmd_alertes, "purge": cmd_purge,
                 "brouillons": cmd_brouillons}
    if len(sys.argv) < 2 or sys.argv[1] not in commandes:
        print(__doc__)
        sys.exit(1)
    commandes[sys.argv[1]]()
