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
from math import ceil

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

#: Le nom d'un objet tient dans les cinq lignes à côté du QR code, sous un repère d'une ligne.
NOM_MAX = 60

#: La largeur d'un caractère gras, en part de sa taille, arrondie au-dessus de la police de
#: l'image (DejaVu Sans Bold). Ce qui n'est pas nommé prend `_LARGEUR_COURANTE`.
_LARGEURS = dict.fromkeys("MWmw@%", 1.11) | dict.fromkeys("0123456789", 0.7)
_LARGEURS |= dict.fromkeys("-./: IJ", 0.42)
_LARGEUR_COURANTE = 0.86

#: Ce qui reste au repère, en points, marges et cadre ôtés : l'étiquette seule (51,4 mm), puis à
#: droite du QR code (23,4 mm).
_PLACE_SEUL, _PLACE_AVEC_QR = 145, 66
#: En dessous, un repère ne se lit plus d'un coup d'œil : à côté du QR code, il passe à la ligne.
_TAILLE_MIN = 9
#: Un repère qui passe à la ligne perd au plus un caractère large au bout de chacune.
_LIGNE_REMPLIE = _PLACE_AVEC_QR - 1.11 * _TAILLE_MIN
#: La hauteur du repère et du nom, du haut du texte au bord du cadre, et celle d'une ligne de
#: chacun (`.repere`, en part de sa taille ; `.dessous`), en points.
_HAUTEUR, _INTERLIGNE_REPERE, _LIGNE_DU_NOM = 79, 1.2, 10

_CSS = f"""
body {{ font-family: {FONT_SANS}; color: var(--ink); }}
.consigne {{ font-size: 9pt; color: var(--muted); margin-bottom: 5mm; }}
.etiquette {{ position: relative; display: inline-block; vertical-align: top; width: 58mm; height: 32mm;
  border: 0.3mm dashed var(--light-muted); padding: 3mm; margin: 0 2mm 2mm 0;
  break-inside: avoid; overflow: hidden; }}
.etiquette img {{ position: absolute; top: 3mm; left: 3mm; width: 26mm; height: 26mm; }}
.repere {{ display: block; font-weight: 700; line-height: 1.2; overflow-wrap: anywhere; }}
.dessous {{ display: block; font-size: 8pt; line-height: 1.25; color: var(--muted);
  overflow-wrap: anywhere; }}
.avec-qr span {{ margin-left: 28mm; }}
.seul {{ text-align: center; }}
.seul .repere {{ line-height: 18mm; }}
"""


def _largeur(repere: str) -> float:
    return sum(_LARGEURS.get(c, _LARGEUR_COURANTE) for c in repere) or 1


def _taille_du_repere(repere: str, avec_qr: bool) -> float:
    """En points : celle d'un repère de la série (« C-01 »), réduite pour un plus long.

    Une référence gravée sur la clé a neuf caractères : à taille fixe, elle était coupée au bord de
    l'étiquette, ou tombait sous le QR code (#4421)."""
    largeur = _largeur(repere)
    if avec_qr:
        return max(_TAILLE_MIN, min(20, _PLACE_AVEC_QR / largeur))
    return min(30, _PLACE_SEUL / largeur)


def _lignes_du_nom(repere: str) -> int:
    """Celles que ce repère laisse à côté du QR code : au-delà, le nom finit par « … ».

    Sous un repère de quatre lignes, la fin d'un long nom sortait du cadre, coupée au milieu
    des lettres (#4426)."""
    taille = _taille_du_repere(repere, avec_qr=True)
    largeur = _largeur(repere) * taille
    lignes = 1 if largeur <= _PLACE_AVEC_QR + 0.01 else ceil(largeur / _LIGNE_REMPLIE)
    return int((_HAUTEUR - lignes * taille * _INTERLIGNE_REPERE) // _LIGNE_DU_NOM)


def _etiquette(repere: str, dessous: str, qr: str = "") -> str:
    image = f'<img src="{qr}" alt="">' if qr else ""
    taille = _taille_du_repere(repere, bool(qr))
    borne = f' style="line-clamp:{_lignes_du_nom(repere)}"' if qr else ""
    return (
        f'<div class="etiquette{" avec-qr" if qr else " seul"}">{image}'
        f'<span class="repere" style="font-size:{taille:.1f}pt">{escape(repere)}</span>'
        f'<span class="dessous"{borne}>{dessous}</span></div>'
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
