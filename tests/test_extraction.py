"""Contrôles de l'extraction : fonctions pures, ni base ni LLM."""
import json
from datetime import datetime, timedelta, timezone

import pytest

import extraction as X
from attendus import _vide

COMMUNES = ["Ettelbruck", "Diekirch", "Schieren", "Mersch", "Erpeldange-sur-Sûre"]


def mail(corps, expediteur="client@mail.example", sujet="", reply_to=None):
    return {"message_id": "T", "expediteur": expediteur, "reply_to": reply_to or [],
            "sujet": sujet, "corps": corps, "recu_le": datetime.now(timezone.utc)}


# --- petites fonctions -------------------------------------------------------
def test_telephone_present_tolere_le_formatage():
    assert X.telephone_present("621123456", "appelez le 621 12 34 56")
    assert X.telephone_present("+352 621 12 34 56", "tél : 621.12.34.56")
    assert not X.telephone_present("621999999", "appelez le 621 12 34 56")


@pytest.mark.parametrize("texte, attendu", [
    ("budget 650 000 €", 650000), ("max 650k", 650000), ("650.000 euros", 650000),
    ("1,2 million", 1200000), ("loyer 1 800 €", 1800), ("150 m²", 150),
])
def test_montants(texte, attendu):
    assert attendu in X.montants_dans_texte(texte)


def test_refs_regex_normalise_et_dedoublonne():
    assert X.refs_regex("réf etb 1042, ETB-1042 et DIK2010") == ["ETB-1042", "DIK-2010"]


# --- structure ---------------------------------------------------------------
def test_valider_structure_complete_les_champs():
    e = X.valider_structure({"langue": "xx", "contact": {}, "visite": {}, "recherche": {}})
    assert e["langue"] == "fr" and e["references"] == [] and e["visite"]["demande"] is False


def test_valider_structure_rejette_un_mauvais_type():
    with pytest.raises(ValueError):
        X.valider_structure({"recherche": {"prix_max": "beaucoup"}})


def test_appeler_llm_refait_un_essai_puis_abandonne(monkeypatch):
    reponses = iter(["pas du json", json.dumps(_vide())])
    monkeypatch.setattr(X.ollama, "chat", lambda messages, format=None: next(reponses))
    assert X.appeler_llm(mail("Bonjour"))["langue"] == "fr"

    monkeypatch.setattr(X.ollama, "chat", lambda messages, format=None: "toujours pas")
    with pytest.raises(X.ExtractionInvalide):
        X.appeler_llm(mail("Bonjour"))


# --- portails ------------------------------------------------------------------
def test_lire_portail_fr_et_de():
    fr = mail("Référence annonce : ETB-1042\nType de demande : Visite\nNom : Paulo Santos\n"
              "E-mail : paulo@mail.example\nTéléphone : 621 98 76 54\nMessage :\nBonjour",
              expediteur="notifications@immoportail.example")
    champs = X.lire_portail(fr)
    assert champs["reference"] == "ETB-1042" and champs["email"] == "paulo@mail.example"
    de = mail("Objekt-Nr.: DIK-2015\nName: Thomas Müller\nE-Mail: t@mail.example\nTelefon: 691\n"
              "Nachricht:\nHallo", expediteur="noreply@habitat-nord.example")
    assert X.lire_portail(de)["nom"] == "Thomas Müller"


def test_portail_format_inconnu():
    assert X.lire_portail(mail("Le portail a changé tout son format", expediteur="noreply@habitat-nord.example")) is None


def test_portail_le_prospect_n_est_pas_l_expediteur():
    m = mail("Référence annonce : ETB-1042\nNom : Paulo\nE-mail : paulo@mail.example\nMessage :\nBonjour",
             expediteur="notifications@immoportail.example")
    e, _ = X.controler(X.valider_structure(_vide()), m, COMMUNES, X.lire_portail(m))
    assert e["contact"]["email"] == "paulo@mail.example"
    assert e["references"] == ["ETB-1042"]


def test_portail_format_inconnu_ne_repond_jamais_au_portail():
    m = mail("Nouveau format", expediteur="noreply@habitat-nord.example", reply_to=["vrai@mail.example"])
    e, _ = X.controler(X.valider_structure(_vide()), m, COMMUNES, None)
    assert e["contact"]["email"] == "vrai@mail.example"
    m = mail("Nouveau format", expediteur="noreply@habitat-nord.example")
    e, notes = X.controler(X.valider_structure(_vide()), m, COMMUNES, None)
    assert e["contact"]["email"] is None and notes


# --- contrôles -----------------------------------------------------------------
def test_reference_inventee_retiree():
    brut = _vide()
    brut["references"] = ["ETB-1042", "DIK-9999"]
    e, notes = X.controler(X.valider_structure(brut), mail("Je veux visiter ETB-1042"), COMMUNES)
    assert e["references"] == ["ETB-1042"]
    assert any("DIK-9999" in n for n in notes)


def test_regex_rattrape_une_reference_oubliee():
    e, _ = X.controler(X.valider_structure(_vide()), mail("et la SCH-4001 ?"), COMMUNES)
    assert e["references"] == ["SCH-4001"]


def test_telephone_invente_retire():
    brut = _vide()
    brut["contact"]["telephone"] = "621000000"
    e, notes = X.controler(X.valider_structure(brut), mail("Bonjour, appelez-moi"), COMMUNES)
    assert e["contact"]["telephone"] is None and notes


def test_chambres_deduites_des_enfants_retirees():
    brut = _vide()
    brut["recherche"].update(type="appartement", chambres_min=4)
    m = mail("Nous sommes une famille avec 3 enfants, appartement à Diekirch")
    e, _ = X.controler(X.valider_structure(brut), m, COMMUNES)
    assert e["recherche"]["chambres_min"] is None


def test_budget_absent_du_mail_retire():
    brut = _vide()
    brut["recherche"].update(transaction="vente", prix_max=900000)
    e, _ = X.controler(X.valider_structure(brut), mail("budget 650 000 €"), COMMUNES)
    assert e["recherche"]["prix_max"] is None


def test_date_passee_ou_trop_lointaine():
    brut = _vide()
    hier = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    loin = (datetime.now(timezone.utc) + timedelta(days=200)).date().isoformat()
    brut["visite"]["dates_precises"] = [hier, loin]
    e, notes = X.controler(X.valider_structure(brut), mail("visite ?"), COMMUNES)
    assert e["visite"]["dates_precises"] == [] and len(notes) == 2


def test_grande_maison_interpretee():
    brut = _vide()
    brut["recherche"].update(type="maison", taille="grande")
    e, notes = X.controler(X.valider_structure(brut), mail("une grande maison"), COMMUNES)
    assert e["recherche"]["surface_min"] == 150 and e["recherche"]["interprete"]
    assert any("interprété" in n for n in notes)


def test_commune_inconnue_retiree_accents_toleres():
    brut = _vide()
    brut["recherche"]["communes"] = ["erpeldange-sur-sure", "Paris"]
    e, _ = X.controler(X.valider_structure(brut), mail("vers Erpeldange ou Paris"), COMMUNES)
    assert e["recherche"]["communes"] == ["Erpeldange-sur-Sûre"]


def _cles(schema):
    """Tous les noms de champs du schéma, à tous les niveaux."""
    cles = set()
    for nom, sous in schema.get("properties", {}).items():
        cles.add(nom)
        cles |= _cles(sous)
    return cles


def test_le_schema_n_a_aucun_champ_pour_les_informations_personnelles():
    autorises = {"langue", "contact", "nom", "telephone", "references", "visite", "demande",
                 "dates_precises", "heure", "periode_debut", "periode_fin", "jours", "moment", "recherche",
                 "type", "transaction", "communes", "prix_max", "surface_min", "chambres_min",
                 "jardin", "taille", "questions_bien", "autres_questions", "alertes"}
    # Ajouter un champ au schéma doit être une décision consciente : ce test le rappelle.
    assert _cles(X.SCHEMA) == autorises
