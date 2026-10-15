"""Note le vrai modèle sur les mails de développement.

    OLLAMA_URL=http://IP_DU_MAC:11434 python evaluer_extraction.py

Compare, champ par champ, la sortie BRUTE du modèle (avant contrôles) aux extractions
attendues de tests/attendus.py. À relancer à chaque changement de modèle ou de prompt :
on ne change de modèle que si le score ne baisse pas.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "tests"))

import extraction as X  # noqa: E402
from attendus import attendus  # noqa: E402
from input import lire_mails_locaux  # noqa: E402

CHAMPS = {
    "langue": lambda e: e["langue"],
    "references": lambda e: sorted(X.refs_regex(" ".join(e["references"]))),
    "telephone": lambda e: X.chiffres(e["contact"]["telephone"])[-8:] or None,
    "visite.demande": lambda e: e["visite"]["demande"],
    "visite.dates": lambda e: sorted(e["visite"]["dates_precises"]),
    "visite.heure": lambda e: e["visite"]["heure"],
    "visite.periode": lambda e: (e["visite"]["periode_debut"], e["visite"]["periode_fin"]),
    "visite.jours": lambda e: sorted(e["visite"]["jours"]),
    "visite.moment": lambda e: e["visite"]["moment"],
    "recherche.type": lambda e: e["recherche"]["type"],
    "recherche.transaction": lambda e: e["recherche"]["transaction"],
    "recherche.communes": lambda e: sorted(X.sans_accents(c).lower() for c in e["recherche"]["communes"]),
    "recherche.prix_max": lambda e: e["recherche"]["prix_max"],
    "recherche.chambres_min": lambda e: e["recherche"]["chambres_min"],
    "recherche.jardin": lambda e: e["recherche"]["jardin"],
    "recherche.taille": lambda e: e["recherche"]["taille"],
    "questions_bien": lambda e: sorted(e["questions_bien"]),
    "autres_questions (nombre)": lambda e: len(e["autres_questions"]),
    "alertes": lambda e: e["alertes"],
}


def main():
    justes, total, erreurs = {c: 0 for c in CHAMPS}, 0, []
    for mail in lire_mails_locaux():
        attendu = attendus(X.jour_local(mail["recu_le"])).get(mail["message_id"])
        if attendu is None:
            continue
        attendu = X.valider_structure(attendu)
        try:
            obtenu = X.appeler_llm(mail)
        except X.ExtractionInvalide as err:
            erreurs.append(f"{mail['message_id']}: JSON invalide ({err})")
            total += 1
            continue
        total += 1
        for champ, lire in CHAMPS.items():
            if lire(obtenu) == lire(attendu):
                justes[champ] += 1
            else:
                erreurs.append(f"{mail['message_id']} {champ}: attendu {lire(attendu)!r}, obtenu {lire(obtenu)!r}")

    print(f"{total} mails évalués\n")
    for champ, n in justes.items():
        print(f"  {champ:<28} {n:>2}/{total}")
    score = sum(justes.values()) / (total * len(CHAMPS))
    print(f"\nScore global : {score:.0%}\n")
    for e in erreurs:
        print("  -", e)


if __name__ == "__main__":
    main()
