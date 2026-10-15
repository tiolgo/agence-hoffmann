# Architecture – demi-page

## Pipeline d'un mail (toutes les 5 minutes)

```
Outlook (Graph) ─► input.py ─► extraction.py ─► prospects.py ─► biens.py ─► templates.py ─► workflow.py ─► brouillon
                   (nouveaux    (LLM → JSON     (dédoublonnage, (SQL : bien,   (blocs fr/de/   (assemblage,  dans la boîte
                    mails)       + contrôles)    critères,       similaires,    en/pt)          vérifications de l'agent
                                                 consentement)   créneaux)                      finales)
```

Job séparé, toutes les heures : `relance.py` (nouveaux biens, baisses de prix, retours en disponibilité → brouillons d'alerte). Une fois par jour : purge RGPD.

## Qui décide quoi

| Le LLM (un seul appel par mail) | Le code (tout le reste) |
|---|---|
| Lit le mail et remplit un JSON : langue, contact, références, demande de visite (dates, heure, période, jours, moment), critères de recherche, questions sur le bien (liste fermée), autres questions, réponse aux alertes | Vérifie chaque valeur, choisit les biens, les créneaux, les blocs de texte, l'agent, la boîte de destination ; écrit en base |
| N'écrit aucune phrase destinée au prospect | Tous les prix, surfaces, dates viennent de la base |

## Règles métier

1. **Référence** : la regex fait foi (`AAA-0000`, tolère `etb 1042`) ; une référence proposée par le LLM mais absente du mail est rejetée ; une référence absente de la base est signalée à l'agent.
2. **Bien disponible** → infos + réponses aux questions + 3 créneaux ; **indisponible** → 3 biens similaires (même type et transaction, commune ou voisine, prix ±15 %, au plus une chambre de moins).
3. **RDV** : date (et heure) précise libre → proposée ; prise → 3 alternatives à partir de cette date ; période/jours/moment → respectés ; rien ne convient → 3 prochains créneaux, signalé. Jours différents de préférence. Un créneau proposé n'est **jamais** réservé : l'agent confirme.
4. **Prospect** : même email ou même téléphone normalisé = même personne ; même nom seul ≠ même personne ; même téléphone + nom différent → rattaché mais signalé.
5. **Critères** : un seul jeu par prospect. Déclarés → remplacent tout (pas de fusion) sauf s'ils sont partiels (1 seul critère) ; déduits d'une visite → seulement si rien de déclaré ; mot vague (« grande ») → surface validée par Claudine, marquée `interprete`, et on demande la surface au prospect.
6. **Alertes** : seulement avec consentement, jamais aux désinscrits (STOP), un mail par prospect regroupant les biens, au plus un par semaine, jamais deux fois le même bien. Tolérance côté bien : prix −10 %, surface +10 %. Premier lancement : initialisation sans alerte.
7. **Questions hors bien** (honoraires, délais…) → note pour l'agent ; le reste du brouillon est quand même préparé.

## Garde-fous

- **À l'entrée (le point critique)** : schéma JSON imposé (`format` Ollama) + validation des types ; un nouvel essai puis brouillon « manuel ». Contrôles : téléphone et nom retrouvés dans le mail, email du prospect pris dans le corps / Reply-To pour les portails (jamais l'adresse du portail), dates futures et < 90 jours, heure écrite dans le mail, budget écrit tel quel et plausible, chambres écrites explicitement, communes connues.
- **Discrimination, par construction** : aucun champ du schéma ne peut contenir une origine, une religion, une situation familiale ; consigne de n'extraire que l'explicite ; test par paires avec le vrai modèle.
- **Avant enregistrement** : corps non vide, aucune variable `{…}` restante, langue connue, destinataire valide, agent existant, créneaux toujours libres et dans l'agenda de cet agent. Sinon → statut `manuel`.
- **Idempotence** : chaque `message_id` traité est enregistré, un redémarrage ne crée pas de doublon.
- **Humain** : tout part en brouillon, l'agent valide (alertes comprises le premier mois).

## Données (Postgres)

Lues : `agents`, `biens`, `creneaux`, `communes_voisines`. Écrites : `prospects` (contact + un jeu de critères + consentement, jamais le message brut), `brouillons`, `mails_traites`, `etat_alertes`, `alertes_envoyees`.
