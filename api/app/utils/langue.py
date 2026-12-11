"""La langue de l'interface : le choix du compte, sinon l'appareil, sinon le français (#3296).

## Ce que c'est

Décision de Philippe du 09/12/2026 (#3291) : la langue suit CHAQUE utilisateur — par
défaut celle de son navigateur ou de son appareil, modifiable dans son profil. Le
français reste la langue source et la langue par défaut ; l'anglais est la seule
seconde langue d'interface admise (`standards/11-interface-et-ux.md` §8). Les contenus
saisis par la copropriété restent dans la langue où ils ont été écrits.

## Le choix se stocke, la langue qui s'applique se calcule

`Utilisateur.langue` vaut `fr`, `en`, ou `NULL` : « suivre l'appareil ». Le `NULL` ne
s'écrit pas en `fr` à l'inscription : changer d'appareil change de langue sans rien
toucher au compte. La langue QUI S'APPLIQUE dépend de la requête (l'en-tête
`Accept-Language` du navigateur) : elle ne se calcule donc pas dans `UserRead`, qui se
construit aussi hors de toute requête, mais ici, et se sert par `GET /langue` — visiteur
non connecté compris. Le site et les apps la LISENT ; aucun client ne rejoue la règle.

L'en-tête ne se stocke ni ne se journalise : il ne sert qu'à la réponse.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

if TYPE_CHECKING:
    #  Une annotation seulement : `utils/messages_api` lit ce module, et les tables de
    #  libellés qu'importent les modèles lisent `messages_api` — l'import du modèle ici
    #  bouclerait (#3297).
    from app.models.core import Utilisateur

#: Les langues de l'interface, la langue source en tête.
LANGUES: tuple[str, ...] = ("fr", "en")

#: La langue de qui n'a rien choisi et dont l'appareil ne dit rien d'admis.
LANGUE_PAR_DEFAUT = "fr"

#: Ce qu'un en-tête `Accept-Language` peut peser avant d'être ignoré : un navigateur en
#: envoie quelques dizaines d'octets ; au-delà, l'en-tête est fabriqué.
TAILLE_MAX_ENTETE = 512
NOMBRE_MAX_LANGUES = 32


def _poids(parametres: list[str]) -> float:
    """Le `q=` d'une langue de l'en-tête (1 sans lui) ; un poids illisible vaut 0."""
    for parametre in parametres:
        nom, _, valeur = parametre.strip().partition("=")
        if nom.strip().lower() == "q":
            try:
                return float(valeur)
            except ValueError:
                return 0.0
    return 1.0


def langue_de_l_appareil(entete: str | None) -> str:
    """La langue admise que l'en-tête `Accept-Language` préfère, sinon le français.

    Seule l'étiquette primaire compte (`en-GB` → `en`, `fr-CA` → `fr`) ; à poids égal,
    la première citée l'emporte. `*`, une langue non admise, un poids nul, illisible
    ou hors de ]0, 1], un en-tête trop long : rien d'admis, donc le français.
    """
    if not entete or len(entete) > TAILLE_MAX_ENTETE:
        return LANGUE_PAR_DEFAUT
    candidates: list[tuple[float, int, str]] = []
    for rang, morceau in enumerate(entete.split(",")[:NOMBRE_MAX_LANGUES]):
        etiquette, *parametres = morceau.split(";")
        primaire = etiquette.strip().lower().split("-", 1)[0]
        poids = _poids(parametres)
        if primaire in LANGUES and 0 < poids <= 1:
            candidates.append((-poids, rang, primaire))
    return min(candidates)[2] if candidates else LANGUE_PAR_DEFAUT


def langue_effective(user: Utilisateur | None, entete: str | None) -> str:
    """La langue qui s'applique : le choix du compte, sinon celle de l'appareil."""
    if user is not None and user.langue in LANGUES:
        return user.langue
    return langue_de_l_appareil(entete)


def langue_admise(valeur: str | None) -> str:
    """La langue de la LISTE FERMÉE qui égale `valeur`, sinon la langue par défaut.

    Rend la constante de `LANGUES`, jamais la valeur reçue : ce qui entre dans un document
    (`<html lang="…">`) ne vient donc jamais de la requête, même si un appelant oubliait de
    la borner (#3338, alerte CodeQL « cross-site scripting » sur la fiche arrivant).
    """
    return next((langue for langue in LANGUES if langue == valeur), LANGUE_PAR_DEFAUT)


def choix_a_enregistrer(demande: str) -> str | None:
    """La valeur à écrire pour ce que le profil demande : `""` rend le choix à l'appareil.

    Lève 400 sur tout autre mot : une préférence se poste directement, sans l'écran.
    """
    if demande == "":
        return None
    if demande in LANGUES:
        return demande
    raise HTTPException(400, "Valeur invalide pour langue")


def retenir_le_compte(request: Request, user: Utilisateur) -> None:
    """Retient, pour la réponse à cette requête, le choix de langue du compte qui la fait.

    Posé par les dépendances qui authentifient (`auth/deps`) : le gestionnaire d'erreurs
    (`erreurs_globales`) ne connaît que la requête, et rend le refus dans cette langue.
    """
    request.state.langue_du_compte = user.langue


def langue_des_reponses(choix: str | None, entete: str | None) -> str:
    """La langue des refus de l'API (#3297) : le CHOIX du compte, sinon celle de l'appareil.

    La règle de `langue_effective`, appliquée au choix retenu par la requête : le site
    rend l'anglais à qui n'a rien choisi et dont l'appareil le demande (#3301), ses refus
    aussi. Jusqu'au lot 6, l'appareil était ignoré ici : un navigateur réglé en anglais
    aurait reçu des refus anglais dans une interface encore française.
    """
    return choix if choix in LANGUES else langue_de_l_appareil(entete)


def langue_des_envois(destinataire: Utilisateur | None) -> str:
    """La langue de ce qui PART vers quelqu'un hors de toute requête (#3298) : courriel,
    cloche, document — le CHOIX de son compte, sinon le français.

    Pas l'appareil : à l'envoi il n'y a pas de requête, donc pas d'`Accept-Language`, et
    l'en-tête ne se stocke pas (en tête de ce module). Un compte qui n'a rien choisi reçoit
    donc ce qu'il reçoit aujourd'hui (décision du lot 2, option A, #3297). Distinct de
    `langue_des_reponses`, qui suit l'appareil depuis le lot 6 (#3301) : ici, aucun appareil.
    Un destinataire sans compte (le syndic, un prestataire) : le français.
    """
    choix = getattr(destinataire, "langue", None)
    return choix if choix in LANGUES else LANGUE_PAR_DEFAUT


def langue_de_la_requete(request: Request | None) -> str:
    """La langue des réponses à cette requête : celle du compte retenu, sinon de l'appareil.

    `None` : une route appelée comme une fonction, hors de toute requête (les tests) — le
    français. FastAPI injecte toujours la requête d'un appel HTTP (#3349).
    """
    if request is None:
        return LANGUE_PAR_DEFAUT
    return langue_des_reponses(
        getattr(request.state, "langue_du_compte", None),
        request.headers.get("accept-language"),
    )
