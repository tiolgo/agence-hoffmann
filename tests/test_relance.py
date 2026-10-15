"""Alertes "nouveau bien" et purge RGPD (vraie base, pas de LLM)."""
import relance
from db import query, query_one


def ajouter_bien(ref, **champs):
    valeurs = {"type": "maison", "transaction": "vente", "commune": "Diekirch", "prix": 620000,
               "surface": 150, "chambres": 4, "jardin": True, "garage": True, "cave": True,
               "terrasse": False, "annee_construction": 2000, "classe_energie": "C",
               "statut": "disponible", "agent_id": 2}
    valeurs.update(champs)
    return query_one(
        """INSERT INTO biens (reference, type, transaction, commune, prix, surface, chambres, jardin,
                              garage, cave, terrasse, annee_construction, classe_energie, statut, agent_id)
           VALUES (%(ref)s, %(type)s, %(transaction)s, %(commune)s, %(prix)s, %(surface)s, %(chambres)s,
                   %(jardin)s, %(garage)s, %(cave)s, %(terrasse)s, %(annee_construction)s,
                   %(classe_energie)s, %(statut)s, %(agent_id)s) RETURNING *""",
        {"ref": ref, **valeurs},
    )


def alertes_pour(email):
    return query("""SELECT b.* FROM brouillons b JOIN prospects p ON p.id = b.prospect_id
                    WHERE b.type = 'alerte' AND p.email = %s""", (email,))


def test_premier_passage_n_alerte_personne(base_propre):
    assert relance.lancer() == 0
    assert query_one("SELECT count(*) AS n FROM etat_alertes")["n"] == 40


def test_nouveau_bien_alerte_seulement_les_bons_prospects(base_propre):
    relance.lancer()
    ajouter_bien("DIK-2099")                     # maison, Diekirch, 620 000 €, 4 ch., jardin
    assert relance.lancer() == 1
    alertes = alertes_pour("jean.schmit@mail.example")
    assert len(alertes) == 1 and "DIK-2099" in alertes[0]["corps"]
    assert alertes[0]["statut"] == "a_valider" and "STOP" in alertes[0]["corps"]
    # Luc est désinscrit, Sofia n'a pas consenti, Petra cherche un appartement
    for email in ("luc.bauer@mail.example", "sofia.martins@mail.example", "petra.klein@mail.example"):
        assert alertes_pour(email) == []
    assert relance.lancer() == 0                 # jamais deux fois le même bien


def test_tolerance_prix_cote_bien(base_propre):
    relance.lancer()
    ajouter_bien("DIK-2098", prix=700000)       # budget de Jean : 650 000 -> 700 000 * 0,9 = 630 000 <= 650 000
    ajouter_bien("DIK-2097", prix=760000)       # 760 000 * 0,9 = 684 000 > 650 000 : trop cher
    relance.lancer()
    corps = alertes_pour("jean.schmit@mail.example")[0]["corps"]
    assert "DIK-2098" in corps and "DIK-2097" not in corps


def test_pas_de_tolerance_sur_le_type(base_propre):
    relance.lancer()
    ajouter_bien("DIK-2096", type="appartement", prix=400000, jardin=False)
    relance.lancer()
    assert alertes_pour("jean.schmit@mail.example") == []
    assert "DIK-2096" in alertes_pour("petra.klein@mail.example")[0]["corps"]


def test_regroupement_et_plafond_hebdomadaire(base_propre):
    relance.lancer()
    ajouter_bien("DIK-2095")
    ajouter_bien("ETB-1095", commune="Ettelbruck")
    assert relance.lancer() == 1                                  # un seul mail pour deux biens
    corps = alertes_pour("jean.schmit@mail.example")[0]["corps"]
    assert "DIK-2095" in corps and "ETB-1095" in corps

    # Baisse de prix 2 jours plus tard : Jean a déjà reçu une alerte cette semaine
    query("UPDATE biens SET prix = 600000 WHERE reference = 'DIK-2012'")
    assert relance.lancer() == 0
    # Une semaine passe : l'alerte reportée part au passage suivant (rien n'est perdu)
    query("UPDATE prospects SET derniere_alerte_le = now() - interval '8 days'")
    assert relance.lancer() == 1
    derniere = alertes_pour("jean.schmit@mail.example")[-1]["corps"]
    assert "DIK-2012" in derniere and "615 000" in derniere.replace(" ", " ")   # ancien prix cité


def test_retour_en_disponibilite(base_propre):
    relance.lancer()
    query("UPDATE biens SET statut = 'disponible', prix = 640000 WHERE reference = 'DIK-2015'")
    relance.lancer()
    corps = alertes_pour("jean.schmit@mail.example")[0]["corps"]
    assert "DIK-2015" in corps and "de nouveau disponible" in corps


def test_purge_rgpd(base_propre):
    query("UPDATE prospects SET dernier_contact_le = now() - interval '13 months' WHERE nom = 'Luc Bauer'")
    assert relance.purger() == 1
    assert query_one("SELECT 1 FROM prospects WHERE nom = 'Luc Bauer'") is None
