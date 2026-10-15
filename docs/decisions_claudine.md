# Décisions prises avec Claudine Hoffmann

Réponses (simulées pour ce projet de démonstration) aux questions ouvertes de l'architecture.
Toutes les valeurs sont dans `config.py` ou dans `templates.py`, jamais en dur dans le code.

| Question | Décision | Où |
|---|---|---|
| Adresses des portails | `notifications@immoportail.example`, `noreply@habitat-nord.example` (fictives) | `config.EXPEDITEURS_PORTAILS` |
| « Grande / moyenne » maison ou appartement | Maison : moyenne ≥ 110 m², grande ≥ 150 m². Appartement : moyenne ≥ 70 m², grande ≥ 100 m². « Petite » : pas de contrainte. On demande toujours la surface au prospect. | `config.TAILLES` |
| Biens similaires | Même type, même transaction, même commune ou commune voisine, prix ±15 %, au plus une chambre de moins | `config.SIMILAIRES_ECART_PRIX`, `biens.chercher_similaires` |
| Communes voisines | Liste fournie par l'agence | table `communes_voisines` |
| Tolérances des alertes | Prix : un bien jusqu'à 10 % au-dessus du budget. Surface : jusqu'à 10 % en dessous du minimum. Aucune tolérance sur type, transaction, chambres, jardin. | `config.TOLERANCE_*` |
| Fréquence des alertes | Au plus une par semaine et par prospect, regroupée | `config.DELAI_ENTRE_ALERTES_JOURS` |
| Envoi automatique des alertes | Non le premier mois : brouillon validé par l'agent. Réévaluation après un mois sans correction. | `config.ALERTES_ENVOI_AUTO` |
| Durée de conservation | 12 mois sans contact, puis suppression | `config.CONSERVATION_MOIS` |
| Consentement aux alertes | Demandé dans la réponse (« répondez oui »), retiré par « STOP » | `templates`, `workflow.est_stop` |
| Demandes sans bien précis | Agent par défaut : Claudine | `config.AGENT_PAR_DEFAUT` |
| Questions hors bien (honoraires, délais, documents) | Pas de réponse automatique en v1 : note pour l'agent. FAQ validée envisagée en v2. | `workflow.traiter_mail` |
| Textes des réponses | Blocs relus et validés dans les 4 langues | `templates.py` |
| Horizon des visites | Dates acceptées jusqu'à 90 jours après réception | `config.HORIZON_VISITE_JOURS` |
