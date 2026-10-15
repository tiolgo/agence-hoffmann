"""Traitement d'un mail, de bout en bout.

mail -> extraction LLM + contrôles -> prospect -> biens (SQL) -> blocs de template
     -> vérifications finales -> brouillon dans la boîte de l'agent

Le LLM n'intervient que dans extraction.py. Ici, tout est décidé par le code.
"""
import re
from datetime import date

import biens as B
import prospects as P
from config import AGENT_PAR_DEFAUT, DOMAINE_AGENCE, LANGUES, MAIL_SOURCE
from db import query_one
from extraction import REGEX_EMAIL, ExtractionInvalide, a_des_criteres, est_portail, extraire
from input import deja_traite, marquer_traite
from templates import T, bloc_infos_bien, bloc_questions, format_creneau, format_date, ligne_bien, txt

REGEX_STOP = re.compile(r"^\W*stop\W*$", re.I)
MARQUEUR_NOTE = "=== NOTE INTERNE – À SUPPRIMER AVANT ENVOI ==="


def est_stop(mail):
    premiere_ligne = next((l for l in mail["corps"].splitlines() if l.strip()), "")
    return bool(REGEX_STOP.match(premiere_ligne))


# ---------------------------------------------------------------------------
# Blocs de visite
# ---------------------------------------------------------------------------
def bloc_visite(bien, visite, langue):
    """Renvoie (texte, créneaux proposés)."""
    res = B.proposer_creneaux(bien["agent_id"], visite)
    ref = bien["reference"]
    if res["date_ok"]:
        jour, heure = format_creneau(res["date_ok"]["debut"], langue)
        return ("\n".join([txt(langue, "visite_date_ok", ref=ref, date=jour, heure=heure),
                           txt(langue, "visite_reserve")]), [res["date_ok"]])

    if not res["creneaux"]:
        return txt(langue, "visite_sans_creneau"), []

    if res["date_demandee"]:
        demandee = format_date(date.fromisoformat(res["date_demandee"]), langue)
        if visite["heure"]:
            h, m = (int(x) for x in visite["heure"].split(":"))
            demandee = txt(langue, "a_heure", date=demandee, heure=T[langue]["format_heure"].format(h=h, m=m))
        entete = txt(langue, "visite_date_prise", ref=ref, date=demandee)
    elif not res["contraintes_respectees"]:
        entete = txt(langue, "visite_hors_preferences", ref=ref)
    else:
        entete = txt(langue, "visite_proposition", ref=ref)
    lignes = [entete]
    for c in res["creneaux"]:
        jour, heure = format_creneau(c["debut"], langue)
        lignes.append(txt(langue, "ligne_creneau", date=jour, heure=heure))
    lignes.append(txt(langue, "visite_reserve"))
    return "\n".join(lignes), res["creneaux"]


# ---------------------------------------------------------------------------
# Composition du brouillon
# ---------------------------------------------------------------------------
def composer(extraction, biens_valides, prospect, agent):
    """Assemble les blocs. Renvoie (sujet, corps, créneaux proposés, notes)."""
    langue = extraction["langue"]
    v, r = extraction["visite"], extraction["recherche"]
    notes, creneaux = [], []
    nom = prospect["nom"] if prospect and prospect["nom"] else extraction["contact"]["nom"]
    blocs = [txt(langue, "salutation_nom", nom=nom) if nom else txt(langue, "salutation"),
             txt(langue, "merci")]
    propose_quelque_chose = False

    for bien in biens_valides:
        if bien["statut"] != "disponible":
            lignes = [txt(langue, "bien_indisponible", ref=bien["reference"], commune=bien["commune"],
                          statut=T[langue][bien["statut"]])]
            similaires = B.chercher_similaires(bien)
            if similaires:
                lignes.append(txt(langue, "similaires_intro"))
                lignes += [ligne_bien(s, langue) for s in similaires]
                propose_quelque_chose = True
            else:
                lignes.append(txt(langue, "aucun_similaire"))
            blocs.append("\n".join(lignes))
            continue

        blocs.append(bloc_infos_bien(bien, langue))
        if extraction["questions_bien"]:
            blocs.append(bloc_questions(bien, extraction["questions_bien"], langue))
        if v["demande"]:
            texte, proposes = bloc_visite(bien, v, langue)
            blocs.append(texte)
            creneaux += proposes
            if bien["agent_id"] != agent["id"]:
                notes.append(f"La visite de {bien['reference']} est gérée par {bien['agent_nom']} "
                             "(créneaux proposés dans son agenda).")

    if not biens_valides:
        if a_des_criteres(r):
            resultats = B.chercher_par_criteres(r)
            if resultats:
                blocs.append("\n".join([txt(langue, "recherche_intro")] + [ligne_bien(b, langue) for b in resultats]))
                propose_quelque_chose = True
            else:
                blocs.append(txt(langue, "recherche_aucun"))
            if r.get("interprete"):
                blocs.append(txt(langue, "precision_surface"))
        else:
            blocs.append(txt(langue, "demande_generique"))
            if not extraction["autres_questions"]:
                notes.append("Aucune demande reconnue automatiquement : lire le mail d'origine.")

    # Proposer les alertes uniquement à qui a un projet et ne les a ni acceptées ni refusées
    if (prospect and not prospect["consentement_alertes"] and not prospect["desinscrit"]
            and extraction["alertes"] is None
            and (a_des_criteres(r) or propose_quelque_chose or biens_valides)):
        blocs.append(txt(langue, "question_alertes"))

    blocs.append(txt(langue, "politesse", agent=agent["nom"]))
    blocs.append(txt(langue, "rgpd"))

    refs = [b["reference"] for b in biens_valides]
    sujet = txt(langue, "sujet_reponse", refs=", ".join(refs)) if refs else txt(langue, "sujet_recherche")
    return sujet, "\n\n".join(blocs), creneaux, notes


def verifier(brouillon, agent, creneaux):
    """Dernières vérifications avant d'enregistrer. Renvoie la liste des problèmes."""
    problemes = []
    if not brouillon["corps"].strip():
        problemes.append("corps vide")
    if "{" in brouillon["corps"] or "}" in brouillon["corps"]:
        problemes.append("variable de template non remplie")
    if brouillon["langue"] not in LANGUES:
        problemes.append("langue inconnue")
    if not agent or not agent.get("email"):
        problemes.append("agent responsable introuvable")
    if not brouillon["destinataire"] or not REGEX_EMAIL.match(brouillon["destinataire"]):
        problemes.append("destinataire manquant ou invalide")
    for c in creneaux:
        if not B.creneau_appartient(c["id"], c["agent_id"]):
            problemes.append(f"créneau {c['id']} plus libre ou hors agenda")
    return problemes


def enregistrer(brouillon, agent):
    ligne = query_one(
        """INSERT INTO brouillons (type, message_id, agent_id, prospect_id, destinataire, langue,
                                   sujet, corps, note_agent, statut)
           VALUES (%(type)s, %(message_id)s, %(agent_id)s, %(prospect_id)s, %(destinataire)s,
                   %(langue)s, %(sujet)s, %(corps)s, %(note_agent)s, %(statut)s)
           RETURNING id""",
        brouillon,
    )
    if MAIL_SOURCE == "graph":
        import outlook
        corps = brouillon["corps"]
        if brouillon["note_agent"]:
            corps = f"{MARQUEUR_NOTE}\n{brouillon['note_agent']}\n{'=' * len(MARQUEUR_NOTE)}\n\n{corps}"
        outlook.creer_brouillon(agent["email"], brouillon["destinataire"], brouillon["sujet"], corps)
    return ligne["id"]


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------
def traiter_mail(mail):
    """Traite un mail. Renvoie un petit résumé (dict), ou None si déjà traité."""
    if deja_traite(mail["message_id"]):
        return None
    expediteur = mail["expediteur"].lower()

    if expediteur.endswith("@" + DOMAINE_AGENCE):
        marquer_traite(mail["message_id"], "ignore", "mail interne")
        return {"statut": "ignore"}

    if est_stop(mail):
        P.desinscrire(expediteur)
        marquer_traite(mail["message_id"], "ignore", "désinscription des alertes")
        return {"statut": "desinscription"}

    # 1. Extraction + contrôles (seul passage par le LLM)
    try:
        extraction, notes = extraire(mail, B.communes_connues())
    except ExtractionInvalide as err:
        return _brouillon_manuel(mail, f"Extraction impossible ({err}) : traiter ce mail à la main.")

    langue = extraction["langue"]
    r = extraction["recherche"]

    # 2. Prospect (avant le brouillon : le brouillon dépend de ce qu'on sait de lui)
    prospect, statut_prospect, notes_prospect = P.trouver_ou_creer(extraction["contact"], langue)
    notes += notes_prospect

    # 3. Biens cités
    trouves = B.trouver_biens(extraction["references"])
    for ref in extraction["references"]:
        if ref not in trouves:
            notes.append(f"Référence {ref} introuvable dans notre base.")
    biens_valides = [trouves[ref] for ref in extraction["references"] if ref in trouves]

    # 4. Critères et consentement
    if prospect:
        if a_des_criteres(r):
            remplace = P.maj_criteres(prospect, r, "interprete" if r.get("interprete") else "declare")
            if not remplace:
                # Critères partiels : on répond avec le jeu complet déjà enregistré
                extraction["recherche"] = r = P.criteres_du_prospect(prospect)
                notes.append("Critères partiels dans le mail : recherche faite avec les critères "
                             f"enregistrés le {prospect['crit_maj_le']:%d/%m/%Y}.")
        elif biens_valides:
            P.maj_criteres(prospect, P.criteres_depuis_bien(biens_valides[0]), "deduit")
        P.maj_consentement(prospect, extraction["alertes"])
        prospect = P.recharger(prospect["id"])

    # Simple réponse "oui" à la question des alertes : rien d'autre à préparer
    rien_a_repondre = (not biens_valides and not extraction["references"] and not a_des_criteres(r)
                       and not extraction["visite"]["demande"] and not extraction["autres_questions"])
    if rien_a_repondre and extraction["alertes"] in ("oui", "non") and prospect:
        marquer_traite(mail["message_id"], "ignore", f"réponse aux alertes : {extraction['alertes']}")
        return {"statut": "consentement", "alertes": extraction["alertes"]}

    # 5. Composition
    agent = B.agent(biens_valides[0]["agent_id"] if biens_valides else AGENT_PAR_DEFAUT)
    sujet, corps, creneaux, notes_compo = composer(extraction, biens_valides, prospect, agent)
    notes += notes_compo
    for q in extraction["autres_questions"]:
        notes.append(f"Question à traiter : « {q} »")

    entete = [f"Prospect {statut_prospect or 'non enregistré'}"
              + (f" (#{prospect['id']})" if prospect else "")
              + (" – via portail" if est_portail(mail) else "")]
    brouillon = {
        "type": "reponse",
        "message_id": mail["message_id"],
        "agent_id": agent["id"],
        "prospect_id": prospect["id"] if prospect else None,
        "destinataire": extraction["contact"]["email"],
        "langue": langue,
        "sujet": sujet,
        "corps": corps,
        "statut": "a_valider",
    }

    # 6. Vérifications finales
    problemes = verifier(brouillon, agent, creneaux)
    if problemes:
        brouillon["statut"] = "manuel"
        notes.append("Vérification finale : " + "; ".join(problemes) + ".")
    brouillon["note_agent"] = "\n".join(entete + [f"- {n}" for n in notes])

    brouillon_id = enregistrer(brouillon, agent)
    marquer_traite(mail["message_id"], "brouillon" if brouillon["statut"] == "a_valider" else "manuel")
    return {"statut": brouillon["statut"], "brouillon_id": brouillon_id, "agent": agent["nom"],
            "notes": notes}


def _brouillon_manuel(mail, note):
    agent = B.agent(AGENT_PAR_DEFAUT)
    destinataire = None if est_portail(mail) else mail["expediteur"].lower()
    brouillon = {
        "type": "reponse", "message_id": mail["message_id"], "agent_id": agent["id"],
        "prospect_id": None, "destinataire": destinataire, "langue": "fr",
        "sujet": "RE: " + (mail["sujet"] or ""), "corps": "(à rédiger)",
        "note_agent": note, "statut": "manuel",
    }
    brouillon_id = enregistrer(brouillon, agent)
    marquer_traite(mail["message_id"], "manuel", note)
    return {"statut": "manuel", "brouillon_id": brouillon_id, "agent": agent["nom"], "notes": [note]}
