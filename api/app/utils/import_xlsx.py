"""Lecture d'un classeur Excel d'import — la mécanique, écrite une fois.

Les trois imports (lots, télécommandes, vigiks) partageaient **trois fonctions
identiques au mot près** : `normaliser`, `importer_depuis_bytes` et
`importer_depuis_fichier`. Seuls le nom dans la docstring et le traitement de
lignes appelé changeaient. Cinquante-sept lignes recopiées trois fois, dont la
gestion d'`openpyxl` absent, l'ouverture en lecture seule, la fermeture du
classeur et la transaction.

C'est la duplication décrite par `standards/02-factorisation.md` §2 : la mécanique
d'un import n'a aucune raison de dépendre de ce qu'on importe. Ce qui diffère
vraiment — comment interpréter les lignes — reste dans chaque module, sous la
forme d'un `traiter(rows, session, remplacer)` passé en paramètre.

Ce qui n'est **pas** ici, volontairement : la lecture des colonnes, la résolution
des bâtiments, la détection des doublons. Ce sont trois règles métier distinctes
qui se ressemblent peu ; les fondre créerait le couplage que le §4 du même
standard met en garde.
"""

import io
import re
import unicodedata
import zipfile
from pathlib import Path
from typing import Callable, Optional

from sqlmodel import Session, select

from app import contexte
from app.utils import tours

#: Les porteurs d'accès qui ne sont PAS des résidents — parkings publics, accès
#: de la mairie, prestataire d'entretien. Une ligne à leur nom n'a personne à
#: rapprocher : l'import la met de côté au lieu de la laisser en attente
#: éternelle dans l'écran d'administration.
#:
#: 🔴 Ces trois noms étaient écrits DEUX fois (14/09/2026, #779) — une fois dans
#: chaque importeur — et le classeur des télécommandes en ajoute deux qui lui
#: sont propres. C'est un NOYAU commun enrichi localement, la forme même que la
#: recopie détruit : ajouter un quatrième non-résident demandait deux gestes, et
#: le second s'oublie.
#:
#: ⚠️ Ces valeurs sont des noms propres de CETTE copropriété, et elles n'ont
#: rien à faire dans le code — même famille que « 5Hostachy » (v1.36.7) et que
#: « 4 SAISONS » (#953). Les réunir ici est le PRÉALABLE à les administrer : on
#: ne déplace pas vers un écran ce qui est écrit à deux endroits.
NOMS_NON_RESIDENTS = frozenset(
    {
        "PARKINGS PUBLIQUES",
        "0. ACCES MAIRIE",
        "ATPE",
    }
)

#: Signature du traitement propre à chaque import : (lignes, session, remplacer) → stats.
Traitement = Callable[[list, Session, bool], dict]

_ERREUR_OPENPYXL = "openpyxl n'est pas installé. Ajouter au requirements.txt."

#: Ce que fait la case « remplacer » des imports de badges (télécommandes, Vigik, #2949).
REMPLACER_EN_ATTENTE = "Supprimer les imports en_attente avant ré-import"


def note_hors_residents(ligne: int) -> str:
    """La note d'une ligne mise de côté parce qu'elle nomme un `NOMS_NON_RESIDENTS` (#2949)."""
    return f"Ignoré automatiquement (hors résidents) — ligne Excel {ligne}"


def note_numero_ambigu(ligne: int) -> str:
    """La note d'une ligne dont plusieurs lots portent le numéro (#4090) : à choisir."""
    return f"Plusieurs lots portent ce numéro : lot à choisir — ligne Excel {ligne}"


#: La note d'une ligne dont le nom est celui de deux foyers, sans lot pour les départager. Aucun
#: nom : la note survit à celui du fichier, qui s'efface (#3803).
NOTE_NOM_PARTAGE = "Deux foyers portent ce nom : lot à choisir"


#: Ce qu'un classeur peut peser une fois DÉCOMPRESSÉ, et ce qu'il peut compter. Mesuré sur
#: les six classeurs réels de la résidence (29/12/2026) : au plus 127 Ko décompressés, 274
#: lignes et 22 colonnes. Vingt mille lignes, c'est soixante-dix résidences comme elle.
DECOMPRESSE_MAX_MO = 40
LIGNES_MAX = 20_000
#: Au-delà, une colonne n'est qu'une mise en forme tirée jusqu'au bord de la feuille : ses
#: cellules ne se gardent pas, et le classeur se lit.
COLONNES_MAX = 256
#: La dernière ligne qu'Excel sait numéroter.
_DERNIERE_LIGNE_EXCEL = 1_048_576

CLASSEUR_DEMESURE = (
    "Ce classeur est trop grand pour être importé : ne gardez que la feuille et les lignes "
    "de la liste, puis recommencez."
)


def _demesure():
    from fastapi import HTTPException

    return HTTPException(413, CLASSEUR_DEMESURE)


def _refuser_un_classeur_demesure(source) -> None:
    """La taille décompressée que l'archive annonce, AVANT de la lire : `zipfile` ne rend
    jamais plus d'octets qu'annoncé."""
    with zipfile.ZipFile(source) as archive:
        taille = sum(piece.file_size for piece in archive.infolist())
    if taille > DECOMPRESSE_MAX_MO * 1024 * 1024:
        raise _demesure()


def _valeurs(feuille) -> list:
    """Les lignes d'une feuille, jusqu'à la dernière qui porte une valeur.

    Une mise en forme tirée jusqu'en bas de la feuille laisse des lignes vides après la
    liste : elles ne se gardent pas, et ne font pas refuser le classeur.
    """
    largeur = min(feuille.max_column, COLONNES_MAX) if feuille.max_column else None
    lignes: list = []
    vides: list = []
    for rang, ligne in enumerate(feuille.iter_rows(max_col=largeur, values_only=True), start=1):
        if rang > _DERNIERE_LIGNE_EXCEL:
            raise _demesure()
        ligne = ligne[:COLONNES_MAX]
        if all(valeur is None for valeur in ligne):
            if rang <= LIGNES_MAX:
                vides.append(ligne)
            continue
        if rang > LIGNES_MAX:
            raise _demesure()
        lignes += vides
        vides.clear()
        lignes.append(ligne)
    return lignes


def normaliser(s: Optional[str]) -> str:
    """Normalise une chaîne : majuscules, sans accents, espaces normalisés.

    Sert à comparer des noms saisis à la main dans trois fichiers différents —
    « Dupont-Martin », « DUPONT MARTIN » et « Dupont  Martin » doivent
    s'apparier. Écrite trois fois à l'identique jusqu'au 08/08/2026.
    """
    if not s:
        return ""
    s = s.strip().upper()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return " ".join(s.split())


@tours.tour(tours.CLASSEUR)
def _lignes(source) -> list:
    """Toutes les lignes de la première feuille, classeur refermé derrière.

    `read_only` + `data_only` : on lit des valeurs, jamais des formules, et sans
    charger le classeur entier en mémoire — un import de lots fait plusieurs
    milliers de lignes.
    """
    try:
        import openpyxl  # type: ignore
    except ImportError:
        raise RuntimeError(_ERREUR_OPENPYXL)

    _refuser_un_classeur_demesure(source)
    classeur = openpyxl.load_workbook(source, read_only=True, data_only=True)
    try:
        return _valeurs(classeur.active)
    finally:
        #  Fermeture dans un `finally` : en `read_only`, openpyxl garde un
        #  descripteur ouvert sur l'archive. Les trois copies d'origine
        #  fermaient après la lecture, donc jamais si celle-ci levait.
        classeur.close()


def lignes_du_classeur(contenu: bytes) -> list:
    """Les lignes d'un classeur reçu en octets — pour un import qui n'a pas la forme
    « une ligne, un objet en attente » de `importeurs` (l'état descriptif, #2213)."""
    return _lignes(io.BytesIO(contenu))


@tours.tour(tours.CLASSEUR)
def feuille_du_classeur(contenu: bytes, nom: str) -> list | None:
    """Les lignes de la feuille `nom` (casse et accents ignorés), `None` si elle manque —
    la feuille « Clés » facultative de l'état descriptif (#2251)."""
    try:
        import openpyxl  # type: ignore
    except ImportError:
        raise RuntimeError(_ERREUR_OPENPYXL)

    source = io.BytesIO(contenu)
    _refuser_un_classeur_demesure(source)
    classeur = openpyxl.load_workbook(source, read_only=True, data_only=True)
    try:
        for feuille in classeur.worksheets:
            if normaliser(feuille.title) == normaliser(nom):
                return _valeurs(feuille)
        return None
    finally:
        classeur.close()


def importer_bytes(
    contenu: bytes,
    session: Session,
    remplacer: bool,
    traiter: Traitement,
) -> dict:
    """Import depuis des octets en mémoire — chemin du téléversement HTTP.

    La session est celle de la requête : c'est l'appelant qui décide de sa
    portée, on se contente de valider la transaction.
    """
    stats = traiter(_lignes(io.BytesIO(contenu)), session, remplacer)
    session.commit()
    return stats


def importer_fichier(chemin: str, remplacer: bool, traiter: Traitement) -> dict:
    """Import depuis un fichier sur disque — chemin du script en ligne de commande.

    Ouvre sa **propre** session : appelé hors requête, il n'y en a aucune à
    reprendre.
    """
    path = Path(chemin)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {chemin}")

    rows = _lignes(str(path))
    with contexte.nouvelle_session() as session:
        stats = traiter(rows, session, remplacer)
        session.commit()
    return stats


def importeurs(traiter: Traitement) -> tuple[Callable[..., dict], Callable[..., dict]]:
    """Les deux points d'entrée d'un import — `(depuis_bytes, depuis_fichier)` (#1564).

    Chacun des trois modules d'import redéfinissait ces deux fonctions, à la
    docstring près : seul le `traiter` passé à `importer_bytes` / `importer_fichier`
    changeait. Le module n'écrit plus que ce traitement, et nomme ses deux
    importeurs en une ligne, juste après lui.
    """

    def depuis_bytes(contenu: bytes, session: Session, remplacer: bool = False) -> dict:
        """Import depuis des octets en mémoire (téléversement HTTP)."""
        return importer_bytes(contenu, session, remplacer, traiter)

    def depuis_fichier(chemin: str, remplacer: bool = False) -> dict:
        """Importe depuis un xlsx (script en ligne de commande).

        Rend un dict aux clés ``importes``, ``ignores``, ``doublons``, ``erreurs``.
        """
        return importer_fichier(chemin, remplacer, traiter)

    return depuis_bytes, depuis_fichier


def purger_staging(session: Session, modele, statuts) -> int:
    """Vide le staging avant un réimport « Remplacer » — et rend ce qu'on efface.

    🔴 Ce geste était recopié **trois fois** (lots, télécommandes, vigiks), et les
    trois copies ne purgeaient **pas la même chose** sans qu'un seul commentaire
    ne dise si la divergence était voulue (#824) :

    ==============  ==========================  ====================================
    Import          Prédicat d'origine          Ce qui disparaissait
    ==============  ==========================  ====================================
    télécommandes   ``statut == en_attente``    le non-traité
    vigiks          ``statut == en_attente``    le non-traité
    **lots**        ``statut != resolu``        le non-traité **et le mis de côté**
    ==============  ==========================  ====================================

    La troisième ligne est un défaut. ``ignore`` veut dire *« l'admin a choisi
    d'écarter cette ligne »* : réimporter le même fichier avec « Remplacer » la
    **ressuscitait**, sans rien dire — la forme exacte du seed des périmètres qui
    annulait les suppressions de l'administration (13/08/2026). Une décision
    d'administration n'est pas une donnée d'import, et ne se réécrit pas depuis
    un classeur.

    ⚠️ Le paramètre nomme ce qu'on **efface**, jamais ce qu'on garde. Un statut
    ajouté à l'énumération est alors préservé par défaut : l'oubli va vers la
    conservation, pas vers la perte. C'est le seul sens dans lequel un oubli est
    rattrapable.

    Chaque appelant déclare ses statuts **avec son motif** — la divergence qui
    reste après #824 est celle des lots, qui purgent aussi les rapprochements à
    demi faits, et elle est écrite là où elle se décide.
    """
    condamnes = session.exec(select(modele).where(modele.statut.in_(list(statuts)))).all()
    for ligne in condamnes:
        session.delete(ligne)
    #  `flush` AVANT les insertions : sans lui, SQLAlchemy peut ordonner les
    #  suppressions après elles et effacer ce qu'on vient d'écrire.
    session.flush()
    return len(condamnes)


#  ── Le vocabulaire de la colonne « TYPE » d'un classeur de lots ──────────────
#
#  🔴 Ces trois tables et les deux convertisseurs qui les lisent étaient écrits
#  DEUX fois (#829) : au niveau module dans `routers/lots.py`, et **dans un corps
#  de fonction** dans `utils/auto_match_service.py`. La seconde copie existait
#  parce que le `_norm` du même fichier faisait autre chose que celui de
#  `lots.py` — il avait fallu réécrire la bonne version sous le nom `_norm2`
#  pour l'avoir sous la main.
#
#  Un nom qui ment produit une copie, pas une erreur. C'est pourquoi le
#  normaliseur de comparaison de noms s'appelle désormais `_cle_de_nom`.
#
#  ⚠️ Ce vocabulaire vit ICI et non dans un routeur : il décrit ce qu'un
#  CLASSEUR contient, comme `normaliser` juste au-dessus. Un routeur qui le
#  porte le rend invisible à tout autre lecteur du même classeur — ce qui est
#  exactement ce qui s'est produit.

#: Les préfixes de la colonne TYPE qui désignent un emplacement, pas un logement.
TYPE_PARKING = {"PS"}
TYPE_CAVE = {"CA"}

#: Les mentions d'étage du classeur, en entiers. Les sous-sols sont négatifs.
ETAGE_PAR_MENTION: dict[str, int] = {
    "RDC": 0,
    "1ER": 1,
    "1SS": -1,
    "2EME": 2,
    "2SS": -2,
    "3EME": 3,
    "3SS": -3,
    "4EME": 4,
    "5EME": 5,
}

_MENTION_ETAGE = re.compile(r"^(?P<n>\d{1,2})(?P<genre>EME|SS)$")

#: Les valeurs de TYPE qui ne qualifient PAS un appartement — « AP » est le cas
#: général, « DIV » et « LC » des mentions administratives sans type de logement.
_TYPE_SANS_QUALIFICATION = ("AP", "DIV", "LC", "")


def type_de_lot(type_raw: Optional[str]):
    """La colonne TYPE d'un classeur → `(TypeLot, type d'appartement | None)`.

    L'import est différé : `app.models.core` importe la base, et ce module est
    chargé par des scripts en ligne de commande qui n'en ont pas besoin.
    """
    from app.models.core import TypeLot

    t = normaliser(type_raw)
    if t in TYPE_PARKING:
        return TypeLot.parking, None
    if t in TYPE_CAVE:
        return TypeLot.cave, None
    return TypeLot.appartement, (t if t not in _TYPE_SANS_QUALIFICATION else None)


def etage_de_lot(etage_raw: Optional[str]) -> Optional[int]:
    """La colonne ÉTAGE d'un classeur → un entier, ou `None` si illisible.

    ⚠️ Une mention inconnue rend `None` et **n'échoue pas** : un classeur qui
    invente une mention doit importer le lot sans étage, pas bloquer la ligne.
    """
    mention = normaliser(etage_raw)
    if mention in ETAGE_PAR_MENTION:
        return ETAGE_PAR_MENTION[mention]
    #  Au-delà du cinquième, la même écriture (« 8EME », « 4SS ») : ce que l'export écrit
    #  (`mention_d_etage`) doit se relire.
    lu = _MENTION_ETAGE.match(mention)
    return int(lu["n"]) * (-1 if lu["genre"] == "SS" else 1) if lu else None


def mention_d_etage(etage: Optional[int]) -> Optional[str]:
    """Un étage → la mention que `etage_de_lot` relit : « RDC », « 1ER », « 3EME », « 2SS » (#4030)."""
    if etage is None:
        return None
    if etage == 0:
        return "RDC"
    if etage < 0:
        return f"{-etage}SS"
    return "1ER" if etage == 1 else f"{etage}EME"


def mention_de_type(lot, type_raw: Optional[str] = None) -> str:
    """Un lot → la mention TYPE que `type_de_lot` relit (#4030).

    `type_raw`, la mention d'origine, est gardée tant qu'elle dit encore ce qu'est le lot :
    « DIV » et « AP » se relisent pareil, et seul le fichier du syndic les distingue.
    """
    from app.utils.designation_lot import nature_du_lot
    from app.utils.valeurs import valeur

    if type_raw and type_de_lot(type_raw) == (lot.type, lot.type_appartement):
        return type_raw
    genre = str(valeur(lot.type))
    if genre == "parking":
        return "PS"
    if genre == "cave":
        return "CA"
    if lot.type_appartement:
        return lot.type_appartement
    return {"commerce": "LC", "divers": "DIV"}.get(str(valeur(nature_du_lot(lot)) or ""), "AP")
