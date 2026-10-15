-- Agence Hoffmann Immobilier : base de démonstration (données FICTIVES)
-- Relançable : on supprime tout avant de recréer.
DROP TABLE IF EXISTS alertes_envoyees, etat_alertes, brouillons, mails_traites,
                     prospects, creneaux, biens, communes_voisines, agents CASCADE;

-- ---------------------------------------------------------------------------
-- Tables du logiciel métier (on les LIT, on n'écrit que dans creneaux.statut)
-- ---------------------------------------------------------------------------
CREATE TABLE agents (
    id      serial PRIMARY KEY,
    nom     text NOT NULL,
    email   text NOT NULL UNIQUE
);

CREATE TABLE biens (
    id                 serial PRIMARY KEY,
    reference          text NOT NULL UNIQUE,          -- format AAA-0000
    type               text NOT NULL CHECK (type IN ('maison', 'appartement')),
    transaction        text NOT NULL CHECK (transaction IN ('vente', 'location')),
    commune            text NOT NULL,
    prix               numeric NOT NULL,              -- vente : prix total ; location : loyer mensuel
    surface            numeric NOT NULL,              -- m²
    chambres           int NOT NULL,
    jardin             boolean NOT NULL,
    garage             boolean NOT NULL,
    cave               boolean NOT NULL,
    terrasse           boolean NOT NULL,
    annee_construction int,
    classe_energie     text,
    statut             text NOT NULL CHECK (statut IN ('disponible', 'sous_compromis', 'vendu', 'loue')),
    agent_id           int NOT NULL REFERENCES agents(id),
    modifie_le         timestamptz NOT NULL DEFAULT now()
);

-- Communes considérées comme "proches" pour les biens similaires (validé par Claudine)
CREATE TABLE communes_voisines (
    commune  text NOT NULL,
    voisine  text NOT NULL,
    PRIMARY KEY (commune, voisine)
);

-- Disponibilités de visite. Un créneau PROPOSÉ dans un brouillon reste 'libre' :
-- il ne passe à 'reserve' que quand l'agent confirme la visite.
CREATE TABLE creneaux (
    id        serial PRIMARY KEY,
    agent_id  int NOT NULL REFERENCES agents(id),
    debut     timestamptz NOT NULL,
    statut    text NOT NULL DEFAULT 'libre' CHECK (statut IN ('libre', 'reserve'))
);

-- ---------------------------------------------------------------------------
-- Tables de l'automatisation
-- ---------------------------------------------------------------------------
-- RGPD : uniquement ce qui sert au suivi. Jamais le message brut, jamais
-- d'information personnelle (origine, famille, santé...).
CREATE TABLE prospects (
    id                  serial PRIMARY KEY,
    nom                 text,
    email               text UNIQUE,                  -- normalisé (minuscules)
    telephone           text UNIQUE,                  -- normalisé (+352...)
    langue              text NOT NULL DEFAULT 'fr',
    consentement_alertes boolean NOT NULL DEFAULT false,
    consentement_le     timestamptz,
    desinscrit          boolean NOT NULL DEFAULT false,
    -- un seul jeu de critères par prospect (v1) ; NULL = pas de contrainte
    crit_type           text,
    crit_transaction    text,
    crit_communes       text[],
    crit_prix_max       numeric,
    crit_surface_min    numeric,
    crit_chambres_min   int,
    crit_jardin         boolean,
    crit_origine        text CHECK (crit_origine IN ('declare', 'deduit', 'interprete')),
    crit_maj_le         timestamptz,
    derniere_alerte_le  timestamptz,
    cree_le             timestamptz NOT NULL DEFAULT now(),
    dernier_contact_le  timestamptz NOT NULL DEFAULT now()
);

-- Idempotence : un mail déjà traité n'est jamais retraité
CREATE TABLE mails_traites (
    message_id  text PRIMARY KEY,
    statut      text NOT NULL,                        -- 'brouillon', 'manuel', 'ignore', 'erreur'
    traite_le   timestamptz NOT NULL DEFAULT now(),
    detail      text
);

CREATE TABLE brouillons (
    id           serial PRIMARY KEY,
    type         text NOT NULL CHECK (type IN ('reponse', 'alerte')),
    message_id   text,                                -- mail d'origine (réponses)
    agent_id     int REFERENCES agents(id),
    prospect_id  int REFERENCES prospects(id) ON DELETE CASCADE,
    destinataire text,
    langue       text NOT NULL,
    sujet        text NOT NULL,
    corps        text NOT NULL,
    note_agent   text,                                -- jamais envoyée au prospect
    statut       text NOT NULL CHECK (statut IN ('a_valider', 'manuel')),
    cree_le      timestamptz NOT NULL DEFAULT now()
);

-- Dernier état connu de chaque bien, pour détecter nouveaux biens / baisses / retours.
-- Le dernier événement est gardé quelques jours : un prospect qui a déjà reçu une alerte
-- cette semaine recevra celle-ci au passage suivant au lieu de la perdre.
CREATE TABLE etat_alertes (
    bien_id        int PRIMARY KEY REFERENCES biens(id) ON DELETE CASCADE,
    prix           numeric NOT NULL,
    statut         text NOT NULL,
    vu_le          timestamptz NOT NULL DEFAULT now(),
    evenement      text CHECK (evenement IN ('nouveau', 'baisse', 'retour')),
    evenement_le   timestamptz,
    prix_avant     numeric                            -- pour "prix baissé, avant X"
);

-- Un prospect n'est jamais alerté deux fois pour le même bien et la même raison
CREATE TABLE alertes_envoyees (
    prospect_id int NOT NULL REFERENCES prospects(id) ON DELETE CASCADE,
    bien_id     int NOT NULL REFERENCES biens(id) ON DELETE CASCADE,
    raison      text NOT NULL,
    cree_le     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (prospect_id, bien_id, raison)
);

-- ---------------------------------------------------------------------------
-- Données fictives
-- ---------------------------------------------------------------------------
INSERT INTO agents (nom, email) VALUES
  ('Claudine Hoffmann', 'claudine@hoffmann-immo.example'),
  ('Marc Weber',        'marc@hoffmann-immo.example'),
  ('Ana Ferreira',      'ana@hoffmann-immo.example');

INSERT INTO biens (reference, type, transaction, commune, prix, surface, chambres, jardin, garage,
                   cave, terrasse, annee_construction, classe_energie, statut, agent_id) VALUES
  ('ETB-1042', 'maison', 'vente', 'Ettelbruck', 685000, 165, 4, true, true, true, true, 1998, 'C', 'disponible', 1),
  ('ETB-1043', 'appartement', 'vente', 'Ettelbruck', 425000, 82, 2, false, true, true, true, 2015, 'B', 'disponible', 2),
  ('ETB-1044', 'maison', 'vente', 'Ettelbruck', 590000, 140, 3, true, false, true, false, 1975, 'E', 'disponible', 1),
  ('ETB-1045', 'appartement', 'location', 'Ettelbruck', 1650, 75, 2, false, true, true, true, 2018, 'A', 'disponible', 3),
  ('ETB-1046', 'maison', 'vente', 'Ettelbruck', 920000, 210, 5, true, true, true, true, 2012, 'B', 'sous_compromis', 1),
  ('ETB-1047', 'appartement', 'vente', 'Ettelbruck', 360000, 58, 1, false, false, true, false, 1990, 'D', 'disponible', 2),
  ('DIK-2010', 'maison', 'vente', 'Diekirch', 640000, 150, 4, true, true, true, false, 1985, 'D', 'disponible', 2),
  ('DIK-2011', 'appartement', 'vente', 'Diekirch', 455000, 90, 2, false, true, true, true, 2020, 'A', 'disponible', 3),
  ('DIK-2012', 'maison', 'vente', 'Diekirch', 615000, 145, 3, true, true, false, true, 1968, 'F', 'disponible', 2),
  ('DIK-2013', 'appartement', 'location', 'Diekirch', 1450, 68, 2, false, false, true, true, 2005, 'C', 'loue', 3),
  ('DIK-2014', 'appartement', 'location', 'Diekirch', 1850, 95, 3, false, true, true, true, 2019, 'A', 'disponible', 3),
  ('DIK-2015', 'maison', 'vente', 'Diekirch', 660000, 155, 4, true, true, true, true, 2001, 'C', 'vendu', 2),
  ('DIK-2016', 'maison', 'vente', 'Diekirch', 1150000, 260, 5, true, true, true, true, 2016, 'A', 'disponible', 1),
  ('ERP-3005', 'maison', 'vente', 'Erpeldange-sur-Sûre', 720000, 170, 4, true, true, true, true, 2008, 'B', 'disponible', 1),
  ('ERP-3006', 'appartement', 'vente', 'Erpeldange-sur-Sûre', 410000, 78, 2, false, true, true, true, 2017, 'B', 'disponible', 3),
  ('ERP-3007', 'maison', 'vente', 'Erpeldange-sur-Sûre', 655000, 150, 4, true, true, true, false, 1995, 'D', 'sous_compromis', 1),
  ('SCH-4001', 'maison', 'vente', 'Schieren', 575000, 135, 3, true, true, true, true, 1989, 'D', 'disponible', 2),
  ('SCH-4002', 'appartement', 'location', 'Schieren', 1550, 80, 2, false, true, true, false, 2010, 'B', 'disponible', 3),
  ('SCH-4003', 'maison', 'vente', 'Schieren', 610000, 148, 4, true, false, true, true, 1979, 'E', 'disponible', 2),
  ('CLB-5001', 'maison', 'vente', 'Colmar-Berg', 780000, 185, 4, true, true, true, true, 2014, 'A', 'disponible', 1),
  ('CLB-5002', 'appartement', 'vente', 'Colmar-Berg', 395000, 72, 2, false, true, true, true, 2011, 'C', 'disponible', 2),
  ('CLB-5003', 'maison', 'location', 'Colmar-Berg', 2900, 170, 4, true, true, true, true, 2009, 'B', 'disponible', 3),
  ('BET-6001', 'maison', 'vente', 'Bettendorf', 560000, 130, 3, true, true, false, true, 1982, 'E', 'disponible', 2),
  ('BET-6002', 'maison', 'vente', 'Bettendorf', 695000, 160, 4, true, true, true, true, 2003, 'C', 'disponible', 1),
  ('BET-6003', 'appartement', 'vente', 'Bettendorf', 340000, 65, 2, false, false, true, true, 1999, 'D', 'disponible', 3),
  ('FEU-7001', 'maison', 'vente', 'Feulen', 540000, 125, 3, true, false, true, false, 1972, 'F', 'disponible', 2),
  ('FEU-7002', 'maison', 'vente', 'Feulen', 705000, 175, 4, true, true, true, true, 2010, 'B', 'disponible', 1),
  ('FEU-7003', 'appartement', 'location', 'Feulen', 1350, 62, 1, false, false, true, true, 2001, 'C', 'disponible', 3),
  ('MRZ-8001', 'maison', 'vente', 'Mertzig', 620000, 150, 4, true, true, true, false, 1993, 'D', 'disponible', 2),
  ('MRZ-8002', 'maison', 'vente', 'Mertzig', 499000, 115, 3, true, false, true, true, 1965, 'G', 'disponible', 2),
  ('MRS-9001', 'appartement', 'vente', 'Mersch', 485000, 92, 3, false, true, true, true, 2016, 'A', 'disponible', 3),
  ('MRS-9002', 'maison', 'vente', 'Mersch', 895000, 200, 5, true, true, true, true, 2007, 'B', 'disponible', 1),
  ('MRS-9003', 'appartement', 'location', 'Mersch', 1750, 85, 2, false, true, true, true, 2014, 'B', 'disponible', 3),
  ('MRS-9004', 'maison', 'vente', 'Mersch', 675000, 158, 4, true, true, true, true, 1999, 'C', 'vendu', 1),
  ('BOU-9101', 'maison', 'vente', 'Bourscheid', 495000, 140, 4, true, true, true, false, 1980, 'E', 'disponible', 2),
  ('BOU-9102', 'maison', 'location', 'Bourscheid', 2200, 150, 4, true, true, true, true, 1997, 'D', 'disponible', 3),
  ('TAN-9201', 'maison', 'vente', 'Tandel', 530000, 135, 3, true, true, true, true, 1987, 'D', 'disponible', 2),
  ('TAN-9202', 'appartement', 'vente', 'Tandel', 315000, 60, 1, false, false, true, false, 2002, 'C', 'disponible', 3),
  ('ETB-1048', 'maison', 'location', 'Ettelbruck', 2600, 160, 4, true, true, true, true, 2006, 'C', 'disponible', 1),
  ('DIK-2017', 'appartement', 'vente', 'Diekirch', 298000, 52, 1, false, false, true, true, 1994, 'D', 'disponible', 3);

-- Voisinages (symétriques)
INSERT INTO communes_voisines (commune, voisine)
SELECT a, b FROM (VALUES
  ('Ettelbruck', 'Diekirch'), ('Ettelbruck', 'Erpeldange-sur-Sûre'), ('Ettelbruck', 'Schieren'),
  ('Ettelbruck', 'Colmar-Berg'), ('Ettelbruck', 'Feulen'), ('Ettelbruck', 'Bourscheid'),
  ('Diekirch', 'Erpeldange-sur-Sûre'), ('Diekirch', 'Bettendorf'), ('Diekirch', 'Schieren'),
  ('Diekirch', 'Tandel'), ('Schieren', 'Colmar-Berg'), ('Colmar-Berg', 'Mersch'),
  ('Feulen', 'Mertzig'), ('Erpeldange-sur-Sûre', 'Bourscheid'), ('Bettendorf', 'Tandel')
) AS v(a, b)
UNION
SELECT b, a FROM (VALUES
  ('Ettelbruck', 'Diekirch'), ('Ettelbruck', 'Erpeldange-sur-Sûre'), ('Ettelbruck', 'Schieren'),
  ('Ettelbruck', 'Colmar-Berg'), ('Ettelbruck', 'Feulen'), ('Ettelbruck', 'Bourscheid'),
  ('Diekirch', 'Erpeldange-sur-Sûre'), ('Diekirch', 'Bettendorf'), ('Diekirch', 'Schieren'),
  ('Diekirch', 'Tandel'), ('Schieren', 'Colmar-Berg'), ('Colmar-Berg', 'Mersch'),
  ('Feulen', 'Mertzig'), ('Erpeldange-sur-Sûre', 'Bourscheid'), ('Bettendorf', 'Tandel')
) AS v(a, b);

-- Créneaux des 60 prochains jours, heure de Luxembourg.
-- Lun-ven : 9h, 10h, 11h, 14h, 15h, 16h, 17h. Samedi : 9h, 10h, 11h. Dimanche : rien.
-- Environ un créneau sur quatre est déjà réservé (motif déterministe, pour des tests stables).
INSERT INTO creneaux (agent_id, debut, statut)
SELECT a.id,
       (j::date + make_interval(hours => h)) AT TIME ZONE 'Europe/Luxembourg',
       CASE WHEN (a.id + extract(doy FROM j)::int + h) % 4 = 0 THEN 'reserve' ELSE 'libre' END
FROM agents a
CROSS JOIN generate_series(current_date + 1, current_date + 60, interval '1 day') AS j
CROSS JOIN unnest(ARRAY[9, 10, 11, 14, 15, 16, 17]) AS h
WHERE extract(isodow FROM j) < 7
  AND (extract(isodow FROM j) < 6 OR h < 12);

-- Prospects déjà connus
INSERT INTO prospects (nom, email, telephone, langue, consentement_alertes, consentement_le, desinscrit,
                       crit_type, crit_transaction, crit_communes, crit_prix_max, crit_chambres_min,
                       crit_jardin, crit_origine, crit_maj_le)
VALUES
  ('Jean Schmit', 'jean.schmit@mail.example', '+352621456789', 'fr', true, now() - interval '20 days', false,
   'maison', 'vente', ARRAY['Diekirch', 'Ettelbruck'], 650000, 3, true, 'declare', now() - interval '20 days'),
  ('Sofia Martins', 'sofia.martins@mail.example', '+352661234567', 'pt', false, NULL, false,
   'appartement', 'location', ARRAY['Mersch'], 1800, 2, NULL, 'declare', now() - interval '40 days'),
  ('Luc Bauer', 'luc.bauer@mail.example', '+352691111222', 'fr', false, NULL, true,
   'maison', 'vente', ARRAY['Feulen'], 600000, 3, NULL, 'declare', now() - interval '90 days'),
  ('Petra Klein', 'petra.klein@mail.example', '+352621999888', 'de', true, now() - interval '5 days', false,
   'appartement', 'vente', ARRAY['Ettelbruck', 'Diekirch'], 450000, 2, NULL, 'declare', now() - interval '5 days');
