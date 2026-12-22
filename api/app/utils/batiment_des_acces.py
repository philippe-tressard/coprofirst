"""Le BÂTIMENT d'un badge (Vigik, télécommande) — pour ranger le parc par bâtiment.

## Pourquoi ce module (22/12/2026, #3903)

L'export du parc se range par bâtiment, puis par nom de famille, sur demande :

> « effectuer aussi un tri par bâtiment et par nom de famille »

Or un badge n'a pas de bâtiment. Il a un lot, parfois, et des porteurs. Et la question
n'a pas de réponse directe pour la moitié du parc : une télécommande ouvre le parking,
dont les places n'ont **aucun** bâtiment (`Lot.batiment_id` nul, `lots_imports`). Lire
le seul lot du badge aurait rangé toutes les télécommandes dans « sans bâtiment ».

La colonne « Accès » ne convient pas davantage : elle liste ce que le badge OUVRE, et un
même Vigik peut ouvrir les quatre bâtiments.

## La règle — le bâtiment où HABITE le badge, du plus sûr au plus large

| Ce qui est connu | Le bâtiment retenu |
|---|---|
| le lot du badge est dans un bâtiment (un logement) | celui-là — c'est une décision prise |
| sinon, ses porteurs ont un compte | celui de leurs lots, ou de leur rattachement |
| sinon, le fichier des lots nomme le copropriétaire du lot | celui de ses autres lots |
| rien de cela (en stock, prestataire) | aucun : rangé après tous les autres |

Plusieurs bâtiments possibles (un copropriétaire de deux logements) : le premier dans
l'ordre naturel des numéros. Un choix stable, que l'export rend VISIBLE dans sa colonne
« Bâtiment » — un tri sur une clé qu'on ne voit pas paraîtrait arbitraire.

⚠️ Cela ne décide de rien : ni d'un droit, ni d'une porte. Les bâtiments qui comptent
pour la visibilité sont dans `utils/mes_batiments`, et ce qu'un badge ouvre dans son
périmètre. Ici, seulement un rangement.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional

from sqlmodel import Session, select

from app.models.copropriete import Batiment, Lot
from app.models.core import UserLot, Utilisateur
from app.utils.lot_des_imports import lots_du_nom, nom_du_fichier_par_lot
from app.utils.porteurs_acces import porteurs_par_acces
from app.utils.recuperer import precharger
from app.utils.tri_naturel import cle_naturelle


def rang_batiment(batiment: Optional[Batiment]) -> tuple:
    """La clé de tri d'un bâtiment : « 2 » avant « 10 », et sans bâtiment, après tous."""
    if batiment is None:
        return (1, (), 0)
    return (0, cle_naturelle(batiment.numero), batiment.id)


def batiments_des_acces(session: Session, objets: Iterable) -> dict[int, Optional[Batiment]]:
    """`{id de l'objet: son bâtiment, ou None}` — la règle du module, lue pour TOUTE la liste.

    Un nombre constant de requêtes, quel que soit le nombre de badges (#1838).
    """
    objets = list(objets)
    batiments = {b.id: b for b in session.exec(select(Batiment)).all()}
    batiment_du_lot = {lot.id: lot.batiment_id for lot in session.exec(select(Lot)).all()}
    lots_de: dict[int, set[int]] = defaultdict(set)
    for lien in session.exec(select(UserLot).where(UserLot.actif == True)).all():  # noqa: E712
        lots_de[lien.user_id].add(lien.lot_id)

    par_objet = porteurs_par_acces(session, objets)
    comptes = {
        u.id: u for u in precharger(session, Utilisateur, set().union(set(), *par_objet.values()))
    }
    fichier = nom_du_fichier_par_lot(session)
    lots_du_copro = None  # lu au premier porteur sans compte seulement

    def premier(ids: Iterable[Optional[int]]) -> Optional[Batiment]:
        connus = [batiments[i] for i in ids if i in batiments]
        return min(connus, key=rang_batiment, default=None)

    sortie: dict[int, Optional[Batiment]] = {}
    for o in objets:
        retenu = premier([batiment_du_lot.get(o.lot_id)]) if o.lot_id else None
        if retenu is None and par_objet[o.id]:
            ids: set[Optional[int]] = set()
            for uid in par_objet[o.id]:
                ids |= {batiment_du_lot.get(lot_id) for lot_id in lots_de.get(uid, ())}
                if uid in comptes:
                    ids.add(comptes[uid].batiment_id)
            retenu = premier(ids)
        if retenu is None and o.lot_id in fichier:
            if lots_du_copro is None:
                lots_du_copro = lots_du_nom(session)
            retenu = premier(batiment_du_lot.get(i) for i in lots_du_copro(fichier[o.lot_id]))
        sortie[o.id] = retenu
    return sortie


__all__ = ["batiments_des_acces", "rang_batiment"]
