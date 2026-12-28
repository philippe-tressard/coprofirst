"""L'expéditeur d'un courriel reçu : UNE adresse, lue une fois, sur l'en-tête brut (#4236).

## Pourquoi un module

L'adresse d'un expéditeur sert à deux questions : « ce message vient-il bien de lui ? »
(`courriel_authenticite`) et « quel compte est-ce ? » (la relève, les transferts, le
classement). Elles portent sur la même adresse, donc elle se lit à un seul endroit.

`courriel_authenticite.verifier_expediteur` est le SEUL à lire l'en-tête, par ce module, et
rend l'expéditeur avec son verdict (`Authenticite.expediteur`). Tous les autres reçoivent
cette valeur-là. 🔒 `tests/test_courriel_expediteur.py`.

## Ce que lit `lire_expediteur`

La structure se lit AVANT le décodage : guillemets, commentaires et chevrons sont ceux de
l'en-tête reçu, jamais ceux d'un nom encodé. Le nom affiché se décode ensuite, seul.

Un message sans en-tête d'expéditeur, qui en porte plusieurs, ou dont l'en-tête porte
plusieurs adresses, ne dit pas qui l'a écrit : il est refusé, et le conseil lit pourquoi.

## La forme rendue

« Nom <adresse> », ou l'adresse seule. C'est elle qui se stocke et s'affiche, et
`parseaddr` y retrouve toujours les deux mêmes parties : le nom est nettoyé, mis entre
guillemets s'il le faut, et l'ensemble tient dans la colonne (`LONGUEUR_MAX`).
"""

from __future__ import annotations

import re
from email.parser import BytesHeaderParser
from email.utils import parseaddr

import dkim

from app.utils.courriel_decodage import _texte

#: La plus longue forme rendue — celle des colonnes `expediteur` : jamais coupée après coup.
LONGUEUR_MAX = 300
#: Un nom affiché plus long n'apprend rien.
_NOM_MAX = 120
#: Au-delà, l'en-tête n'est pas celui d'une personne.
_EN_TETE_MAX = 2_000

#: Ce qui se montre quand l'expéditeur n'a pas pu être lu. Entre parenthèses, `parseaddr` n'y
#: trouve aucune adresse : aucun compte.
EXPEDITEUR_INCONNU = "(expéditeur non reconnu)"

ILLISIBLE = "l'expéditeur du message est illisible"
ABSENT = "le message ne dit pas qui l'a envoyé"
PLUSIEURS = "le message porte plusieurs expéditeurs : on ne peut pas dire qui l'a écrit"

_NOM_EN_TETE = "from"
_CITE, _COMMENTAIRE = "\x01", "\x02"
_ADRESSE = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@(?:[A-Za-z0-9_-]+\.)+[A-Za-z0-9-]+")
_COMME_UNE_ADRESSE = re.compile(r"[^\s<>,;:@\x01\x02]+@[^\s<>,;:@\x01\x02]+")
#: Un mot encodé (RFC 2047) hors guillemets : du nom, quoi qu'il contienne.
_MOT_ENCODE = re.compile(r"=\?[^?\s\"<>()]+\?[bq]\?[^?\s\"<>()]*\?=", re.IGNORECASE)
_A_CITER = re.compile(r"[\[\]()<>@,:;.]")


class ExpediteurIllisible(Exception):
    """L'en-tête ne désigne pas UNE personne. Le message est écrit pour le conseil."""


def _en_tete(brut: bytes) -> bytes:
    """L'UNIQUE en-tête d'expéditeur du message, vu par `dkimpy` — qui vérifie la signature.

    La relève lit le reste du message par le module `email` : les deux en voient autant.
    """
    try:
        entetes, _corps = dkim.rfc822_parse(brut)
    #  `dkimpy` lève `IndexError` sur un message dont la première ligne est une suite de ligne.
    except (dkim.DKIMException, IndexError) as exc:
        raise ExpediteurIllisible(ILLISIBLE) from exc
    vues = [v for nom, v in entetes if nom.strip().lower() == _NOM_EN_TETE.encode()]
    lues = [
        nom
        for nom, _v in BytesHeaderParser().parsebytes(brut).raw_items()
        if nom.strip().lower() == _NOM_EN_TETE
    ]
    if max(len(vues), len(lues)) > 1:
        raise ExpediteurIllisible(PLUSIEURS)
    if len(vues) != len(lues):
        raise ExpediteurIllisible(ILLISIBLE)
    if not vues:
        raise ExpediteurIllisible(ABSENT)
    return vues[0]


def masquer(valeur: str) -> str:
    """`valeur`, ses textes entre guillemets, ses commentaires et ses mots encodés masqués, à
    la même longueur. Lève `ExpediteurIllisible` si l'un d'eux ne se ferme pas."""
    masque, cite, profondeur, i = list(valeur), False, 0, 0
    while i < len(valeur):
        c = valeur[i]
        if cite or profondeur:
            signe = _CITE if cite else _COMMENTAIRE
            masque[i] = signe
            if c == "\\" and i + 1 < len(valeur):
                i += 1
                masque[i] = signe
            elif cite:
                cite = c != '"'
            else:
                profondeur += (c == "(") - (c == ")")
        elif c == '"':
            cite, masque[i] = True, _CITE
        elif c == "(":
            profondeur, masque[i] = 1, _COMMENTAIRE
        i += 1
    if cite or profondeur:
        raise ExpediteurIllisible(ILLISIBLE)
    return _MOT_ENCODE.sub(lambda mot: _CITE * len(mot[0]), "".join(masque))


def _partager(valeur: str) -> tuple[str, str]:
    """`(nom brut, adresse)` d'un en-tête d'expéditeur, encore encodé."""
    masque = masquer(valeur)
    commentaire = "".join(c for c, m in zip(valeur, masque) if m == _COMMENTAIRE).strip("() ")
    ouvre, ferme = masque.find("<"), masque.find(">")
    if ouvre < 0:
        if len(_COMME_UNE_ADRESSE.findall(masque)) > 1:
            raise ExpediteurIllisible(PLUSIEURS)
        return commentaire, masque.replace(_COMMENTAIRE, " ").strip()
    if masque.count("<") > 1:
        raise ExpediteurIllisible(PLUSIEURS)
    if ferme < ouvre:
        raise ExpediteurIllisible(ILLISIBLE)
    adresse = masque[ouvre + 1 : ferme].strip()
    #  « jean@a.test <jean@a.test> » : le nom affiché répète l'adresse, sans guillemets.
    ailleurs = _COMME_UNE_ADRESSE.findall(masque[:ouvre] + " " + masque[ferme + 1 :])
    if any(a.strip("'").lower() != adresse.lower() for a in ailleurs):
        raise ExpediteurIllisible(PLUSIEURS)
    nom = "".join(c for c, m in zip(valeur[:ouvre], masque) if m != _COMMENTAIRE)
    nom = re.sub(r'\\(.)|"', lambda m: m.group(1) or "", nom).strip()
    return nom or commentaire, adresse


def _lisible(texte: str) -> str:
    return " ".join("".join(c if c.isprintable() else " " for c in texte).split())


def _forme(nom: str, adresse: str) -> str:
    """« Nom <adresse> », que `parseaddr` relit à l'identique — sinon l'adresse seule."""
    place = min(_NOM_MAX, LONGUEUR_MAX - len(adresse) - len('"" <>'))
    nom = _lisible(nom.replace('"', "").replace("\\", ""))[: max(place, 0)].strip()
    if not nom:
        return adresse
    entete = f'"{nom}" <{adresse}>' if _A_CITER.search(nom) else f"{nom} <{adresse}>"
    return entete if parseaddr(entete) == (nom, adresse) else adresse


def expediteur_de(valeur: str) -> str:
    """L'expéditeur que désigne la valeur BRUTE d'un en-tête, ou `ExpediteurIllisible`."""
    if len(valeur) > _EN_TETE_MAX:
        raise ExpediteurIllisible(ILLISIBLE)
    nom, adresse = _partager(_lisible(valeur))
    #  Une adresse ne s'encode pas (RFC 2047 § 5).
    if len(adresse) > 254 or "=?" in adresse or not _ADRESSE.fullmatch(adresse):
        raise ExpediteurIllisible(ILLISIBLE)
    return _forme(_texte(nom), adresse)


def autres_en_tetes(message) -> dict[str, str]:
    """Les en-têtes décodés du message, SANS l'expéditeur : qui les reçoit ne peut pas le
    relire à sa façon."""
    return {
        cle: _texte(valeur)
        for cle, valeur in message.items()
        if cle.strip().lower() != _NOM_EN_TETE
    }


def lire_expediteur(brut: bytes) -> str:
    """L'expéditeur du message reçu : « Nom <adresse> ». Lève `ExpediteurIllisible`."""
    return expediteur_de(_en_tete(brut).decode("utf-8", "replace"))
