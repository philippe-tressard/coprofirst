"""La planche d'étiquettes à découper : un repère, et un QR code qui ouvre la fiche (#4362).

🔴 **Aucun QR code sur une clé.** Le code contient l'adresse du site, qui nomme souvent la
résidence : une clé perdue avec lui dirait où elle sert. Une clé reçoit donc DEUX étiquettes : son
repère seul, à attacher au trousseau, et le QR code à coller à l'endroit où elle se range. Un
matériel ou un stock de consommables n'en reçoit qu'une.

🔴 Jamais ce qu'une clé ouvre, son nom ni son rangement : l'étiquette ne porte que le repère. Le
nom d'un matériel ou d'un consommable s'y lit, il n'apprend rien.

Le QR code n'ouvre rien à qui n'est pas connecté : la fiche est réservée au conseil.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape

from app.models.materiel import CLE, ObjetCommun
from app.utils.extrait_texte import couper_au_mot
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.liens import adresse_du_site, lien_element
from app.utils.messages_api import formuler_document
from app.utils.pdf_theme import (
    FONT_SANS,
    PALETTE_CSS,
    REMISE_A_ZERO_CSS,
    document_html,
    html_to_pdf,
    qr_data_uri,
    regle_page,
)

#: Le nom d'un objet tient dans les cinq lignes à côté du QR code.
NOM_MAX = 60

_CSS = f"""
body {{ font-family: {FONT_SANS}; color: var(--ink); }}
.consigne {{ font-size: 9pt; color: var(--muted); margin-bottom: 5mm; }}
.etiquette {{ display: inline-block; vertical-align: top; width: 58mm; height: 32mm;
  border: 0.3mm dashed var(--light-muted); padding: 3mm; margin: 0 2mm 2mm 0;
  break-inside: avoid; overflow: hidden; }}
.etiquette img {{ float: left; width: 26mm; height: 26mm; margin-right: 2mm; }}
.repere {{ display: block; font-size: 20pt; font-weight: 700; line-height: 1.2; }}
.dessous {{ display: block; font-size: 8pt; line-height: 1.25; color: var(--muted); }}
.avec-qr span {{ margin-left: 28mm; }}
.seul {{ text-align: center; }}
.seul .repere {{ font-size: 30pt; line-height: 18mm; }}
"""


def _etiquette(repere: str, dessous: str, qr: str = "") -> str:
    image = f'<img src="{qr}" alt="">' if qr else ""
    return (
        f'<div class="etiquette{" avec-qr" if qr else " seul"}">{image}'
        f'<span class="repere">{escape(repere)}</span>'
        f'<span class="dessous">{dessous}</span></div>'
    )


def planche_html(objets: Sequence[ObjetCommun], langue: str = LANGUE_PAR_DEFAUT) -> str:
    """La planche, en HTML autonome."""
    site = adresse_du_site()
    morceaux = []
    for objet in objets:
        qr = qr_data_uri(site + lien_element("objet", objet.id))
        if objet.nature == CLE:
            trousseau = formuler_document("À attacher au trousseau", langue)
            place = formuler_document("À coller là où la clé se range", langue)
            morceaux += [_etiquette(objet.repere, trousseau), _etiquette(objet.repere, place, qr)]
        else:
            morceaux.append(
                _etiquette(objet.repere, escape(couper_au_mot(objet.libelle, NOM_MAX)), qr)
            )
    consigne = formuler_document(
        "Découpez en suivant les pointillés. Le QR code d'une clé se colle à l'endroit où elle "
        "se range, jamais sur la clé.",
        langue,
    )
    return document_html(
        formuler_document("Étiquettes", langue),
        PALETTE_CSS + REMISE_A_ZERO_CSS + regle_page(numeroter=False) + _CSS,
        f'<p class="consigne">{consigne}</p>{"".join(morceaux)}',
        langue=langue,
    )


def planche_pdf(objets: Sequence[ObjetCommun], langue: str = LANGUE_PAR_DEFAUT) -> bytes:
    return html_to_pdf(planche_html(objets, langue))


__all__ = ["planche_html", "planche_pdf"]
