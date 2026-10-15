"""Blocs de texte validés par Claudine, en fr / de / en / pt.

Le code choisit les blocs et les remplit avec des valeurs lues en base :
aucun prix, aucune surface, aucune date n'est écrit par le LLM.
"""
from zoneinfo import ZoneInfo

from config import FUSEAU

T = {
    "fr": {
        "sujet_reponse": "Votre demande – {refs}",
        "sujet_recherche": "Votre recherche immobilière",
        "salutation_nom": "Bonjour {nom},",
        "salutation": "Bonjour,",
        "merci": "Merci pour votre message et pour l'intérêt que vous portez à nos biens.",
        "bien_infos": "{type} {transaction} à {commune} (réf. {ref}) : {surface} m², {chambres} chambre(s), {prix}.",
        "bien_details": "Classe énergétique {classe}, construction {annee}. Équipements : {equipements}.",
        "aucun_equipement": "aucun équipement particulier",
        "questions_intro": "Pour répondre à vos questions :",
        "bien_indisponible": "Le bien {ref} à {commune} n'est malheureusement plus disponible ({statut}).",
        "similaires_intro": "Voici des biens similaires qui pourraient vous intéresser :",
        "aucun_similaire": "Nous n'avons pas de bien similaire disponible pour le moment.",
        "ligne_bien": "- {ref} : {type} à {commune}, {surface} m², {chambres} ch., {prix}",
        "visite_date_ok": "Pour la visite du bien {ref}, le {date} à {heure} est disponible.",
        "visite_date_prise": "Pour la visite du bien {ref}, le {date} n'est malheureusement pas disponible. Nous pouvons vous proposer :",
        "visite_proposition": "Pour visiter le bien {ref}, nous pouvons vous proposer :",
        "visite_hors_preferences": "Pour visiter le bien {ref}, nous n'avons pas de disponibilité correspondant exactement à vos préférences. Voici nos prochains créneaux :",
        "ligne_creneau": "- {date} à {heure}",
        "visite_reserve": "Ces horaires sont proposés sous réserve de confirmation : merci de nous indiquer celui qui vous convient.",
        "visite_sans_creneau": "Votre conseiller vous contactera pour convenir d'un rendez-vous.",
        "recherche_intro": "Voici les biens disponibles qui correspondent à votre recherche :",
        "recherche_aucun": "Nous n'avons actuellement aucun bien disponible correspondant à votre recherche.",
        "precision_surface": "Pour affiner notre recherche : quelle surface minimum souhaitez-vous ?",
        "demande_generique": "Votre message a bien été reçu, nous revenons vers vous très rapidement.",
        "question_alertes": "Souhaitez-vous être prévenu(e) par email dès qu'un nouveau bien correspondant à votre recherche est disponible ? Il vous suffit de répondre « oui » à ce message.",
        "politesse": "Nous restons à votre disposition pour toute question.\n\nBien cordialement,\n{agent}\nAgence Hoffmann Immobilier",
        "rgpd": "Vos coordonnées servent uniquement au suivi de votre demande et sont conservées au plus 12 mois après notre dernier échange. Vous pouvez demander leur suppression à tout moment en répondant à ce message.",
        "sujet_alerte": "Nouveaux biens correspondant à votre recherche",
        "alerte_intro": "Des biens correspondant à votre recherche viennent d'être publiés ou ont évolué :",
        "alerte_fin": "Répondez simplement à ce message pour organiser une visite.",
        "stop": "Pour ne plus recevoir ces alertes, répondez STOP.",
        "raison_nouveau": "nouveau",
        "raison_baisse": "prix baissé, avant {ancien}",
        "raison_retour": "de nouveau disponible",
        "maison": "Maison", "appartement": "Appartement",
        "vente": "à vendre", "location": "à louer",
        "vendu": "vendu", "loue": "loué", "sous_compromis": "sous compromis",
        "oui": "oui", "non": "non",
        "q_jardin": "Jardin", "q_garage": "Garage", "q_cave": "Cave", "q_terrasse": "Terrasse",
        "q_surface": "Surface", "q_chambres": "Chambres", "q_annee_construction": "Année de construction",
        "q_classe_energie": "Classe énergétique", "q_prix": "Prix",
        "par_mois": "/ mois",
        "jours": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
        "mois": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                 "septembre", "octobre", "novembre", "décembre"],
        "format_date": "{jour} {j} {mois}", "format_heure": "{h} h {m:02d}", "a_heure": "{date} à {heure}",
    },
    "de": {
        "sujet_reponse": "Ihre Anfrage – {refs}",
        "sujet_recherche": "Ihre Immobiliensuche",
        "salutation_nom": "Guten Tag {nom},",
        "salutation": "Guten Tag,",
        "merci": "Vielen Dank für Ihre Nachricht und Ihr Interesse an unseren Immobilien.",
        "bien_infos": "{type} {transaction} in {commune} (Ref. {ref}): {surface} m², {chambres} Schlafzimmer, {prix}.",
        "bien_details": "Energieklasse {classe}, Baujahr {annee}. Ausstattung: {equipements}.",
        "aucun_equipement": "keine besondere Ausstattung",
        "questions_intro": "Zu Ihren Fragen:",
        "bien_indisponible": "Die Immobilie {ref} in {commune} ist leider nicht mehr verfügbar ({statut}).",
        "similaires_intro": "Folgende ähnliche Immobilien könnten Sie interessieren:",
        "aucun_similaire": "Derzeit haben wir keine ähnliche Immobilie verfügbar.",
        "ligne_bien": "- {ref}: {type} in {commune}, {surface} m², {chambres} SZ, {prix}",
        "visite_date_ok": "Für die Besichtigung der Immobilie {ref} ist der {date} um {heure} verfügbar.",
        "visite_date_prise": "Für die Besichtigung der Immobilie {ref} ist der {date} leider nicht verfügbar. Wir können Ihnen anbieten:",
        "visite_proposition": "Für eine Besichtigung der Immobilie {ref} können wir Ihnen anbieten:",
        "visite_hors_preferences": "Für die Immobilie {ref} haben wir keinen Termin, der genau Ihren Wünschen entspricht. Unsere nächsten Termine:",
        "ligne_creneau": "- {date} um {heure}",
        "visite_reserve": "Diese Termine sind unverbindlich: Bitte teilen Sie uns mit, welcher Ihnen passt.",
        "visite_sans_creneau": "Ihr Berater wird Sie kontaktieren, um einen Termin zu vereinbaren.",
        "recherche_intro": "Folgende verfügbare Immobilien entsprechen Ihrer Suche:",
        "recherche_aucun": "Derzeit haben wir keine verfügbare Immobilie, die Ihrer Suche entspricht.",
        "precision_surface": "Um die Suche zu verfeinern: Welche Mindestwohnfläche wünschen Sie?",
        "demande_generique": "Ihre Nachricht ist bei uns eingegangen, wir melden uns sehr bald bei Ihnen.",
        "question_alertes": "Möchten Sie per E-Mail benachrichtigt werden, sobald eine passende neue Immobilie verfügbar ist? Antworten Sie einfach mit „ja“ auf diese Nachricht.",
        "politesse": "Für Fragen stehen wir Ihnen gerne zur Verfügung.\n\nMit freundlichen Grüßen\n{agent}\nAgence Hoffmann Immobilier",
        "rgpd": "Ihre Kontaktdaten werden ausschließlich zur Bearbeitung Ihrer Anfrage verwendet und höchstens 12 Monate nach unserem letzten Kontakt gespeichert. Sie können jederzeit ihre Löschung verlangen, indem Sie auf diese Nachricht antworten.",
        "sujet_alerte": "Neue Immobilien passend zu Ihrer Suche",
        "alerte_intro": "Folgende Immobilien passend zu Ihrer Suche wurden neu veröffentlicht oder haben sich geändert:",
        "alerte_fin": "Antworten Sie einfach auf diese Nachricht, um eine Besichtigung zu vereinbaren.",
        "stop": "Um keine Benachrichtigungen mehr zu erhalten, antworten Sie mit STOP.",
        "raison_nouveau": "neu",
        "raison_baisse": "Preis gesenkt, vorher {ancien}",
        "raison_retour": "wieder verfügbar",
        "maison": "Haus", "appartement": "Wohnung",
        "vente": "zu verkaufen", "location": "zu vermieten",
        "vendu": "verkauft", "loue": "vermietet", "sous_compromis": "reserviert",
        "oui": "ja", "non": "nein",
        "q_jardin": "Garten", "q_garage": "Garage", "q_cave": "Keller", "q_terrasse": "Terrasse",
        "q_surface": "Wohnfläche", "q_chambres": "Schlafzimmer", "q_annee_construction": "Baujahr",
        "q_classe_energie": "Energieklasse", "q_prix": "Preis",
        "par_mois": "/ Monat",
        "jours": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
        "mois": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
                 "September", "Oktober", "November", "Dezember"],
        "format_date": "{jour}, {j}. {mois}", "format_heure": "{h}:{m:02d} Uhr", "a_heure": "{date} um {heure}",
    },
    "en": {
        "sujet_reponse": "Your enquiry – {refs}",
        "sujet_recherche": "Your property search",
        "salutation_nom": "Dear {nom},",
        "salutation": "Hello,",
        "merci": "Thank you for your message and your interest in our properties.",
        "bien_infos": "{type} {transaction} in {commune} (ref. {ref}): {surface} m², {chambres} bedroom(s), {prix}.",
        "bien_details": "Energy class {classe}, built in {annee}. Features: {equipements}.",
        "aucun_equipement": "no particular features",
        "questions_intro": "To answer your questions:",
        "bien_indisponible": "Unfortunately, property {ref} in {commune} is no longer available ({statut}).",
        "similaires_intro": "Here are some similar properties that may interest you:",
        "aucun_similaire": "We currently have no similar property available.",
        "ligne_bien": "- {ref}: {type} in {commune}, {surface} m², {chambres} bed., {prix}",
        "visite_date_ok": "For a viewing of property {ref}, {date} at {heure} is available.",
        "visite_date_prise": "For a viewing of property {ref}, {date} is unfortunately not available. We can offer:",
        "visite_proposition": "For a viewing of property {ref}, we can offer:",
        "visite_hors_preferences": "For property {ref}, we have no slot matching your preferences exactly. Here are our next available times:",
        "ligne_creneau": "- {date} at {heure}",
        "visite_reserve": "These times are subject to confirmation: please let us know which one suits you.",
        "visite_sans_creneau": "Your advisor will contact you to arrange an appointment.",
        "recherche_intro": "Here are the available properties matching your search:",
        "recherche_aucun": "We currently have no available property matching your search.",
        "precision_surface": "To refine our search: what minimum living area are you looking for?",
        "demande_generique": "We have received your message and will get back to you very soon.",
        "question_alertes": "Would you like to be notified by email when a new property matching your search becomes available? Simply reply “yes” to this message.",
        "politesse": "We remain at your disposal for any questions.\n\nKind regards,\n{agent}\nAgence Hoffmann Immobilier",
        "rgpd": "Your contact details are used only to follow up on your enquiry and are kept for at most 12 months after our last exchange. You can ask for their deletion at any time by replying to this message.",
        "sujet_alerte": "New properties matching your search",
        "alerte_intro": "Properties matching your search have just been listed or have changed:",
        "alerte_fin": "Simply reply to this message to arrange a viewing.",
        "stop": "To stop receiving these alerts, reply STOP.",
        "raison_nouveau": "new",
        "raison_baisse": "price reduced, previously {ancien}",
        "raison_retour": "available again",
        "maison": "House", "appartement": "Apartment",
        "vente": "for sale", "location": "for rent",
        "vendu": "sold", "loue": "rented", "sous_compromis": "under offer",
        "oui": "yes", "non": "no",
        "q_jardin": "Garden", "q_garage": "Garage", "q_cave": "Cellar", "q_terrasse": "Terrace",
        "q_surface": "Living area", "q_chambres": "Bedrooms", "q_annee_construction": "Year built",
        "q_classe_energie": "Energy class", "q_prix": "Price",
        "par_mois": "/ month",
        "jours": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "mois": ["January", "February", "March", "April", "May", "June", "July", "August",
                 "September", "October", "November", "December"],
        "format_date": "{jour} {j} {mois}", "format_heure": "{h}:{m:02d}", "a_heure": "{date} at {heure}",
    },
    "pt": {
        "sujet_reponse": "O seu pedido – {refs}",
        "sujet_recherche": "A sua procura de imóvel",
        "salutation_nom": "Bom dia {nom},",
        "salutation": "Bom dia,",
        "merci": "Obrigado pela sua mensagem e pelo interesse nos nossos imóveis.",
        "bien_infos": "{type} {transaction} em {commune} (ref. {ref}): {surface} m², {chambres} quarto(s), {prix}.",
        "bien_details": "Classe energética {classe}, construção de {annee}. Equipamentos: {equipements}.",
        "aucun_equipement": "sem equipamentos particulares",
        "questions_intro": "Para responder às suas perguntas:",
        "bien_indisponible": "Infelizmente, o imóvel {ref} em {commune} já não está disponível ({statut}).",
        "similaires_intro": "Eis alguns imóveis semelhantes que lhe podem interessar:",
        "aucun_similaire": "De momento não temos nenhum imóvel semelhante disponível.",
        "ligne_bien": "- {ref}: {type} em {commune}, {surface} m², {chambres} quartos, {prix}",
        "visite_date_ok": "Para a visita do imóvel {ref}, o dia {date} às {heure} está disponível.",
        "visite_date_prise": "Para a visita do imóvel {ref}, o dia {date} infelizmente não está disponível. Podemos propor:",
        "visite_proposition": "Para visitar o imóvel {ref}, podemos propor:",
        "visite_hors_preferences": "Para o imóvel {ref}, não temos disponibilidade que corresponda exatamente às suas preferências. Eis os nossos próximos horários:",
        "ligne_creneau": "- {date} às {heure}",
        "visite_reserve": "Estes horários estão sujeitos a confirmação: indique-nos qual lhe convém.",
        "visite_sans_creneau": "O seu consultor irá contactá-lo para marcar uma visita.",
        "recherche_intro": "Eis os imóveis disponíveis que correspondem à sua procura:",
        "recherche_aucun": "De momento não temos nenhum imóvel disponível que corresponda à sua procura.",
        "precision_surface": "Para afinar a procura: que área mínima pretende?",
        "demande_generique": "Recebemos a sua mensagem e entraremos em contacto muito em breve.",
        "question_alertes": "Deseja ser avisado(a) por email quando um novo imóvel correspondente à sua procura estiver disponível? Basta responder «sim» a esta mensagem.",
        "politesse": "Estamos ao seu dispor para qualquer questão.\n\nCom os melhores cumprimentos,\n{agent}\nAgence Hoffmann Immobilier",
        "rgpd": "Os seus dados de contacto são utilizados apenas para o acompanhamento do seu pedido e conservados no máximo 12 meses após o nosso último contacto. Pode pedir a sua eliminação a qualquer momento respondendo a esta mensagem.",
        "sujet_alerte": "Novos imóveis correspondentes à sua procura",
        "alerte_intro": "Foram publicados ou alterados imóveis correspondentes à sua procura:",
        "alerte_fin": "Basta responder a esta mensagem para marcar uma visita.",
        "stop": "Para deixar de receber estes alertas, responda STOP.",
        "raison_nouveau": "novo",
        "raison_baisse": "preço reduzido, antes {ancien}",
        "raison_retour": "novamente disponível",
        "maison": "Moradia", "appartement": "Apartamento",
        "vente": "para venda", "location": "para arrendar",
        "vendu": "vendido", "loue": "arrendado", "sous_compromis": "reservado",
        "oui": "sim", "non": "não",
        "q_jardin": "Jardim", "q_garage": "Garagem", "q_cave": "Cave", "q_terrasse": "Terraço",
        "q_surface": "Área", "q_chambres": "Quartos", "q_annee_construction": "Ano de construção",
        "q_classe_energie": "Classe energética", "q_prix": "Preço",
        "par_mois": "/ mês",
        "jours": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira",
                  "sábado", "domingo"],
        "mois": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
                 "setembro", "outubro", "novembro", "dezembro"],
        "format_date": "{jour}, {j} de {mois}", "format_heure": "{h}h{m:02d}", "a_heure": "{date} às {heure}",
    },
}

EQUIPEMENTS = ("jardin", "garage", "cave", "terrasse")


def txt(langue, cle, **valeurs):
    """Un bloc, rempli. Lève KeyError si une variable manque (jamais de "{...}" envoyé)."""
    return T[langue][cle].format(**valeurs)


# ---------------------------------------------------------------------------
# Mise en forme des valeurs de la base
# ---------------------------------------------------------------------------
def format_nombre(n, langue):
    n = round(float(n))
    groupes = f"{n:,}"                       # 685,000
    sep = {"fr": " ", "pt": " ", "de": ".", "en": ","}[langue]
    return groupes.replace(",", sep)


def format_prix(bien, langue):
    montant = format_nombre(bien["prix"], langue)
    prix = f"€{montant}" if langue == "en" else f"{montant} €"
    return f"{prix} {T[langue]['par_mois']}" if bien["transaction"] == "location" else prix


def format_date(d, langue):
    t = T[langue]
    return t["format_date"].format(jour=t["jours"][d.weekday()], j=d.day, mois=t["mois"][d.month - 1])


def format_creneau(debut, langue):
    """(date, heure) d'un créneau, en heure de Luxembourg."""
    local = debut.astimezone(ZoneInfo(FUSEAU))
    return format_date(local.date(), langue), T[langue]["format_heure"].format(h=local.hour, m=local.minute)


def valeurs_bien(bien, langue):
    t = T[langue]
    return {
        "ref": bien["reference"],
        "type": t[bien["type"]],
        "transaction": t[bien["transaction"]],
        "commune": bien["commune"],
        "surface": format_nombre(bien["surface"], langue),
        "chambres": bien["chambres"],
        "prix": format_prix(bien, langue),
    }


def ligne_bien(bien, langue):
    v = valeurs_bien(bien, langue)
    v["type"] = v["type"].lower() if langue in ("fr", "pt", "en") else v["type"]
    return txt(langue, "ligne_bien", **v)


def bloc_infos_bien(bien, langue):
    t = T[langue]
    equipements = [t[f"q_{e}"].lower() for e in EQUIPEMENTS if bien[e]] if langue != "de" \
        else [t[f"q_{e}"] for e in EQUIPEMENTS if bien[e]]
    lignes = [txt(langue, "bien_infos", **valeurs_bien(bien, langue))]
    lignes.append(txt(langue, "bien_details",
                      classe=bien["classe_energie"] or "-",
                      annee=bien["annee_construction"] or "-",
                      equipements=", ".join(equipements) or t["aucun_equipement"]))
    return "\n".join(lignes)


def bloc_questions(bien, questions, langue):
    """Réponses aux questions sur le bien, uniquement à partir des colonnes de la base."""
    t = T[langue]
    lignes = [t["questions_intro"]]
    for q in questions:
        if q in EQUIPEMENTS:
            valeur = t["oui"] if bien[q] else t["non"]
        elif q == "surface":
            valeur = f"{format_nombre(bien['surface'], langue)} m²"
        elif q == "chambres":
            valeur = str(bien["chambres"])
        elif q == "annee_construction":
            valeur = str(bien["annee_construction"] or "-")
        elif q == "classe_energie":
            valeur = bien["classe_energie"] or "-"
        elif q == "prix":
            valeur = format_prix(bien, langue)
        else:
            continue
        lignes.append(f"- {t['q_' + q]} : {valeur}" if langue == "fr" else f"- {t['q_' + q]}: {valeur}")
    return "\n".join(lignes)
