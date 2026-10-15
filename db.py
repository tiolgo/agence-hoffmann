"""Accès à la base Postgres."""
import psycopg
from psycopg.rows import dict_row

from config import DATABASE_URL


def query(sql, params=()):
    """Exécute une requête et renvoie les lignes sous forme de dicts.

    Les valeurs passent TOUJOURS par `params` (%s ou %(nom)s), jamais collées
    dans `sql` : c'est ce qui empêche l'injection SQL.
    Le `with` valide (commit) automatiquement si tout s'est bien passé.
    """
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as conn:
        cur = conn.execute(sql, params)
        return cur.fetchall() if cur.description else []


def query_one(sql, params=()):
    """Comme query, mais renvoie la première ligne ou None."""
    lignes = query(sql, params)
    return lignes[0] if lignes else None
