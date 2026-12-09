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

from fastapi import HTTPException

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


def choix_a_enregistrer(demande: str) -> str | None:
    """La valeur à écrire pour ce que le profil demande : `""` rend le choix à l'appareil.

    Lève 400 sur tout autre mot : une préférence se poste directement, sans l'écran.
    """
    if demande == "":
        return None
    if demande in LANGUES:
        return demande
    raise HTTPException(400, "Valeur invalide pour langue")
