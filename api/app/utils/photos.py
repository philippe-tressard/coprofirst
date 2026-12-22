"""Photos stockées en tableau JSON — lecture et filtrage, une seule fois.

Trois routeurs désérialisaient le même champ chacun de leur côté (flux, calendrier,
uploads), et le modèle porte déjà trois noms pour la même notion (`photos_urls`,
`photos_json`, `images_json`). On ne peut pas renommer les colonnes sans migration
de données, mais rien n'oblige à dupliquer la logique par-dessus.
"""

import json
from typing import Optional

from app.utils.fichiers import est_image


def parse_photos(raw: Optional[str]) -> list[str]:
    """Tableau JSON stocké → liste d'URLs.

    Ne lève jamais : une valeur illisible en base ne doit pas faire échouer
    l'affichage de l'élément qui la porte. Le pire cas est une galerie vide.
    """
    if not raw:
        return []
    try:
        val = json.loads(raw) if isinstance(raw, str) else raw
        return [str(u) for u in val] if isinstance(val, list) else []
    except Exception:  # noqa: BLE001 — ne lève jamais : une galerie vide au pire
        return []


#: 🔴 Les dossiers où vivent les photos et les pièces jointes d'un objet (#2157).
#:
#: `photos_internes` gardait toute adresse « des nôtres » — `prive/` (les
#: documents de la copropriété, servis par un endpoint qui juge `document_visible`),
#: `annonces-hall/`, `logo/`, `avatars/` compris. Une clé glissée dans les pièces
#: jointes d'une affaire partait alors en copie par courriel, contournant Caddy et
#: la règle de lecture. `tickets`, `publications` et `evenements` sont les dossiers
#: des pièces jointes d'avant `/fichier` : les affaires anciennes les citent encore.
DOSSIERS_DES_PIECES_JOINTES = frozenset(
    {"fichiers", "annonces", "residence", "tickets", "publications", "evenements"}
)

#: Les colonnes qui CITENT un fichier par son adresse (tableau JSON d'URLs).
#: `photos_json` (petites annonces) n'y était pas : `cles_citees` ne voyait pas leurs
#: photos, et la règle de lecture d'un fichier non plus (#2154).
COLONNES_DE_FICHIERS = ("photos_urls", "fichiers_urls", "images_json", "photos_json")


def _dans_les_pieces_jointes(cle: str | None) -> bool:
    return bool(cle) and cle.split("/", 1)[0] in DOSSIERS_DES_PIECES_JOINTES


#: Les colonnes qui citent UN fichier : par son adresse (`photo_url` — le compte, la
#: copropriété, un compteur), ou par sa clé (`fichier_cle`, `pdf_cle`, #1816). Hors de
#: `COLONNES_DE_FICHIERS`, qui dit aussi qui peut LIRE le fichier
#: (`visibility/fichiers`) ; ici, seulement qu'il est encore cité (#3832).
COLONNES_D_UNE_ADRESSE = ("photo_url",)
COLONNES_D_UNE_CLE = ("fichier_cle", "pdf_cle")


def citations(session) -> tuple[set[str], int]:
    """Les clés de fichier que la base cite encore, toutes tables confondues — et le
    nombre de valeurs ILLISIBLES : non vides, elles parlent de `/uploads/` sans qu'on
    en lise une clé. Un appelant qui efface sur la foi de cette lecture s'arrête dès
    qu'il y en a une : ce qu'elle cite, on ne le sait pas.

    Lues sur chaque colonne de `COLONNES_DE_FICHIERS`, `COLONNES_D_UNE_ADRESSE` et
    `COLONNES_D_UNE_CLE` des tables déclarées : une table neuve qui joint des fichiers
    sous l'un de ces noms est couverte d'elle-même.
    """
    from sqlalchemy import select
    from sqlmodel import SQLModel

    from app.utils.stockage import PREFIXE_URL, cle_de_url, cle_valide, CleInvalide

    cles: set[str] = set()
    illisibles = 0
    for table in SQLModel.metadata.tables.values():
        for nom in (*COLONNES_DE_FICHIERS, *COLONNES_D_UNE_ADRESSE, *COLONNES_D_UNE_CLE):
            if nom not in table.c:
                continue
            for (valeur,) in session.execute(select(table.c[nom]).where(table.c[nom].isnot(None))):
                if nom in COLONNES_D_UNE_CLE:
                    try:
                        lues = {cle_valide(valeur)} if valeur else set()
                    except CleInvalide:
                        lues = set()
                else:
                    urls = parse_photos(valeur) if nom in COLONNES_DE_FICHIERS else [valeur]
                    lues = {c for u in urls if (c := cle_de_url(u))}
                if not lues and valeur and (nom in COLONNES_D_UNE_CLE or PREFIXE_URL in valeur):
                    illisibles += 1
                cles |= lues
    return cles, illisibles


def cles_citees(session) -> set[str]:
    """Les clés de fichier que la base cite encore, toutes tables confondues (`citations`)."""
    return citations(session)[0]


def photos_internes(urls: list[str]) -> list[str]:
    """Ne conserve que les URLs produites par notre propre endpoint d'upload.

    Sans ce filtre, une requête de modification pourrait injecter une URL
    arbitraire, servie ensuite dans un `<img src>` : au premier affichage, chaque
    résident révélerait son adresse IP à un tiers, avec un contenu hors de notre
    contrôle. Les champs de photos exposés en écriture ne servent qu'à RETIRER des
    images déjà téléversées — tout le reste est écarté sans discussion.
    """
    #  La règle d'une adresse « des nôtres » vit dans `stockage.cle_de_url` (#1748).
    from app.utils.stockage import cle_de_url

    return [str(u) for u in urls if _dans_les_pieces_jointes(cle_de_url(str(u)))]


def premiere_photo(raw: Optional[str]) -> Optional[str]:
    """Première photo de la galerie, ou None.

    Certains canaux ne portent QU'UNE image : le message WhatsApp, l'affiche de
    hall, l'en-tête d'un PDF. Avant l'unification du 10/08/2026, la publication
    portait pour cela une colonne `image_url` distincte — une seconde notion pour
    la même chose, que `Ticket` et `Evenement` n'avaient pas. Elle est devenue une
    galerie comme les autres ; « l'image du canal mono-image » se lit ici, une
    fois, et non dans chacun des six appelants.
    """
    urls = parse_photos(raw)
    return urls[0] if urls else None


def premiere_image(urls: Optional[list[str]]) -> Optional[str]:
    """Première IMAGE interne d'une liste d'URLs mêlant photos et documents, ou None.

    Une Suite ne connaît qu'une liste `fichiers_urls` : les photos y sont mêlées
    aux PDF, et le canal mono-image (WhatsApp) ne prend qu'une image. Les
    documents joints ne partent pas — d'où le filtre sur le type.
    """
    return next((u for u in photos_internes(urls or []) if est_image(u)), None)


def photos_json(urls: Optional[list]) -> str:
    """Liste reçue d'un client → colonne texte, filtrée. Contrepartie de `parse_photos`.

    Toujours passer par ici pour ÉCRIRE : le filtre `photos_internes` n'est pas
    une précaution de confort, c'est ce qui empêche une requête forgée de faire
    servir une URL étrangère dans un `<img src>` chez chaque résident. Écrite deux
    fois dans le même routeur, elle aurait fini par n'être filtrée qu'une fois.
    """
    return json.dumps(photos_internes([str(u) for u in (urls or [])]), ensure_ascii=False)
