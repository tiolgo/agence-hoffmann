"""Outils communs aux tests.

- `base_propre` : recrée la base à partir de init.sql (les tests ne dépendent pas de l'ordre).
- `faux_llm` : remplace l'appel au modèle par les extractions attendues (tests/attendus.py),
  pour tester tout le reste du pipeline sans Ollama.
"""
import sys
from pathlib import Path

import psycopg
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import DATABASE_URL  # noqa: E402


def recreer_base():
    sql = (RACINE / "init.sql").read_text(encoding="utf-8")
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        conn.execute("SET client_min_messages TO warning")
        conn.execute(sql)


@pytest.fixture
def base_propre():
    recreer_base()
    yield


@pytest.fixture
def faux_llm(monkeypatch):
    import extraction
    from attendus import attendus

    def appeler_llm(mail):
        recu = extraction.jour_local(mail["recu_le"])
        brut = attendus(recu).get(mail["message_id"])
        if brut is None:
            raise extraction.ExtractionInvalide("pas d'extraction prévue pour ce mail")
        return extraction.valider_structure(brut)

    monkeypatch.setattr(extraction, "appeler_llm", appeler_llm)
    return appeler_llm
