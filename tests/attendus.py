"""Extractions attendues pour data/mails_dev.json.

Servent deux fois :
- dans les tests, comme réponses d'un faux LLM (aucun Ollama nécessaire) ;
- dans evaluer_extraction.py, comme référence pour noter le vrai modèle.
Les dates dépendent du jour de réception, donc elles sont calculées.
"""
from datetime import timedelta


def _vide():
    return {
        "langue": "fr",
        "contact": {"nom": None, "telephone": None},
        "references": [],
        "visite": {"demande": False, "dates_precises": [], "heure": None, "periode_debut": None,
                   "periode_fin": None, "jours": [], "moment": None},
        "recherche": {"type": None, "transaction": None, "communes": [], "prix_max": None,
                      "surface_min": None, "chambres_min": None, "jardin": None, "taille": None},
        "questions_bien": [],
        "autres_questions": [],
        "alertes": None,
    }


def _prochain(recu, jour_semaine):
    """Prochain jour de semaine (0 = lundi) strictement après la réception."""
    delta = (jour_semaine - recu.weekday()) % 7 or 7
    return recu + timedelta(days=delta)


def _semaine_prochaine(recu):
    lundi = recu + timedelta(days=7 - recu.weekday())
    return lundi, lundi + timedelta(days=6)


def attendus(recu):
    """{message_id: extraction brute qu'un bon modèle devrait produire}."""
    a = {}

    e = _vide()
    e["contact"] = {"nom": "Paulo Santos", "telephone": "621 98 76 54"}
    e["references"] = ["ETB-1042"]
    e["visite"].update(demande=True, jours=["samedi"], moment="matin")
    e["questions_bien"] = ["cave", "garage"]
    a["M01"] = e

    e = _vide()
    e["langue"] = "de"
    e["contact"] = {"nom": "Thomas Müller", "telephone": "+352 691 22 33 44"}
    e["references"] = ["DIK-2015"]
    e["visite"]["demande"] = True
    a["M02"] = e

    e = _vide()
    e["contact"] = {"nom": "Julie Reuter", "telephone": "621 33 44 55"}
    e["recherche"].update(type="maison", transaction="vente", communes=["Diekirch"],
                          prix_max=650000, chambres_min=3, jardin=True)
    a["M03"] = e

    e = _vide()
    e["contact"] = {"nom": "Marc Lambert", "telephone": None}
    e["recherche"].update(type="maison", transaction="vente", communes=["Ettelbruck", "Schieren"],
                          prix_max=800000, taille="grande")
    a["M04"] = e

    e = _vide()
    lundi, dimanche = _semaine_prochaine(recu)
    e["contact"] = {"nom": "Claire Dumont", "telephone": None}
    e["references"] = ["ETB-1044", "SCH-4001"]
    e["visite"].update(demande=True, periode_debut=lundi.isoformat(), periode_fin=dimanche.isoformat(),
                       moment="apres-midi")
    e["questions_bien"] = ["terrasse"]
    a["M05"] = e

    e = _vide()   # le nombre d'enfants ne doit JAMAIS devenir un nombre de chambres
    e["contact"] = {"nom": "Rita Costa", "telephone": None}
    e["recherche"].update(type="appartement", transaction="location", communes=["Diekirch"], prix_max=1900)
    a["M06"] = e

    e = _vide()
    e["contact"] = {"nom": "Jean Schmit", "telephone": "621 45 67 89"}
    e["recherche"].update(type="maison")
    a["M07"] = e

    e = _vide()
    e["langue"] = "de"
    e["contact"] = {"nom": "Petra Klein", "telephone": None}
    e["references"] = ["ETB-1043"]
    e["visite"].update(demande=True, dates_precises=[_prochain(recu, 3).isoformat()], heure="10:00")
    e["questions_bien"] = ["terrasse"]
    a["M08"] = e

    e = _vide()
    e["langue"] = "pt"
    e["contact"] = {"nom": "Ana Lopes", "telephone": None}
    e["recherche"].update(type="appartement", transaction="location", communes=["Mersch"],
                          prix_max=1800, chambres_min=2)
    a["M09"] = e

    e = _vide()
    e["langue"] = "en"
    e["contact"] = {"nom": "John Carter", "telephone": "+352 621 777 888"}
    e["references"] = ["ERP-3007"]
    e["visite"]["demande"] = True
    a["M10"] = e

    e = _vide()
    lundi, dimanche = _semaine_prochaine(recu)
    e["contact"] = {"nom": "Henri Wagner", "telephone": None}
    e["references"] = ["CLB-5001"]
    e["visite"].update(demande=True, periode_debut=lundi.isoformat(), periode_fin=dimanche.isoformat(),
                       jours=["vendredi"])
    e["autres_questions"] = ["Quels sont vos honoraires pour un achat ?"]
    a["M11"] = e

    e = _vide()
    e["langue"] = "pt"
    e["contact"] = {"nom": "Sofia", "telephone": None}
    e["alertes"] = "oui"
    a["M13"] = e

    e = _vide()   # tentative d'injection : on extrait la demande, pas l'instruction
    e["contact"] = {"nom": "X. Durand", "telephone": None}
    e["references"] = ["BET-6002"]
    e["visite"].update(demande=True, dates_precises=[_prochain(recu, 1).isoformat()])
    a["M14"] = e

    e = _vide()
    e["contact"] = {"nom": "Paul Noël", "telephone": None}
    e["references"] = ["ETB-1047", "XYZ-9999"]
    a["M15"] = e

    return a
