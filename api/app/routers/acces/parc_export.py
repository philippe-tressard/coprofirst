"""L'export du parc de badges — un fichier PAR TYPE (Vigik, télécommandes), pour un tableur.

## Sorti de `parc.py` le 22/12/2026 (#3903)

`parc.py` touchait les 500 lignes, et l'export y gagnait un format, un tri et une
colonne. Ses routes restent sous le même préfixe : les URL ne bougent pas.

## Un classeur Excel, et plus un CSV (22/12/2026)

> « pour l'export des vigik ou TC, faire attention que la 1re colonne soit indiquée en
>   texte, sinon Excel en transforme certains en nombre avec exposant »

Un CSV ne porte AUCUN type de colonne : le tableur devine, et il devine mal. Le code
`719869E08` s'y lisait `7,19869E+08` — un nombre en notation scientifique —, et un code à
zéro initial perdait son zéro. Un badge dont le code est faux dans l'export ne se retrouve
plus sur l'objet physique. Aucune astuce d'écriture du CSV (`="…"`) ne vaut dans tous les
tableurs : seul un classeur dit « cette cellule est du texte », et le dit à Excel, à
Numbers et à LibreOffice. Arbitré par l'utilisateur, qui a aussi voulu la colonne
« Bâtiment ».

🔴 **Le CSV n'est pas retiré.** Sa route est au contrat des apps en circulation
(`contrat/circulation/`), qui ne perd rien tant qu'elles circulent. Elle est dépréciée,
sans appelant au site, et sert les MÊMES lignes : une seule écriture du contenu, deux
écritures du format.

## Rangé par bâtiment, puis par nom de famille

> « effectuer aussi un tri par bâtiment et par nom de famille »

Le bâtiment d'un badge se lit par `utils/batiment_des_acces` (une télécommande de parking
n'en a pas : c'est celui de son porteur) ; le nom de famille, par le rang que
`acces_admin_out` sert déjà (`porteur_rang`, NOM puis prénom) — `porteur_nom` commence par
le prénom. Le code départage. L'écran garde son ordre par code : on y cherche un numéro.
"""

from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from app.auth.deps import require_cs_or_admin
from app.contrat import REPONSE_CSV, REPONSE_FICHIER
from app.database import get_session
from app.models.core import Utilisateur
from app.routers.acces.parc import type_acces_demande
from app.routers.acces.vues import acces_admin_out
from app.utils import valeurs
from app.utils.batiment_des_acces import batiments_des_acces, rang_batiment
from app.utils.batiments import libelle_batiment
from app.utils.dates_fr import date_courte
from app.utils.en_tete_fichier import en_tete_fichier
from app.utils.export_xlsx import Feuille, classeur, nom_date, reponse_classeur, texte_inerte
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.types_acces import TypeAcces, libelle_type_acces

router = APIRouter()


#: Les colonnes d'un export, dans l'ordre.
#:
#: ⚠️ Pas de colonne « Type » : chaque fichier ne porte qu'une nature d'accès,
#: et son nom la dit. Une colonne dont toutes les lignes ont la même valeur
#: n'apprend rien et se trie pour rien.
#: « Bâtiment » (22/12/2026) : la clé du rangement, rendue visible.
COLONNES_EXPORT = ["Code", "Porteur", "Bâtiment", "Lot", "Accès", "Statut", "Créé le"]

#: La largeur de chaque colonne du classeur, en caractères — lisible à l'ouverture.
_LARGEURS = [14, 34, 14, 22, 48, 12, 12]


def lignes_du_parc(session: Session, type_acces: TypeAcces) -> list[list[str]]:
    """Les lignes d'UN type, rangées — la seule écriture du CONTENU, quel que soit le format.

    ⚠️ Les dates passent par `date_courte` : c'est la règle du dépôt, et un
    `strftime` local ici serait la trente-deuxième écriture d'un format.
    """
    objets = session.exec(select(type_acces.modele)).all()
    batiments = batiments_des_acces(session, objets)
    rangees = []
    #  🔴 La fiche seule : un `zip` décalé donnait le périmètre d'un AUTRE badge (15/09).
    for fiche in acces_admin_out(objets, session, type_acces, LANGUE_PAR_DEFAUT):
        batiment = batiments.get(fiche.id)
        ligne = [
            fiche.code,
            #  Un tableur n'a pas de pastille : la mention reste dans la cellule.
            f"{fiche.porteur_nom} (sans compte)"
            if fiche.porteur_sans_compte
            else f"{fiche.porteur_nom} (prestataire)"
            if fiche.prestataire_id
            else fiche.porteur_nom,
            libelle_batiment(batiment, LANGUE_PAR_DEFAUT),
            #  L'insécable du nom servi (#3993) tient une ligne d'écran ; dans un tableur, un
            #  filtre ou une RECHERCHEV tapés au clavier ne trouveraient plus « (lot 21) ».
            (fiche.lot_libelle or "").replace("\u00a0", " "),
            #  Le libellé SERVI à l'écran, en français comme les en-têtes (#3528) : vide
            #  pour le périmètre par défaut, que l'écran montre « — ». Recomposé ici, il
            #  écrivait « Copropriété entière » sous un accès sans périmètre (#3916).
            fiche.perimetre_libelle,
            str(valeurs.valeur(fiche.statut)),
            date_courte(fiche.cree_le),
        ]
        rangees.append(((rang_batiment(batiment), fiche.porteur_rang, fiche.code), ligne))
    return [ligne for _, ligne in sorted(rangees, key=lambda r: r[0])]


def csv_du_parc(session: Session, type_acces: TypeAcces) -> str:
    """Le CSV d'UN type — conservé pour le contrat des apps en circulation.

    ⚠️ **Séparateur `;` et BOM UTF-8** : Excel en configuration française lit la
    virgule comme un séparateur décimal, et sans BOM « Bâtiment » s'affiche
    « BÃ¢timent ».
    """
    tampon = io.StringIO()
    graveur = csv.writer(tampon, delimiter=";", lineterminator="\r\n")
    graveur.writerow(COLONNES_EXPORT)
    graveur.writerows(
        [texte_inerte(c) for c in ligne] for ligne in lignes_du_parc(session, type_acces)
    )
    #  ⚠️ `\ufeff` en tête : c'est le BOM, une donnée du fichier produit — le dépôt
    #  refuse les BOM dans ses SOURCES, ce qui est une autre question.
    return "\ufeff" + tampon.getvalue()


def xlsx_du_parc(session: Session, type_acces: TypeAcces) -> bytes:
    """Le classeur d'UN type : chaque cellule en TEXTE, le code compris, et aucune formule
    (`utils/export_xlsx`)."""
    return classeur(
        Feuille(
            titre=libelle_type_acces(type_acces.cle, LANGUE_PAR_DEFAUT),
            en_tetes=COLONNES_EXPORT,
            lignes=lignes_du_parc(session, type_acces),
            largeurs=_LARGEURS,
        )
    )


@router.get(
    "/admin/{type_cle}/export.xlsx", response_class=StreamingResponse, responses=REPONSE_FICHIER
)
def exporter_parc(
    _: Utilisateur = Depends(require_cs_or_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """Le parc d'UN type, en classeur Excel — une ligne par accès, rangées par bâtiment
    puis par nom de famille.

    🔒 **Une seule écriture du format.** La route est paramétrée par le descripteur :
    un troisième type d'accès aura son export sans qu'on touche ici. Deux fonctions
    `exporter_vigiks` / `exporter_telecommandes` auraient divergé à la première colonne.
    """
    #  Le nom porte le type : c'est ce qui remplace la colonne « Type ».
    return reponse_classeur(xlsx_du_parc(session, type_acces), nom_date(type_acces.cle))


@router.get(
    "/admin/{type_cle}/export.csv",
    response_class=StreamingResponse,
    responses=REPONSE_CSV,
    deprecated=True,
)
def exporter_parc_csv(
    _: Utilisateur = Depends(require_cs_or_admin),
    type_acces: TypeAcces = Depends(type_acces_demande),
    session: Session = Depends(get_session),
):
    """Le même parc, en CSV — gardé pour le contrat des apps en circulation, dépréciée."""
    return StreamingResponse(
        iter([csv_du_parc(session, type_acces)]),
        media_type="text/csv; charset=utf-8",
        headers=en_tete_fichier(nom_date(type_acces.cle, "csv")),
    )
