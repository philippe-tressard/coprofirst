"""La fiche arrivant — ses consignes, et les textes fixes dans la langue de l'impression.

Extrait de `fiche_arrivant.py` le 11/12/2026 (#3338), qui approchait le plafond de 500
lignes quand la fiche a reçu sa langue : les rubriques saisies par le conseil (titre
découpé, une puce par ligne) et l'habillage qui les entoure.
"""

from __future__ import annotations

import re
from html import escape

from app.utils.messages_api import formuler


#: Le titre d'une rubrique tel que le conseil l'écrit : « 📦 1. Emménagement ».
#: Le pictogramme et le numéro se découpent à part (#2776), sans rien changer à la
#: saisie ; un titre écrit sans eux s'affiche tel quel. Le titre arrive ÉCHAPPÉ :
#: `&` ouvre une entité, jamais un pictogramme.
_TITRE = re.compile(r"(?P<pic>[^\w\s&;]{1,4})\s+(?:(?P<num>\d{1,3})[.)]\s+)?(?P<texte>\S.*)", re.S)
_TITRE_NUMERO = re.compile(r"(?P<num>\d{1,3})[.)]\s+(?P<texte>\S.*)", re.S)


def decouper_titre(titre: str) -> tuple[str, str, str]:
    """(pictogramme, numéro, texte) d'un titre de rubrique déjà échappé. PURE.

    Un pictogramme est un emoji ou un symbole hors du latin de base (au-delà de
    U+2000) : un tiret ou une astérisque en tête restent dans le texte.
    """
    m = _TITRE.fullmatch(titre.strip())
    if m and all(ord(c) > 0x2000 for c in m["pic"]):
        return m["pic"], m["num"] or "", m["texte"]
    m = _TITRE_NUMERO.fullmatch(titre.strip())
    if m:
        return "", m["num"], m["texte"]
    return "", "", titre


#: L'intitulé des consignes : l'en-tête de la fiche et leur section le disent tous deux.
TITRE_CONSIGNES = "Consignes de la copropriété"


def dire(gabarit: str, langue: str, **valeurs: str) -> str:
    """Un texte fixe de la fiche dans la langue choisie à l'impression (#3338) : la section
    `documents` du catalogue, le français tel qu'aujourd'hui. Les valeurs arrivent échappées."""
    return formuler(gabarit, langue, "documents", **valeurs)


def _build_regle(titre: str, contenu: str) -> str:
    """Une rubrique : son numéro, son titre, et une puce par ligne saisie.

    Le pictogramme du titre ne s'imprime plus (11/12/2026) : sa colonne prenait 51 px de
    large à chaque rubrique, et les consignes ne tenaient plus sur la feuille. Il reste
    découpé du titre, pour ne pas s'y lire en tête du texte. L'écran des consignes
    (`ConsignesArrivant.svelte`) montre le titre tel que le conseil l'a saisi, emoji
    compris : la divergence est voulue, l'écran n'a pas de feuille à tenir."""
    _, num, texte = decouper_titre(titre)
    #  « Une ligne par consigne », dit l'aide de saisie : chaque ligne devient une
    #  puce. Le contenu arrive échappé ; un saut de ligne n'y coupe aucune balise.
    puces = "".join(f"<li>{ligne}</li>" for ligne in contenu.split("\n") if ligne.strip())
    numero = f'<span class="regle-numero">{num}</span>' if num else ""
    return (
        '<div class="regle">'
        f'<div class="regle-titre">{numero}{texte}</div>'
        f'<ul class="regle-contenu">{puces}</ul>'
        "</div>\n"
    )


#: Le rappel qui ouvre les consignes — un texte du produit, traduit comme l'habillage.
RAPPEL = (
    "À la demande du Conseil syndical, il est rappelé à Mesdames et Messieurs les résidents "
    "que les dispositions du règlement de copropriété relatives aux parties communes et à la "
    "vie collective doivent être respectées par tous et notamment ce qui suit."
)

#: La note sous les consignes ; `{adresse}` arrive échappée.
NOTE_REGLEMENT = (
    "Ce document est un résumé. Le règlement complet est disponible sur "
    "<strong>{adresse}</strong> → Résidence."
)


def consignes_html(
    adresse: str, consignes: list[tuple[str, str]], langue: str, langue_consignes: str
) -> str:
    """L'habillage dans la langue de la fiche ; les rubriques dans la leur (#3338) — le
    français tant que le conseil n'a pas validé leur anglais, et `lang` le dit."""
    attribut = "" if langue_consignes == langue else f' lang="{langue_consignes}"'
    html = (
        f'<section>\n  <div class="sec-titre"><h3>📋 {dire(TITRE_CONSIGNES, langue)}</h3></div>\n'
    )
    html += f'  <p class="rappel">{dire(RAPPEL, langue)}</p>\n'
    html += f"<div{attribut}>" + "".join(_build_regle(t, c) for t, c in consignes) + "</div>\n"
    html += "</section>\n"
    note = dire(NOTE_REGLEMENT, langue, adresse=escape(adresse))
    html += f'<p class="consigne-footer-note">{note}</p>\n'
    return html
