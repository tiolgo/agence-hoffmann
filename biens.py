"""Biens et créneaux : uniquement des requêtes SQL, aucune décision du LLM."""
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from config import (FUSEAU, NB_CRENEAUX, NB_RESULTATS_RECHERCHE, NB_SIMILAIRES,
                    SIMILAIRES_ECART_PRIX)
from db import query, query_one
from extraction import JOURS

_SELECT_BIEN = """SELECT b.*, a.nom AS agent_nom, a.email AS agent_email
                  FROM biens b JOIN agents a ON a.id = b.agent_id"""


def communes_connues():
    lignes = query("SELECT commune FROM biens UNION SELECT commune FROM communes_voisines")
    return [l["commune"] for l in lignes]


def trouver_biens(references):
    """{reference: bien} pour les références qui existent en base."""
    if not references:
        return {}
    lignes = query(_SELECT_BIEN + " WHERE b.reference = ANY(%s)", (references,))
    return {l["reference"]: l for l in lignes}


def chercher_similaires(bien, n=NB_SIMILAIRES):
    """Biens disponibles proches d'un bien indisponible : même type, même transaction,
    même commune ou commune voisine, prix à ±15 %, au plus une chambre de moins."""
    prix = float(bien["prix"])
    return query(
        _SELECT_BIEN + """
        WHERE b.statut = 'disponible' AND b.id <> %(id)s
          AND b.type = %(type)s AND b.transaction = %(transaction)s
          AND (b.commune = %(commune)s OR b.commune IN
               (SELECT voisine FROM communes_voisines WHERE commune = %(commune)s))
          AND b.prix BETWEEN %(prix_min)s AND %(prix_max)s
          AND b.chambres >= %(chambres)s - 1
        ORDER BY (b.commune = %(commune)s) DESC, abs(b.prix - %(prix)s)
        LIMIT %(n)s""",
        {"id": bien["id"], "type": bien["type"], "transaction": bien["transaction"],
         "commune": bien["commune"], "prix": prix,
         "prix_min": prix * (1 - SIMILAIRES_ECART_PRIX), "prix_max": prix * (1 + SIMILAIRES_ECART_PRIX),
         "chambres": bien["chambres"], "n": n},
    )


def chercher_par_criteres(recherche, n=NB_RESULTATS_RECHERCHE):
    """Recherche générale. Chaque critère NULL se désactive tout seul.
    Les communes demandées incluent leurs voisines (on cherche "vers Diekirch")."""
    return query(
        _SELECT_BIEN + """
        WHERE b.statut = 'disponible'
          AND (%(type)s::text IS NULL OR b.type = %(type)s)
          AND (%(transaction)s::text IS NULL OR b.transaction = %(transaction)s)
          AND (%(communes)s::text[] IS NULL OR b.commune = ANY(%(communes)s)
               OR b.commune IN (SELECT voisine FROM communes_voisines WHERE commune = ANY(%(communes)s)))
          AND (%(prix_max)s::numeric IS NULL OR b.prix <= %(prix_max)s)
          AND (%(surface_min)s::numeric IS NULL OR b.surface >= %(surface_min)s)
          AND (%(chambres_min)s::int IS NULL OR b.chambres >= %(chambres_min)s)
          AND (%(jardin)s::boolean IS NULL OR b.jardin = %(jardin)s)
        ORDER BY (%(communes)s::text[] IS NOT NULL AND b.commune = ANY(%(communes)s)) DESC, b.prix
        LIMIT %(n)s""",
        {"type": recherche["type"], "transaction": recherche["transaction"],
         "communes": recherche["communes"] or None, "prix_max": recherche["prix_max"],
         "surface_min": recherche["surface_min"], "chambres_min": recherche["chambres_min"],
         "jardin": recherche["jardin"], "n": n},
    )


# ---------------------------------------------------------------------------
# Créneaux de visite
# ---------------------------------------------------------------------------
_SQL_CRENEAUX = f"""
SELECT id, agent_id, debut FROM creneaux
WHERE agent_id = %(agent)s
  AND statut = 'libre'
  AND debut > now()
  AND (%(debut)s::date IS NULL OR (debut AT TIME ZONE '{FUSEAU}')::date >= %(debut)s)
  AND (%(fin)s::date   IS NULL OR (debut AT TIME ZONE '{FUSEAU}')::date <= %(fin)s)
  AND (%(jours)s::int[] IS NULL OR extract(isodow FROM debut AT TIME ZONE '{FUSEAU}') = ANY(%(jours)s))
  AND (%(heure)s::int IS NULL OR extract(hour FROM debut AT TIME ZONE '{FUSEAU}') = %(heure)s)
  AND (%(moment)s::text IS NULL OR
       CASE WHEN extract(hour FROM debut AT TIME ZONE '{FUSEAU}') < 12 THEN 'matin' ELSE 'apres-midi' END
       = %(moment)s)
ORDER BY debut
LIMIT %(limite)s"""


def _creneaux(agent_id, debut=None, fin=None, jours=None, moment=None, limite=NB_CRENEAUX, heure=None):
    return query(_SQL_CRENEAUX, {
        "heure": int(heure[:2]) if heure else None,
        "agent": agent_id, "debut": debut, "fin": fin,
        "jours": [JOURS.index(j) + 1 for j in jours] if jours else None,   # lundi = 1 (ISO)
        "moment": moment, "limite": limite,
    })


def _varier(candidats, n=NB_CRENEAUX):
    """Préfère des jours différents (un prospect choisit plus facilement entre lundi,
    mercredi et samedi qu'entre 14 h, 15 h et 16 h le même lundi), puis complète."""
    choisis, jours_pris = [], set()
    for c in candidats:
        jour = c["debut"].astimezone(ZoneInfo(FUSEAU)).date()
        if jour not in jours_pris:
            choisis.append(c)
            jours_pris.add(jour)
        if len(choisis) == n:
            break
    for c in candidats:
        if len(choisis) == n:
            break
        if c not in choisis:
            choisis.append(c)
    return sorted(choisis, key=lambda c: c["debut"])


def proposer_creneaux(agent_id, visite):
    """Une seule fonction pour tous les cas de RDV.

    Renvoie {"date_demandee", "date_ok" (créneau ou None), "creneaux" (alternatives),
             "contraintes_respectees"}.
    1. date précise (et heure précise si demandée) libre -> date_ok, pas d'alternatives
    2. date précise prise        -> alternatives à partir de cette date, avec les autres contraintes
    3. période / jours / moment  -> les 3 premiers créneaux qui respectent tout
    4. rien ne convient          -> les 3 prochains créneaux, contraintes_respectees = False
    """
    res = {"date_demandee": None, "date_ok": None, "creneaux": [], "contraintes_respectees": True}

    for d in visite["dates_precises"]:
        trouve = _creneaux(agent_id, d, d, None, None if visite["heure"] else visite["moment"], 1,
                           visite["heure"])
        if trouve:
            res["date_demandee"], res["date_ok"] = d, trouve[0]
            return res
    if visite["dates_precises"]:
        res["date_demandee"] = visite["dates_precises"][0]

    debut, fin = visite["periode_debut"], visite["periode_fin"]
    if res["date_demandee"] and not debut:
        debut = max(date.fromisoformat(res["date_demandee"]) - timedelta(days=3),
                    date.today() + timedelta(days=1)).isoformat()

    res["creneaux"] = _varier(_creneaux(agent_id, debut, fin, visite["jours"], visite["moment"], limite=40))
    a_des_contraintes = any([debut, fin, visite["jours"], visite["moment"]])
    if not res["creneaux"] and a_des_contraintes:
        res["creneaux"] = _varier(_creneaux(agent_id, limite=40))
        res["contraintes_respectees"] = False
    return res


def creneau_appartient(creneau_id, agent_id):
    """Vérification finale : un créneau proposé doit être libre, futur, et à cet agent."""
    return query_one(
        "SELECT 1 FROM creneaux WHERE id = %s AND agent_id = %s AND statut = 'libre' AND debut > now()",
        (creneau_id, agent_id),
    ) is not None


def agent(agent_id):
    return query_one("SELECT * FROM agents WHERE id = %s", (agent_id,))
