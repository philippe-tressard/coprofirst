"""Les refus de l'API et les libellés du serveur, en français et en anglais (#3297).

## Pourquoi un catalogue à clés françaises

Lot 2 du chantier bilingue (#3291). Le français est la langue source : le code lève ses
refus en français, tels qu'aujourd'hui (`raise HTTPException(404, f"{libelle} introuvable")`),
et `utils/messages_api.json` tient, pour chaque phrase, son anglais et un `code` stable —
un identifiant français (`standards/11` §8). Réécrire les quelque 400 points de levée en
appels à un catalogue aurait fait 400 occasions de changer une phrase par mégarde ; ici,
le code ne bouge pas, et le catalogue RECONNAÎT ce qu'il lève : une phrase exacte, ou un
gabarit dont les valeurs se relisent (`{libelle} introuvable` ← « Lot introuvable »).

🔒 `tests/test_messages_api.py` lit chaque `detail` levé dans `app/` (et chaque texte passé
aux portes qui en lèvent, `ou_404`, `exiger_moderateur`…) et refuse celui qui manque au
catalogue ; ce que le code calcule ailleurs (`str(exc)`) se déclare sous un plafond.

## Ce que la réponse devient

`erreurs_globales.corps_du_refus` : `{"detail": <phrase dans la langue>, "code": <code>}`.
Le `detail` reste une PHRASE — les apps iOS 1.0 et 1.1 en circulation ne lisent que
cette forme (`standards/09` §8, règle 4) — et le `code` s'y ajoute, champ que les clients
ignorent jusqu'à ce qu'ils s'en servent. En français, le `detail` est celui d'aujourd'hui,
à l'octet. La langue : `utils/langue.langue_des_reponses`.

## Les textes

Une valeur placée dans un gabarit (« Lot » dans « Lot introuvable ») se traduit quand le
message la déclare texte du code (`traduits`) : la table `textes` du catalogue, à clés
françaises, qui porte aussi les libellés des tables du serveur (`LIBELLES_ROLE`,
`LIBELLES_CATEGORIE`…). Toute autre valeur — le nom d'un prestataire, un numéro, un motif —
reste telle qu'écrite, même si elle ressemble à un texte du code (« Cave »).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from app.utils.langue import LANGUE_PAR_DEFAUT

CATALOGUE = Path(__file__).with_name("messages_api.json")

_PARAMETRE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")

#: Au-delà, une phrase n'est pas un refus écrit par le code (un `str(exc)` qui recopie un
#: texte importé) : on ne lui essaie pas les gabarits, dont le coût croît avec la longueur.
LONGUEUR_MAX_GABARIT = 2000


@dataclass(frozen=True)
class Message:
    code: str  #: identifiant stable, en français — ce que la réponse porte
    francais: str  #: la phrase telle que le code la lève, gabarit compris
    anglais: str
    #: les valeurs du gabarit qui sont des textes du code (un libellé passé à `ou_404`),
    #: traduites ; toute autre valeur — un nom, un numéro, un motif saisi — reste telle quelle
    traduits: tuple[str, ...] = ()


@dataclass(frozen=True)
class Catalogue:
    messages: tuple[Message, ...]
    par_phrase: dict[str, Message]  #: la phrase française (ou le gabarit) → son message
    gabarits: tuple[tuple[re.Pattern[str], Message], ...]
    textes: dict[str, str]  #: un texte du code, en français → son anglais
    #: les textes à valeurs (`le contenu ne correspond pas à un fichier {extension}…`) :
    #: un fragment du code qui porte lui-même une donnée (#3523)
    textes_gabarits: tuple[tuple[re.Pattern[str], str], ...] = ()


def lire_catalogue() -> dict:
    """Le fichier tel qu'il est écrit (les contrôles y relèvent les doublons)."""
    return json.loads(CATALOGUE.read_text(encoding="utf-8"))


def _motif(gabarit: str) -> re.Pattern[str]:
    """`{libelle} introuvable` → l'expression qui reconnaît « Lot introuvable »."""
    morceaux = _PARAMETRE.split(gabarit)
    corps = "".join(
        re.escape(m) if rang % 2 == 0 else f"(?P<{m}>.+?)" for rang, m in enumerate(morceaux)
    )
    return re.compile(corps, re.DOTALL)


def _litteral(gabarit: str) -> int:
    return len(_PARAMETRE.sub("", gabarit))


#: Les sections de phrases du catalogue : les refus de l'API (#3297) ; les textes de la
#: cloche, traduits à la pose pour le destinataire, l'habillage des courriels et les textes
#: fixes des documents imprimables (#3298) ; la pastille « qui la lit », que l'API compose
#: dans la langue du lecteur (`lecture_pastille`, #3349) ; ce que l'API dit du patrimoine
#: des lots — les constats de l'onglet Lots et la phrase qui explique un lot (#3495) ; les
#: gestes de l'historique d'un bail (`historique_bail_phrases`, #3974) ; ce que la personne lit
#: avant de demander la suppression de son compte (`demande_suppression`, #4203).
#: Séparées pour qu'une valeur saisie (le corps d'une notification) ne se reconnaisse que
#: parmi les phrases de son canal.
SECTIONS: tuple[str, ...] = (
    "messages",
    "notifications",
    "courriels",
    "documents",
    "lectures",
    "patrimoine",
    "baux",
    "ventes",
    "suppression",
)


@cache
def catalogue(section: str = "messages") -> Catalogue:
    brut = lire_catalogue()
    messages = tuple(
        Message(code, entree["fr"], entree["en"], tuple(entree.get("traduits", ())))
        for code, entree in brut[section].items()
    )
    #  Le gabarit le plus précis d'abord : « Visite {i} : titre vide. » avant
    #  « Visite {i} : {detail}. », qui le reconnaîtrait aussi.
    gabarits = sorted(
        (m for m in messages if _PARAMETRE.search(m.francais)), key=lambda m: -_litteral(m.francais)
    )
    textes = dict(brut["textes"])
    return Catalogue(
        messages=messages,
        par_phrase={m.francais: m for m in messages},
        gabarits=tuple((_motif(m.francais), m) for m in gabarits),
        textes=textes,
        textes_gabarits=tuple(
            (_motif(fr), en)
            for fr, en in sorted(textes.items(), key=lambda t: -_litteral(t[0]))
            if _PARAMETRE.search(fr)
        ),
    )


def reconnaitre(phrase: str, section: str = "messages") -> tuple[Message, dict[str, str]] | None:
    """Le message que cette phrase française réalise, et les valeurs de son gabarit."""
    connu = catalogue(section).par_phrase.get(phrase)
    if connu is not None:
        return connu, {}
    if len(phrase) > LONGUEUR_MAX_GABARIT:
        return None
    for motif, message in catalogue(section).gabarits:
        trouve = motif.fullmatch(phrase)
        if trouve:
            return message, trouve.groupdict()
    return None


def texte(fr: str, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Un texte du code (un libellé, un nom) dans la langue ; le français s'il n'en a pas."""
    if langue == LANGUE_PAR_DEFAUT:
        return fr
    return catalogue().textes.get(fr, fr)


def formuler(gabarit: str, langue: str, section: str = "courriels", **valeurs: str) -> str:
    """Un gabarit DU CODE, connu par sa phrase française, dans la langue, valeurs placées.

    Le pendant de `traduire` pour un texte que le code compose lui-même (l'habillage d'un
    courriel) : pas de reconnaissance, le gabarit est nommé. En français, et pour un gabarit
    absent du catalogue, `gabarit.format(**valeurs)` — le texte d'aujourd'hui : un envoi ne
    tombe jamais pour une traduction manquante. 🔒 `test_messages_api.py` exige que
    chaque gabarit appelé y soit.
    """
    message = catalogue(section).par_phrase.get(gabarit)
    modele = gabarit if message is None or langue == LANGUE_PAR_DEFAUT else message.anglais
    return modele.format(**valeurs) if valeurs else modele


def formuler_document(gabarit: str, langue: str, **valeurs: str) -> str:
    """Un texte fixe d'un document imprimable (fiche arrivant, suivi des affaires) dans la
    langue choisie : la section `documents` du catalogue, le français tel qu'aujourd'hui. Les
    valeurs arrivent déjà échappées : c'est l'appelant qui les prépare. Écrite deux fois
    avant #3435."""
    return formuler(gabarit, langue, "documents", **valeurs)


def formuler_selon_nombre(
    singulier: str, pluriel: str, n: int, langue: str, section: str = "courriels", **valeurs: str
) -> str:
    """`formuler`, le gabarit choisi selon le nombre et la règle de la LANGUE (#3392).

    Le pendant serveur de `$tn` (`front/src/lib/i18n`) : le français garde le singulier
    jusqu'à 1 (« 0 vote »), l'anglais seulement pour 1 (« 0 votes »). `{n}` reçoit le
    nombre, sauf si l'appelant le passe déjà mis en forme.
    """
    est_pluriel = n > 1 if langue == LANGUE_PAR_DEFAUT else n != 1
    valeurs.setdefault("n", str(n))
    return formuler(pluriel if est_pluriel else singulier, langue, section, **valeurs)


def fragment(fr: str, langue: str) -> str | None:
    """Un fragment du code dans la langue — un texte, un texte à valeurs, ou un refus
    entier du catalogue placé dans un autre — ; `None` s'il n'est connu sous aucune forme."""
    connu = catalogue().textes.get(fr)
    if connu is not None:
        return connu
    for motif, anglais in catalogue().textes_gabarits:
        trouve = motif.fullmatch(fr)
        if trouve:
            return _PARAMETRE.sub(lambda m: trouve.groupdict().get(m[1], m[0]), anglais)
    traduit, code = traduire(fr, langue)
    return traduit if code is not None else None


def valeur_traduite(fr: str, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Une valeur `traduits` d'un gabarit dans la langue (point 3 de #3307, #3523).

    Un texte du code (`textes`), un texte à valeurs (`textes` à gabarit), un refus entier
    (« Visite {i} : {detail}. »), ou une liste de ceux-ci jointe par « , ». Ce qui n'est
    connu sous aucune de ces formes reste tel qu'écrit, comme toute valeur.
    """
    if langue == LANGUE_PAR_DEFAUT:
        return fr
    connu = fragment(fr, langue)
    if connu is not None:
        return connu
    morceaux = fr.split(", ")
    if len(morceaux) > 1:
        traduits = [fragment(m, langue) for m in morceaux]
        if all(t is not None for t in traduits):
            return ", ".join(traduits)
    return fr


def traduire(phrase: str, langue: str, section: str = "messages") -> tuple[str, str | None]:
    """La phrase dans la langue, et son code ; une phrase inconnue passe telle quelle.

    En français, la phrase rendue EST celle reçue : rien ne se recompose.
    """
    trouve = reconnaitre(phrase, section)
    if trouve is None:
        return phrase, None
    message, valeurs = trouve
    if langue == LANGUE_PAR_DEFAUT:
        return phrase, message.code

    def valeur(m: re.Match[str]) -> str:
        if m[1] not in valeurs:
            return m[0]
        return valeur_traduite(valeurs[m[1]], langue) if m[1] in message.traduits else valeurs[m[1]]

    rendu = _PARAMETRE.sub(valeur, message.anglais)
    return rendu, message.code
