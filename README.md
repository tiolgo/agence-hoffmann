# Agence Hoffmann – réponses aux prospects en 15 minutes

[![tests](https://github.com/tiolgo/agence-hoffmann/actions/workflows/tests.yml/badge.svg)](https://github.com/tiolgo/agence-hoffmann/actions/workflows/tests.yml)

> **English summary.** Email automation for a small real-estate agency in Luxembourg
> (fictional client). Each incoming enquiry (property portals or direct email, in
> French, German, English or Portuguese) becomes a ready-to-send **draft** in the
> responsible agent's Outlook mailbox within minutes: property details, three viewing
> slots from the agent's calendar, or similar available properties if it's sold.
> The LLM (local, via Ollama) is used **only to extract a JSON** from the email;
> every fact in the reply comes from the database and every sentence from validated
> templates. Includes prospect de-duplication, GDPR retention, "new listing" alerts
> with consent, and a pairwise non-discrimination test.

## Le problème

L'agence reçoit environ 40 demandes par jour. Les agents répondaient avec 1 à 2 jours de retard et l'agence perdait un prospect sur trois face à des concurrents plus rapides.

## Ce que fait le système

Pour chaque mail reçu, un brouillon est prêt dans la boîte de l'agent responsable :

| Situation | Contenu du brouillon |
|---|---|
| Bien demandé disponible | infos du bien (lues en base), réponses aux questions (cave, jardin…), 3 créneaux de visite de l'agent |
| Date ou heure précise demandée | confirmée si libre, sinon alternatives à partir de cette date |
| Bien vendu, loué ou sous compromis | 3 biens similaires disponibles |
| Recherche générale | biens correspondant aux critères (communes voisines incluses) |
| Question hors bien (honoraires…) | le reste est préparé, la question va dans la note pour l'agent |

En plus : fiche prospect sans doublon, critères mémorisés, alertes « nouveau bien / baisse de prix / de nouveau disponible » pour ceux qui ont accepté, purge RGPD après 12 mois.

**Principe :** *le LLM lit, le code décide, des textes validés écrivent.* Détails dans [docs/architecture.md](docs/architecture.md) et [docs/decisions_claudine.md](docs/decisions_claudine.md).

```mermaid
flowchart LR
    M["Mail reçu<br/>portail ou direct"] --> L
    subgraph lit ["Le LLM lit"]
        L["Ollama, en local<br/>remplit un JSON imposé"]
    end
    subgraph decide ["Le code décide"]
        V["Contrôles :<br/>rien d'inventé"] --> P["Prospect<br/>sans doublon"] --> B["Bien, similaires,<br/>créneaux (SQL)"]
    end
    subgraph ecrit ["Des textes validés écrivent"]
        T["Blocs fr / de / en / pt"]
    end
    L --> V
    B --> T --> D["Brouillon dans Outlook"] --> H["L'agent relit<br/>et envoie"]
```

## Exemple

Un mail de test (`M02` dans `data/mails_dev.json`), passé dans le pipeline.

**1. Le mail reçu**, via un portail, en allemand :

```text
De : noreply@habitat-nord.example      Reply-To : t.mueller@mail.example
Objet : Neue Anfrage: DIK-2015

HabitatNord – neue Kontaktanfrage
Objekt-Nr.: DIK-2015
Anfrageart: Besichtigung
Name: Thomas Müller
E-Mail: t.mueller@mail.example
Telefon: +352 691 22 33 44
Nachricht:
Ist das Haus noch verfügbar? Wir würden es gerne besichtigen.
```

**2. Ce que le LLM rend** : uniquement ce JSON. Les champs vides sont omis ici. C'est l'extraction attendue des tests, celle que le faux modèle renvoie.

```json
{"langue": "de",
 "contact": {"nom": "Thomas Müller", "telephone": "+352 691 22 33 44"},
 "references": ["DIK-2015"],
 "visite": {"demande": true}}
```

**3. Le brouillon créé par le code** dans la boîte de Marc Weber, l'agent responsable du bien, adressé au prospect et non au portail. DIK-2015 est vendu : les trois biens similaires viennent de la base (même type, commune ou commune voisine, prix ±15 %).

```text
À : t.mueller@mail.example
Objet : Ihre Anfrage – DIK-2015
Note interne : Prospect nouveau (#5) – via portail

Guten Tag Thomas Müller,

Vielen Dank für Ihre Nachricht und Ihr Interesse an unseren Immobilien.

Die Immobilie DIK-2015 in Diekirch ist leider nicht mehr verfügbar (verkauft).
Folgende ähnliche Immobilien könnten Sie interessieren:
- DIK-2010: Haus in Diekirch, 150 m², 4 SZ, 640.000 €
- DIK-2012: Haus in Diekirch, 145 m², 3 SZ, 615.000 €
- ETB-1042: Haus in Ettelbruck, 165 m², 4 SZ, 685.000 €

Möchten Sie per E-Mail benachrichtigt werden, sobald eine passende neue Immobilie
verfügbar ist? Antworten Sie einfach mit „ja“ auf diese Nachricht.

Für Fragen stehen wir Ihnen gerne zur Verfügung.

Mit freundlichen Grüßen
Marc Weber
Agence Hoffmann Immobilier
```

## Démarrer

```bash
docker compose up -d                       # Postgres + données fictives (port 5436)
pip install -r requirements.txt
export OLLAMA_URL=http://192.168.1.50:11434  # machine qui fait tourner Ollama (qwen3:8b)

python main.py mails        # traite data/mails_dev.json (16 mails de test)
python main.py brouillons   # affiche les brouillons créés
python main.py alertes      # 1er passage : initialisation ; ensuite : alertes
python main.py purge        # RGPD
```

Pour repartir de zéro : `docker compose down -v && docker compose up -d`.

En production : `MAIL_SOURCE=graph` + identifiants d'une application Entra ID (voir `outlook.py`), et deux tâches planifiées (`mails` toutes les 5 min, `alertes` toutes les heures).

## Tests

```bash
pytest -q                                   # 52 tests, sans LLM (faux modèle), avec la vraie base
RUN_LLM_TESTS=1 pytest tests/test_discrimination.py   # paires avec/sans info personnelle, vrai modèle
python evaluer_extraction.py                # note le vrai modèle champ par champ
```

- `tests/test_extraction.py` : contrôles de l'extraction (référence inventée, téléphone inventé, chambres déduites des enfants, dates passées, budget absent du mail, schéma sans champ personnel).
- `tests/test_workflow.py` : les 16 mails de bout en bout (portails fr/de, bien vendu, recherche générale, « grande maison », deux biens, doublon par téléphone, allemand avec heure précise, portugais, sous compromis en anglais, honoraires, STOP, consentement, injection, référence en minuscules, mail interne) + idempotence.
- `tests/test_relance.py` : alertes (initialisation, tolérances, regroupement, plafond hebdomadaire sans perte, retour en disponibilité) et purge.
- `evaluer_extraction.py` : à relancer avant tout changement de modèle ou de prompt.

## Structure

```
config.py        réglages techniques + décisions métier
db.py            query()
ollama.py        chat() avec schéma JSON imposé
input.py         lecture des nouveaux mails (local ou Graph), idempotence
outlook.py       Microsoft Graph : lecture, création de brouillons
extraction.py    appel LLM + contrôles  ← le seul endroit avec un LLM
prospects.py     dédoublonnage, critères, consentement
biens.py         biens, similaires, recherche, créneaux (SQL)
templates.py     blocs de texte fr/de/en/pt + mise en forme
workflow.py      traitement d'un mail de bout en bout
relance.py       alertes + purge RGPD
main.py          ligne de commande
```

## Limites connues

- `outlook.py` n'a pas été testé contre un vrai tenant Microsoft 365.
- La note interne est placée en tête du brouillon Outlook entre deux marqueurs : l'agent doit la supprimer avant l'envoi.
- Un seul jeu de critères par prospect (suffisant en v1, une table `recherches` si besoin plus tard).
- Les mails de portail sont reconnus par l'adresse d'expédition ; si un portail change de format, le mail est traité comme un mail libre et signalé.

Données entièrement fictives (biens, personnes, adresses `.example`).
