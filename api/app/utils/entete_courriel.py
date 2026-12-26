"""La ligne « Mail reçu de X le …, transféré par Y » : comment elle s'écrit, se relit, et
perd ses noms (#4137, 26/12/2026).

Le CODE l'écrit en tête de chaque courriel versé à un dossier (`reponse_courriel`). Les
noms y vivent dans le TEXTE, pas dans une colonne : la suppression d'un compte les
laissait, et l'assistant les recevait alors qu'on lui désigne chacun par son rôle.

Ici, la forme seule, sans base. Qui est X, qui est Y : `entete_compte_supprime` à la
suppression, `synthese_affaire/correspondants` avant l'assistant.

🔴 Seule cette ligne se réécrit, jamais ce que la personne a écrit. Et sa version sans nom
garde `DEBUT_DE_L_ENTETE` à la lettre : c'est à lui que `courriel_meme_message` reconnaît
un message — comme l'image d'avant, après un retour arrière.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from html import escape, unescape

from app.utils.noms import ANCIEN_RESIDENT, cle_de_personne

#: Le début de la ligne : c'est à lui que `courriel_meme_message` reconnaît un message (le
#: texte reçu, lui, est échappé).
DEBUT_DE_L_ENTETE = "<p><em>Mail reçu de "
#: Le libellé d'avant le 28/09/2026. Des Suites le portent encore.
DEBUT_D_AVANT = "<p><em>Réponse de "

_ANCIEN = f"un {ANCIEN_RESIDENT.lower()}"
#: À la place du nom d'un compte supprimé : « Mail reçu de la part d'un ancien résident ».
AUTEUR_SUPPRIME = f"la part d'{_ANCIEN}"
#: Et de celui qui a transféré : « transféré par un ancien résident ».
TRANSFEREUR_SUPPRIME = _ANCIEN

#: La date est la dernière avant la fin : un nom peut contenir « le ».
_LIGNE = re.compile(
    r"(?P<debut><p><em>(?:Mail reçu|Réponse) )(?P<de>de (?P<nom>[^<>]*))"
    r"(?P<date> le \d{1,2}(?:er)? [^\W\d_]+ \d{4} à \d{2}:\d{2})"
    r"(?:, transféré par (?P<par>[^<>]*))?</em></p>"
)


@dataclass(frozen=True)
class Entete:
    """Une ligne d'en-tête trouvée dans un texte."""

    #: La ligne entière, telle qu'elle est écrite : même ligne, même message.
    ligne: str
    nom: str
    #: Qui l'a transféré — `None` : personne, l'auteur du message l'a envoyé lui-même.
    par: str | None
    #: Ce qui la précède dans le texte (la marque d'une fusion, un titre).
    avant: str


def ligne_d_entete(nom: str, date: str, par: str | None = None) -> str:
    """La ligne, telle qu'elle entre au fil. Les noms sont ÉCHAPPÉS."""
    suite = f", transféré par {escape(par, quote=False)}" if par else ""
    return f"{DEBUT_DE_L_ENTETE}{escape(nom, quote=False)} le {date}{suite}</em></p>"


def _lue(trouvee: re.Match) -> Entete:
    par = trouvee["par"]
    return Entete(
        ligne=trouvee[0],
        nom=unescape(trouvee["nom"]).strip(),
        par=unescape(par).strip() if par is not None else None,
        avant=trouvee.string[: trouvee.start()],
    )


def entetes(html: str | None) -> list[Entete]:
    """Les lignes d'en-tête d'un texte — plusieurs dans la description d'une fusion."""
    return [_lue(t) for t in _LIGNE.finditer(html or "")]


def reecrire(html: str, remplacer: Callable[[Entete], tuple[str | None, str | None]]) -> str:
    """Le texte, chaque ligne d'en-tête réécrite : `remplacer` rend ce qui prend la place
    de « de X » (« du syndic ») et de celui qui a transféré, `None` pour les garder. Le
    reste ne bouge pas."""

    def une(trouvee: re.Match) -> str:
        de, par = remplacer(_lue(trouvee))
        de = trouvee["de"] if de is None else escape(de, quote=False)
        transfere = ""
        if trouvee["par"] is not None:
            par = trouvee["par"] if par is None else escape(par, quote=False)
            transfere = f", transféré par {par}"
        return f"{trouvee['debut']}{de}{trouvee['date']}{transfere}</em></p>"

    return _LIGNE.sub(une, html)


def cle_du_nom(nom_complet: str | None) -> str:
    """Le même nom, à la casse, aux accents et à l'ORDRE près : un courriel affiche « Jean
    Dupont » ou « DUPONT Jean ». Vide pour un seul mot : un prénom ne désigne personne."""
    mots = sorted(cle_de_personne(nom_complet).split())
    return " ".join(mots) if len(mots) > 1 else ""


__all__ = [
    "AUTEUR_SUPPRIME",
    "DEBUT_DE_L_ENTETE",
    "DEBUT_D_AVANT",
    "Entete",
    "TRANSFEREUR_SUPPRIME",
    "cle_du_nom",
    "entetes",
    "ligne_d_entete",
    "reecrire",
]
