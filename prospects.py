"""Prospects : dédoublonnage, critères de recherche, consentement aux alertes.

Règles (validées avec Claudine) :
- même email -> même personne ;
- même téléphone (après normalisation) -> même personne ;
- même nom seul -> PAS suffisant ;
- même téléphone mais nom différent -> on rattache, mais on le signale à l'agent
  (téléphone de bureau ou de famille possible).
"""
import re

from db import query, query_one
from extraction import a_des_criteres, sans_accents


def normaliser_email(email):
    return email.strip().lower() if email else None


def normaliser_telephone(tel):
    """'+352 621 12 34 56', '00352621123456' et '621123456' -> '+352621123456'."""
    if not tel:
        return None
    t = re.sub(r"[^\d+]", "", tel)
    if t.startswith("00"):
        t = "+" + t[2:]
    if t.startswith("+"):
        return t if len(t) > 7 else None
    if len(t) == 9 and t.startswith("6"):        # mobile luxembourgeois
        return "+352" + t
    if len(t) in (6, 8):                         # fixe luxembourgeois
        return "+352" + t
    return t if len(t) >= 6 else None            # format étranger sans indicatif : gardé tel quel


def _noms_proches(a, b):
    if not a or not b:
        return True
    mots_a = set(sans_accents(a).lower().split())
    mots_b = set(sans_accents(b).lower().split())
    return bool(mots_a & mots_b)


def trouver_ou_creer(contact, langue):
    """Renvoie (prospect, 'nouveau' | 'existant', notes) ou (None, None, notes)."""
    notes = []
    email = normaliser_email(contact.get("email"))
    tel = normaliser_telephone(contact.get("telephone"))
    nom = contact.get("nom")

    par_email = query_one("SELECT * FROM prospects WHERE email = %s", (email,)) if email else None
    par_tel = query_one("SELECT * FROM prospects WHERE telephone = %s", (tel,)) if tel else None

    if par_email:
        prospect, statut = par_email, "existant"
        if par_tel and par_tel["id"] != par_email["id"]:
            notes.append(f"Le téléphone {tel} appartient déjà à une autre fiche "
                         f"({par_tel['nom']}, #{par_tel['id']}) : fiches à fusionner ?")
            tel = None
    elif par_tel:
        prospect, statut = par_tel, "existant"
        if not _noms_proches(nom, par_tel["nom"]):
            notes.append(f"Même téléphone que la fiche « {par_tel['nom']} » mais nom différent "
                         f"(« {nom} ») : vérifier qu'il s'agit de la même personne.")
        if email and par_tel["email"] and email != par_tel["email"]:
            notes.append(f"Nouvelle adresse {email} (fiche : {par_tel['email']}) : la fiche garde l'ancienne.")
            email = None
    elif email or tel:
        prospect = query_one(
            "INSERT INTO prospects (nom, email, telephone, langue) VALUES (%s, %s, %s, %s) RETURNING *",
            (nom, email, tel, langue),
        )
        return prospect, "nouveau", notes
    else:
        notes.append("Ni email ni téléphone exploitables : prospect non enregistré.")
        return None, None, notes

    # Fiche existante : on complète ce qui manque, on ne remplace jamais une valeur connue
    prospect = query_one(
        """UPDATE prospects SET
               nom = COALESCE(nom, %(nom)s),
               email = COALESCE(email, %(email)s),
               telephone = COALESCE(telephone, %(tel)s),
               langue = %(langue)s,
               dernier_contact_le = now()
           WHERE id = %(id)s RETURNING *""",
        {"nom": nom, "email": email, "tel": tel, "langue": langue, "id": prospect["id"]},
    )
    return prospect, statut, notes


def criteres_depuis_bien(bien):
    """Critères déduits d'une demande de visite : on élargit, une visite ne dit pas tout."""
    return {
        "type": bien["type"],
        "transaction": bien["transaction"],
        "communes": [bien["commune"]],
        "prix_max": round(float(bien["prix"]) * 1.10),
        "surface_min": None,
        "chambres_min": bien["chambres"],
        "jardin": None,
    }


CHAMPS_CRITERES = ("type", "transaction", "communes", "prix_max", "surface_min", "chambres_min", "jardin")


def nb_criteres(recherche):
    return sum(1 for k in CHAMPS_CRITERES if recherche.get(k) not in (None, []))


def criteres_du_prospect(prospect):
    """Les critères enregistrés, au format d'une recherche extraite."""
    return {"type": prospect["crit_type"], "transaction": prospect["crit_transaction"],
            "communes": prospect["crit_communes"] or [], "prix_max": prospect["crit_prix_max"],
            "surface_min": prospect["crit_surface_min"], "chambres_min": prospect["crit_chambres_min"],
            "jardin": prospect["crit_jardin"], "taille": None, "interprete": False}


def maj_criteres(prospect, recherche, origine):
    """Un seul jeu de critères par prospect. Renvoie True si les critères ont été remplacés.

    - critères déclarés (ou interprétés) : ils REMPLACENT tout le jeu, sans fusion ;
      SAUF s'ils sont partiels (un seul critère, ex. "je cherche toujours une maison")
      alors que des critères déclarés existent déjà : on garde l'ancien jeu complet ;
    - critères déduits d'une visite : seulement s'il n'existe pas de critères déclarés.
    """
    if not a_des_criteres(recherche):
        return False
    deja_declare = prospect["crit_origine"] in ("declare", "interprete")
    if origine == "deduit" and deja_declare:
        return False
    if origine != "deduit" and deja_declare and nb_criteres(recherche) < 2:
        return False
    query(
        """UPDATE prospects SET crit_type = %(type)s, crit_transaction = %(transaction)s,
               crit_communes = %(communes)s, crit_prix_max = %(prix_max)s,
               crit_surface_min = %(surface_min)s, crit_chambres_min = %(chambres_min)s,
               crit_jardin = %(jardin)s, crit_origine = %(origine)s, crit_maj_le = now()
           WHERE id = %(id)s""",
        {**{k: recherche.get(k) for k in ("type", "transaction", "prix_max", "surface_min",
                                         "chambres_min", "jardin")},
         "communes": recherche.get("communes") or None,
         "origine": origine, "id": prospect["id"]},
    )
    return True


def maj_consentement(prospect, reponse):
    """reponse : 'oui', 'non' ou None (rien dit)."""
    if reponse == "oui":
        query("""UPDATE prospects SET consentement_alertes = true, consentement_le = now(),
                     desinscrit = false WHERE id = %s""", (prospect["id"],))
    elif reponse == "non":
        query("UPDATE prospects SET consentement_alertes = false WHERE id = %s", (prospect["id"],))


def desinscrire(email):
    """Réponse STOP à une alerte."""
    query("""UPDATE prospects SET desinscrit = true, consentement_alertes = false
             WHERE email = %s""", (normaliser_email(email),))


def recharger(prospect_id):
    return query_one("SELECT * FROM prospects WHERE id = %s", (prospect_id,))
