"""Réglages du projet.

Deux sortes de valeurs :
- techniques (connexions), lues dans les variables d'environnement ;
- métier, validées avec Claudine (voir docs/decisions_claudine.md). On les
  change ici, jamais en dur dans le code.
"""
import os

# --- Connexions -------------------------------------------------------------
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "host=localhost port=5436 dbname=agence user=hoffmann password=hoffmann",
)
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen3:8b")

# Source des mails : "local" (data/mails_dev.json) ou "graph" (Outlook 365)
MAIL_SOURCE = os.environ.get("MAIL_SOURCE", "local")
GRAPH_TENANT_ID = os.environ.get("GRAPH_TENANT_ID", "")
GRAPH_CLIENT_ID = os.environ.get("GRAPH_CLIENT_ID", "")
GRAPH_CLIENT_SECRET = os.environ.get("GRAPH_CLIENT_SECRET", "")
BOITE_AGENCE = os.environ.get("BOITE_AGENCE", "contact@hoffmann-immo.example")

# --- Décisions de Claudine --------------------------------------------------
DOMAINE_AGENCE = "hoffmann-immo.example"

# Adresses d'envoi des portails immobiliers (fictives)
EXPEDITEURS_PORTAILS = {
    "notifications@immoportail.example",
    "noreply@habitat-nord.example",
}

LANGUES = ("fr", "de", "en", "pt")
LANGUE_PAR_DEFAUT = "fr"

# Agent qui reçoit les demandes sans bien précis (recherches générales)
AGENT_PAR_DEFAUT = 1   # Claudine

# Biens similaires (réponse "bien indisponible")
SIMILAIRES_ECART_PRIX = 0.15        # ±15 % autour du prix du bien demandé
NB_SIMILAIRES = 3
NB_RESULTATS_RECHERCHE = 5
NB_CRENEAUX = 3

# Dates de visite acceptées : futures, et au plus à 90 jours de la réception du mail
HORIZON_VISITE_JOURS = 90
FUSEAU = "Europe/Luxembourg"

# Mots vagues -> surface minimum (m²), par type de bien
TAILLES = {
    "maison": {"moyenne": 110, "grande": 150},
    "appartement": {"moyenne": 70, "grande": 100},
}

# Alertes "nouveau bien" : tolérances appliquées côté BIEN
TOLERANCE_PRIX = 0.10        # un bien jusqu'à 10 % au-dessus du budget max est proposé
TOLERANCE_SURFACE = 0.10     # un bien jusqu'à 10 % sous la surface min est proposé
DELAI_ENTRE_ALERTES_JOURS = 7
# Premier mois : les alertes passent par la validation de l'agent
ALERTES_ENVOI_AUTO = False

# RGPD : suppression des prospects sans contact depuis 12 mois
CONSERVATION_MOIS = 12

# Bornes de bon sens pour les montants extraits (contrôle de l'extraction)
BORNES_PRIX = {"vente": (50_000, 10_000_000), "location": (300, 20_000)}
