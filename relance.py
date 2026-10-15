"""Alertes "nouveau bien" et purge RGPD. Lancé par un job toutes les heures.

Détection : on compare la table `biens` à `etat_alertes`, le dernier état vu.
  - bien absent de etat_alertes              -> nouveau
  - prix plus bas qu'au dernier passage       -> baisse
  - était indisponible, redevenu disponible   -> retour
L'événement est mémorisé avec sa date. Pendant FENETRE_EVENEMENT_JOURS, le bien reste
candidat : un prospect déjà alerté cette semaine le recevra au passage suivant.
Seuls les biens DISPONIBLES déclenchent une alerte.

Au tout premier lancement, etat_alertes est vide : on l'initialise SANS alerter,
sinon tous les biens du portefeuille seraient "nouveaux" et chaque prospect
recevrait un mail avec 40 biens.
"""
from collections import defaultdict

from config import (AGENT_PAR_DEFAUT, CONSERVATION_MOIS, DELAI_ENTRE_ALERTES_JOURS,
                    TOLERANCE_PRIX, TOLERANCE_SURFACE)
from db import query, query_one
from templates import T, format_prix, ligne_bien, txt
from workflow import enregistrer

FENETRE_EVENEMENT_JOURS = 14


def detecter_changements():
    """Met à jour etat_alertes et y enregistre les nouveaux événements.
    Renvoie le nombre d'événements détectés à ce passage."""
    if query_one("SELECT count(*) AS n FROM etat_alertes")["n"] == 0:
        query("INSERT INTO etat_alertes (bien_id, prix, statut) SELECT id, prix, statut FROM biens")
        return 0
    lignes = query(
        """WITH nouveaux AS (
               INSERT INTO etat_alertes (bien_id, prix, statut, evenement, evenement_le)
               SELECT b.id, b.prix, b.statut,
                      CASE WHEN b.statut = 'disponible' THEN 'nouveau' END,
                      CASE WHEN b.statut = 'disponible' THEN now() END
               FROM biens b WHERE NOT EXISTS (SELECT 1 FROM etat_alertes e WHERE e.bien_id = b.id)
               RETURNING evenement),
           modifies AS (
               UPDATE etat_alertes e SET
                   evenement = CASE
                       WHEN b.statut = 'disponible' AND e.statut <> 'disponible' THEN 'retour'
                       WHEN b.statut = 'disponible' AND b.prix < e.prix THEN 'baisse'
                       ELSE e.evenement END,
                   evenement_le = CASE
                       WHEN b.statut = 'disponible' AND (e.statut <> 'disponible' OR b.prix < e.prix)
                       THEN now() ELSE e.evenement_le END,
                   prix_avant = CASE
                       WHEN b.statut = 'disponible' AND e.statut = 'disponible' AND b.prix < e.prix
                       THEN e.prix ELSE e.prix_avant END,
                   prix = b.prix, statut = b.statut, vu_le = now()
               FROM biens b
               WHERE b.id = e.bien_id AND (b.prix <> e.prix OR b.statut <> e.statut)
               RETURNING e.evenement_le = now() AS evenement_maintenant)   -- now() = début de la transaction
           SELECT (SELECT count(*) FROM nouveaux WHERE evenement IS NOT NULL)
                + (SELECT count(*) FROM modifies WHERE evenement_maintenant) AS n"""
    )
    return lignes[0]["n"]


def biens_candidats():
    """Biens disponibles avec un événement récent : (bien, raison, ancien_prix)."""
    lignes = query(
        """SELECT b.*, e.evenement, e.prix_avant FROM biens b
           JOIN etat_alertes e ON e.bien_id = b.id
           WHERE b.statut = 'disponible' AND e.evenement IS NOT NULL
             AND e.evenement_le > now() - make_interval(days => %s)""",
        (FENETRE_EVENEMENT_JOURS,),
    )
    return [(b, b["evenement"], b["prix_avant"]) for b in lignes]


def prospects_interesses(bien, raison):
    """Prospects dont les critères acceptent ce bien.

    La tolérance est appliquée côté BIEN, dans le seul sens utile :
      - prix : le bien peut dépasser le budget max de 10 %  -> prix_bas = prix * 0.90
      - surface : le bien peut être 10 % sous le minimum     -> surface_haute = surface * 1.10
    Pas de tolérance sur le type, la transaction, les chambres ni le jardin.
    """
    return query(
        """SELECT p.* FROM prospects p
           WHERE p.consentement_alertes AND NOT p.desinscrit AND p.email IS NOT NULL
             AND p.crit_origine IS NOT NULL
             AND (p.crit_type IS NULL         OR p.crit_type = %(type)s)
             AND (p.crit_transaction IS NULL  OR p.crit_transaction = %(transaction)s)
             AND (p.crit_communes IS NULL     OR %(commune)s = ANY(p.crit_communes))
             AND (p.crit_prix_max IS NULL     OR p.crit_prix_max >= %(prix_bas)s)
             AND (p.crit_surface_min IS NULL  OR p.crit_surface_min <= %(surface_haute)s)
             AND (p.crit_chambres_min IS NULL OR p.crit_chambres_min <= %(chambres)s)
             AND (p.crit_jardin IS NULL OR p.crit_jardin = false OR %(jardin)s)
             AND NOT EXISTS (SELECT 1 FROM alertes_envoyees x
                             WHERE x.prospect_id = p.id AND x.bien_id = %(id)s AND x.raison = %(raison)s)""",
        {"type": bien["type"], "transaction": bien["transaction"], "commune": bien["commune"],
         "prix_bas": float(bien["prix"]) * (1 - TOLERANCE_PRIX),
         "surface_haute": float(bien["surface"]) * (1 + TOLERANCE_SURFACE),
         "chambres": bien["chambres"], "jardin": bien["jardin"], "id": bien["id"], "raison": raison},
    )


def peut_recevoir(prospect):
    """Au plus une alerte par semaine et par prospect."""
    return query_one(
        """SELECT 1 FROM prospects WHERE id = %s
           AND (derniere_alerte_le IS NULL OR derniere_alerte_le < now() - make_interval(days => %s))""",
        (prospect["id"], DELAI_ENTRE_ALERTES_JOURS),
    ) is not None


def composer_alerte(prospect, elements):
    """elements : liste de (bien, raison, ancien_prix). Un seul mail par prospect."""
    langue = prospect["langue"] if prospect["langue"] in T else "fr"
    lignes = []
    for bien, raison, ancien in elements:
        if raison == "baisse":
            detail = txt(langue, "raison_baisse", ancien=format_prix({**bien, "prix": ancien}, langue))
        else:
            detail = T[langue]["raison_" + raison]
        lignes.append(f"{ligne_bien(bien, langue)} ({detail})")
    agent_id = elements[0][0]["agent_id"]
    agent = query_one("SELECT * FROM agents WHERE id = %s", (agent_id,)) or \
        query_one("SELECT * FROM agents WHERE id = %s", (AGENT_PAR_DEFAUT,))
    salutation = (txt(langue, "salutation_nom", nom=prospect["nom"]) if prospect["nom"]
                  else txt(langue, "salutation"))
    corps = "\n\n".join([
        salutation,
        txt(langue, "alerte_intro"),
        "\n".join(lignes),
        txt(langue, "alerte_fin"),
        txt(langue, "politesse", agent=agent["nom"]),
        txt(langue, "stop"),
        txt(langue, "rgpd"),
    ])
    return agent, {
        "type": "alerte", "message_id": None, "agent_id": agent["id"],
        "prospect_id": prospect["id"], "destinataire": prospect["email"], "langue": langue,
        "sujet": txt(langue, "sujet_alerte"), "corps": corps,
        "note_agent": "Alerte automatique : " + ", ".join(f"{b['reference']} ({r})" for b, r, _ in elements),
        "statut": "a_valider",   # ALERTES_ENVOI_AUTO = False : l'agent valide le premier mois
    }


def lancer():
    """Un passage du job. Renvoie le nombre de brouillons d'alerte créés."""
    detecter_changements()
    par_prospect = defaultdict(list)
    prospects = {}
    for bien, raison, ancien in biens_candidats():
        for p in prospects_interesses(bien, raison):
            par_prospect[p["id"]].append((bien, raison, ancien))
            prospects[p["id"]] = p

    crees = 0
    for pid, elements in par_prospect.items():
        prospect = prospects[pid]
        if not peut_recevoir(prospect):
            continue   # reporté : rien n'est noté dans alertes_envoyees, il repartira au prochain passage
        agent, brouillon = composer_alerte(prospect, elements)
        enregistrer(brouillon, agent)
        for bien, raison, _ in elements:
            query("""INSERT INTO alertes_envoyees (prospect_id, bien_id, raison) VALUES (%s, %s, %s)
                     ON CONFLICT DO NOTHING""", (pid, bien["id"], raison))
        query("UPDATE prospects SET derniere_alerte_le = now() WHERE id = %s", (pid,))
        crees += 1
    return crees


def purger():
    """RGPD : supprime les prospects sans contact depuis CONSERVATION_MOIS mois
    (leurs brouillons et alertes partent avec, ON DELETE CASCADE)."""
    lignes = query(
        "DELETE FROM prospects WHERE dernier_contact_le < now() - make_interval(months => %s) RETURNING id",
        (CONSERVATION_MOIS,),
    )
    return len(lignes)
