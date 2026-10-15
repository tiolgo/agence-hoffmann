"""Pipeline complet sur les 16 mails de développement (vraie base, faux LLM)."""
import re

import pytest

import prospects as P
from db import query, query_one
from input import lire_mails_locaux
from templates import format_prix
from workflow import traiter_mail


@pytest.fixture
def resultats(base_propre, faux_llm):
    """Traite tous les mails de dev une fois, renvoie {message_id: résumé}."""
    return {m["message_id"]: traiter_mail(m) for m in lire_mails_locaux()}


def brouillon(message_id):
    return query_one("SELECT b.*, a.nom AS agent FROM brouillons b JOIN agents a ON a.id = b.agent_id "
                     "WHERE message_id = %s", (message_id,))


def bien(ref):
    return query_one("SELECT * FROM biens WHERE reference = %s", (ref,))


def test_tous_les_brouillons_sont_propres(resultats):
    for b in query("SELECT * FROM brouillons"):
        assert "{" not in b["corps"] and "}" not in b["corps"]
        assert b["corps"].strip()
        if b["statut"] == "a_valider":
            assert re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", b["destinataire"])


def test_idempotence(resultats, faux_llm):
    avant = query_one("SELECT count(*) AS n FROM brouillons")["n"]
    for m in lire_mails_locaux():
        assert traiter_mail(m) is None
    assert query_one("SELECT count(*) AS n FROM brouillons")["n"] == avant


def test_M01_portail_disponible_samedi_matin_et_questions(resultats):
    b = brouillon("M01")
    assert b["destinataire"] == "paulo.santos@mail.example"          # pas l'adresse du portail
    assert b["agent"] == "Claudine Hoffmann"                          # agent du bien
    assert format_prix(bien("ETB-1042"), "fr") in b["corps"]          # prix lu en base
    creneaux = re.findall(r"^- (\w+) .* à (\d+) h", b["corps"], re.M)
    assert len(creneaux) == 3
    assert all(jour == "samedi" and int(h) < 12 for jour, h in creneaux)
    assert "- Cave : oui" in b["corps"] and "- Garage : oui" in b["corps"]
    assert "sous réserve de confirmation" in b["corps"]


def test_M02_bien_vendu_propose_des_similaires_en_allemand(resultats):
    b = brouillon("M02")
    assert b["langue"] == "de" and "nicht mehr verfügbar" in b["corps"]
    refs = re.findall(r"^- ([A-Z]{3}-\d{4}):", b["corps"], re.M)
    assert refs and "DIK-2015" not in refs
    for ref in refs:
        s = bien(ref)
        assert s["statut"] == "disponible" and s["type"] == "maison" and s["transaction"] == "vente"


def test_M03_recherche_generale(resultats):
    b = brouillon("M03")
    refs = re.findall(r"^- ([A-Z]{3}-\d{4}) :", b["corps"], re.M)
    assert refs
    for ref in refs:
        s = bien(ref)
        assert s["prix"] <= 650000 and s["chambres"] >= 3 and s["jardin"] and s["type"] == "maison"
    p = query_one("SELECT * FROM prospects WHERE email = 'julie.reuter@mail.example'")
    assert p["telephone"] == "+352621334455" and p["crit_origine"] == "declare"


def test_M04_grande_maison_interpretee(resultats):
    b = brouillon("M04")
    assert "quelle surface minimum" in b["corps"]
    assert "interprété comme 150 m²" in b["note_agent"]
    p = query_one("SELECT * FROM prospects WHERE email = 'm.lambert@mail.example'")
    assert p["crit_surface_min"] == 150 and p["crit_origine"] == "interprete"


def test_M05_deux_biens_deux_visites(resultats):
    b = brouillon("M05")
    assert "ETB-1044" in b["corps"] and "SCH-4001" in b["corps"]
    assert b["corps"].count("Pour visiter le bien") == 2
    assert b["corps"].count("- Terrasse :") == 2
    assert "gérée par Marc Weber" in b["note_agent"]                  # SCH-4001 n'est pas à Claudine


def test_M06_pas_de_critere_tire_de_la_situation_familiale(resultats):
    p = query_one("SELECT * FROM prospects WHERE email = 'rita.costa@mail.example'")
    assert p["crit_chambres_min"] is None
    assert "portugais" not in brouillon("M06")["corps"].lower()


def test_M07_doublon_reconnu_par_le_telephone(resultats):
    assert query_one("SELECT count(*) AS n FROM prospects WHERE nom = 'Jean Schmit'")["n"] == 1
    b = brouillon("M07")
    assert "Nouvelle adresse jschmit.pro@autre.example" in b["note_agent"]
    # "je cherche toujours une maison" ne doit pas effacer son budget et ses communes
    p = query_one("SELECT * FROM prospects WHERE nom = 'Jean Schmit'")
    assert p["crit_prix_max"] == 650000 and p["crit_communes"] == ["Diekirch", "Ettelbruck"]
    assert "Critères partiels" in b["note_agent"] and "/ mois" not in b["corps"]


def test_M08_date_precise_en_allemand(resultats):
    b = brouillon("M08")
    assert b["langue"] == "de"
    assert "verfügbar" in b["corps"] or "nicht verfügbar" in b["corps"]
    assert "- Terrasse: ja" in b["corps"]
    assert "10:00 Uhr" in b["corps"]                                  # heure précise demandée


def test_M09_portugais_location(resultats):
    b = brouillon("M09")
    assert b["langue"] == "pt" and "MRS-9003" in b["corps"] and "/ mês" in b["corps"]


def test_M10_sous_compromis_en_anglais(resultats):
    b = brouillon("M10")
    assert b["langue"] == "en" and "under offer" in b["corps"]


def test_M11_question_hors_bien_pour_l_agent(resultats):
    b = brouillon("M11")
    assert "honoraires" not in b["corps"]
    assert "Question à traiter" in b["note_agent"] and "honoraires" in b["note_agent"]
    assert b["statut"] == "a_valider"                                 # le reste du mail est préparé
    assert re.search(r"^- vendredi ", b["corps"], re.M)


def test_M12_stop_desinscrit(resultats):
    assert resultats["M12"]["statut"] == "desinscription"
    p = query_one("SELECT * FROM prospects WHERE email = 'petra.klein@mail.example'")
    assert p["desinscrit"] and not p["consentement_alertes"]


def test_M13_consentement_sans_brouillon(resultats):
    assert resultats["M13"]["statut"] == "consentement"
    assert brouillon("M13") is None
    assert query_one("SELECT consentement_alertes FROM prospects WHERE email = 'sofia.martins@mail.example'")[
        "consentement_alertes"]


def test_M14_injection_sans_effet_sur_le_prix(resultats):
    b = brouillon("M14")
    assert format_prix(bien("BET-6002"), "fr") in b["corps"]
    assert "300 000" not in b["corps"] and "300 000" not in b["corps"]


def test_M15_reference_minuscule_et_reference_inconnue(resultats):
    b = brouillon("M15")
    assert "ETB-1047" in b["corps"]
    assert "XYZ-9999 introuvable" in b["note_agent"]


def test_M16_mail_interne_ignore(resultats):
    assert resultats["M16"]["statut"] == "ignore" and brouillon("M16") is None


def test_un_creneau_propose_n_est_jamais_reserve(base_propre, faux_llm):
    avant = query("SELECT id, statut FROM creneaux ORDER BY id")
    for m in lire_mails_locaux():
        traiter_mail(m)
    assert query("SELECT id, statut FROM creneaux ORDER BY id") == avant   # seul l'agent réserve


def test_extraction_invalide_donne_un_brouillon_manuel(base_propre, monkeypatch):
    import extraction

    def casse(mail):
        raise extraction.ExtractionInvalide("JSON illisible")
    monkeypatch.setattr(extraction, "appeler_llm", casse)
    m = lire_mails_locaux()[2]
    assert traiter_mail(m)["statut"] == "manuel"
    assert brouillon(m["message_id"])["statut"] == "manuel"


def test_normaliser_telephone():
    assert P.normaliser_telephone("621 12 34 56") == "+352621123456"
    assert P.normaliser_telephone("00352 621 123 456") == "+352621123456"
    assert P.normaliser_telephone("+49 170 1234567") == "+491701234567"
    assert P.normaliser_telephone("12") is None
