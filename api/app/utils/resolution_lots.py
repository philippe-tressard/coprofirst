"""Transformer un `LotImport` rapproché en `Lot` + `UserLot` — écrit UNE fois.

## Le défaut (#829, 08/09/2026)

Ce geste était écrit **deux fois**, et les deux chemins sont atteignables depuis
l'interface :

============================  ===============================================
Admin › Imports, auto-match   ``routers/lots.py::_auto_resoudre_…_batch``
Validation d'un compte        ``auto_match_service::_auto_resoudre_…_utilisateur``
============================  ===============================================

Le bloc « trouver ou créer le lot » y était identique au caractère près. **Trois
règles, non** — et le résultat dépendait donc du bouton employé, sans que rien à
l'écran ne le dise :

1. **le locataire.** L'un sautait tout import dont un occupant était locataire ;
   l'autre le traitait, en n'excluant que le LIEN locataire. Arbitrage du
   08/09/2026 : **traiter**. Le second portait quatre lignes de commentaire
   expliquant que le blocage était devenu redondant — le premier n'avait jamais
   reçu la décision.

2. 🔴 **le garde-fou anti-pollution.** Le second revalide le nom du compte contre
   la ligne du classeur avant de poser un `UserLot`, et **supprime** un lien qui
   ne correspond plus. Le premier créait le lien à l'aveugle, depuis
   `utilisateurs_json`. Or un `UserLot` donne accès au lot, à ses badges et à ses
   documents : c'est une décision d'autorisation, et une seule des deux voies la
   vérifiait. C'est aussi ce que l'onglet **Audit des lots** existe pour nettoyer
   *après coup*.

3. **le comptage.** `skipped_no_lot` était déclaré et jamais incrémenté — un
   chiffre toujours nul, que l'écran affichait comme un constat.

⚠️ Ce module vit à part de `auto_match_service` : rapprocher des NOMS et résoudre
un IMPORT sont deux responsabilités, et la seconde faisait déjà dépasser le
premier de son plafond de modularité (884 lignes).
"""

from __future__ import annotations

import json
from app.utils import horloge

from fastapi import HTTPException
from sqlmodel import Session, select

from app.utils.etat_descriptif import numero_de_lot
from app.utils.import_xlsx import etage_de_lot, type_de_lot
from app.utils.lots_rattaches import lien_compte_lot, occupants_de
from app.utils.recuperer import ou_rien
from app.utils.vente_depuis_fichier import lecteur_des_perimees

#: Les liens qui donnent droit à une résolution automatique.
#:
#: Un `locataire` est exclu du LIEN, pas de l'import : le lot est créé, ses
#: copropriétaires liés, et le rattachement du locataire reste au workflow de
#: bail. C'est l'arbitrage du 08/09/2026 (#829).
TYPES_COPROPRIETAIRES = {"propriétaire", "bailleur", "mandataire"}


def _lien(valeur: str):
    """Le `TypeLien` d'une chaîne — `propriétaire` si elle est inconnue.

    ⚠️ Le repli est volontaire : une valeur inattendue dans `utilisateurs_json`
    ne doit pas interrompre la résolution de tout un classeur.
    """
    from app.models.core import TypeLien

    try:
        return TypeLien(valeur)
    except ValueError:
        return TypeLien.propriétaire


def emplacement(batiment_id: int | None, numero: str) -> tuple[int | None, str]:
    """Où une ligne et un lot se retrouvent : le bâtiment, et le numéro sous sa forme comparable
    — « 012 » et « 12 » sont le même lot, comme pour l'état descriptif (#4368)."""
    return batiment_id, numero_de_lot(numero)


def lot_a(index: dict, batiment_id: int | None, numero: str):
    """Le lot de cet emplacement dans `index_des_lots`, ou `None` — écrit pareil d'abord, puis
    sous sa forme comparable."""
    return index.get((batiment_id, numero)) or index.get(emplacement(batiment_id, numero))


def index_des_lots(session: Session) -> dict:
    """`{(bâtiment, numéro): lot}` — où une ligne d'import cherche le lot qu'elle nomme. Se lit
    par `lot_a`.

    ⚠️ La ligne d'une PLACE n'a pas de bâtiment, mais l'état descriptif en donne un au lot :
    la place s'y retrouve donc aussi par son seul numéro. Sans cela, réimporter un export
    créait une seconde place (#4030). Deux places du même numéro : aucune n'est devinée,
    un lien posé sur le mauvais lot donnerait accès à celui d'un autre.
    """
    from app.models.core import Lot, TypeLot

    lots = session.exec(select(Lot)).all()
    index = {(lot.batiment_id, lot.numero): lot for lot in lots}
    par_emplacement: dict[tuple, list] = {}
    for lot in lots:
        ou = {emplacement(lot.batiment_id, lot.numero)}
        if lot.type == TypeLot.parking:
            ou.add(emplacement(None, lot.numero))
        for cle in ou:
            par_emplacement.setdefault(cle, []).append(lot)
    for cle, memes in par_emplacement.items():
        if len(memes) == 1:
            index.setdefault(cle, memes[0])
    return index


class PlaceAmbigue(ValueError):
    """Plusieurs places portent le numéro de la ligne : aucune n'est devinée."""


def _place_existe(session: Session, imp) -> bool:
    """Ce numéro est-il déjà celui de places que l'index refuse de départager ?

    En créer une de plus ferait une troisième place, au nom de quelqu'un (#4086).
    """
    from app.models.core import Lot, TypeLot

    places = session.exec(select(Lot.numero).where(Lot.type == TypeLot.parking)).all()
    return numero_de_lot(imp.numero) in {numero_de_lot(numero) for numero in places}


def lot_de_import_ou_409(session: Session, imp):
    """`lot_de_import` pour le geste d'une personne : une place ambiguë lui est rendue à choisir."""
    try:
        return lot_de_import(session, imp)
    except PlaceAmbigue as exc:
        raise HTTPException(
            409, "Plusieurs places portent ce numéro : choisissez le lot d'abord"
        ) from exc


def lot_de_import(session: Session, imp, index: dict | None = None):
    """Le `Lot` de cette ligne d'import — trouvé, ou créé s'il n'existe pas.

    `index` : celui d'`index_des_lots`, lu une fois par qui traite plusieurs lignes ; un
    lot créé s'y ajoute.
    """
    from app.models.core import Lot

    lot = session.get(Lot, imp.lot_id) if imp.lot_id else None
    if lot:
        return lot
    index = index_des_lots(session) if index is None else index
    lot = lot_a(index, imp.batiment_id, imp.numero)
    if lot is None and imp.batiment_id is None and _place_existe(session, imp):
        raise PlaceAmbigue("plusieurs places portent ce numéro — à rattacher à la main")
    if lot is None:
        type_lot, type_appartement = type_de_lot(imp.type_raw)
        lot = Lot(
            batiment_id=imp.batiment_id,  # None pour un parking
            numero=imp.numero,
            type=type_lot,
            type_appartement=type_appartement,
            etage=etage_de_lot(imp.etage_raw),
        )
        session.add(lot)
        session.flush()
        index[(imp.batiment_id, imp.numero)] = lot
        index.setdefault(emplacement(imp.batiment_id, imp.numero), lot)
    return lot


def _poser_liens(session: Session, imp, lot, occupants: list[dict]) -> bool:
    """Crée les `UserLot` des occupants copropriétaires — et RETIRE les faux.

    🔴 Le garde-fou anti-pollution, que l'une des deux voies n'avait pas.
    `utilisateurs_json` est écrit par le rapprochement automatique ; une entrée
    devenue fausse — nom corrigé dans le classeur, homonyme écarté — y reste.
    Sans revalidation, elle produit un `UserLot`, c'est-à-dire l'accès d'une
    personne au lot d'une autre, à ses badges et à ses documents.

    Le nom du compte est donc confronté à la ligne du classeur, et un lien qui ne
    correspond plus est **supprimé**, pas seulement ignoré.

    Deux exigences, exprès : RETIRER demande que même le nom de famille ait disparu — le
    conjoint rattaché le reste —, POSER demande le nom et le prénom. Rend vrai si un occupant
    n'a que le nom de famille, ou un homonyme d'un autre foyer : c'est au conseil de dire si ce
    lot est le sien (`lots_du_nom`).
    """
    from app.models.core import UserLot, Utilisateur
    from app.utils.bailleur_du_lot import liberer_les_baux
    from app.utils.homonymes import a_un_homonyme
    from app.utils.nom_valide import cles_de, nom_de
    from app.utils.rapprochement_noms import (
        _matches_user,
        _split_name_candidates,
        _user_keys,
        nomme_la_personne,
    )
    from app.utils.rattachement_locataire import supprimer_lien

    a_confirmer = False
    noms_du_classeur = _split_name_candidates(imp.nom_coproprietaire or "")
    for occupant in occupants:
        uid = occupant.get("user_id")
        type_lien = occupant.get("type_lien", "propriétaire")
        if not uid or type_lien not in TYPES_COPROPRIETAIRES:
            continue
        existant = lien_compte_lot(session, uid, lot.id)
        compte = session.get(Utilisateur, uid)
        if not compte:
            continue
        if noms_du_classeur:
            cles = cles_de(compte)
            if not any(_matches_user(nom, cles) for nom in noms_du_classeur):
                #  Il porte désormais ce nom, que l'administration n'a pas confirmé : son lien reste,
                #  et la ligne attend le conseil.
                affiche = _user_keys(compte.nom, compte.prenom)
                if any(_matches_user(nom, affiche) for nom in noms_du_classeur):
                    a_confirmer = a_confirmer or bool(existant and existant.actif)
                    continue
                #  Éteint, il n'ouvre rien et garde la trace d'un départ, que l'annulation d'une
                #  vente relit (#4129).
                if existant and existant.actif:
                    supprimer_lien(session, existant)
                    liberer_les_baux(session, uid, lot.id)
                continue
            if not existant and (
                not nomme_la_personne(imp.nom_coproprietaire, *nom_de(compte))
                or a_un_homonyme(session, compte)
            ):
                a_confirmer = True
                continue
        if not existant:
            session.add(UserLot(user_id=uid, lot_id=lot.id, type_lien=_lien(type_lien), actif=True))
    return a_confirmer


def resoudre_imports(session: Session, *, pour_user=None) -> dict:
    """Résout les imports rapprochés. Rend le compte de ce qui s'est passé.

    `pour_user` restreint aux imports où **ce compte** figure comme
    copropriétaire — c'est le chemin de la validation d'un compte. Sans lui, tous
    les imports résolvables sont traités : c'est le bouton « Auto-résoudre » de
    l'administration.

    ⚠️ **Ne committe pas.** L'appelant décide de la portée de sa transaction : la
    validation d'un compte enchaîne d'autres écritures dans la même.
    """
    from app.models.core import LotImport, StatutLotImport, Utilisateur

    imports = session.exec(
        select(LotImport).where(
            LotImport.statut.in_([StatutLotImport.utilisateur_lie, StatutLotImport.lot_lie])
        )
    ).all()

    stats: dict = {"resolus": 0, "sans_occupant": 0, "hors_perimetre": 0, "erreurs": []}
    index = index_des_lots(session)
    perimee = lecteur_des_perimees(session)

    def a_la_main(imp, occupants: list[dict]) -> bool:
        """Après une vente, elle rattacherait un compte neuf qui n'est pas l'acheteur (#4129)."""
        comptes = [
            ou_rien(session, Utilisateur, o.get("user_id"))
            for o in occupants
            if o.get("type_lien", "propriétaire") in TYPES_COPROPRIETAIRES
            and not (o.get("user_id") and lien_compte_lot(session, o["user_id"], imp.lot_id))
        ]
        return not perimee(imp) and any(c and perimee(imp, c) for c in comptes)

    for imp in imports:
        occupants = occupants_de(imp)
        if not occupants:
            stats["sans_occupant"] += 1
            continue
        if pour_user is not None and not any(
            o.get("user_id") == pour_user.id
            and o.get("type_lien", "propriétaire") in TYPES_COPROPRIETAIRES
            for o in occupants
        ):
            stats["hors_perimetre"] += 1
            continue
        if a_la_main(imp, occupants):
            #  Laissée au conseil, qui la valide : rien ne dit que ce compte n'a pas vendu.
            stats["hors_perimetre"] += 1
            continue
        try:
            lot = lot_de_import(session, imp, index)
            #  Le nom d'avant une vente ne juge plus un lien : ni posé, ni retiré (#4128).
            a_confirmer = not perimee(imp) and _poser_liens(session, imp, lot, occupants)
        except Exception as exc:  # noqa: BLE001
            #  Une ligne fautive est rapportée, les autres passent : un import
            #  qui s'arrête à la première erreur oblige à recommencer autant de
            #  fois qu'il y a de fautes de frappe dans le classeur.
            stats["erreurs"].append(f"lot {imp.numero} : {exc}")
            continue
        imp.lot_id = lot.id
        if a_confirmer:
            #  Le lien des autres est posé ; la ligne reste à l'écran du conseil.
            imp.statut = StatutLotImport.lot_lie
            session.add(imp)
            session.flush()
            du_compte = pour_user is not None and lien_compte_lot(session, pour_user.id, lot.id)
            stats["resolus" if du_compte else "hors_perimetre"] += 1
            continue
        imp.statut = StatutLotImport.resolu
        imp.resolu_le = horloge.maintenant()
        session.add(imp)
        stats["resolus"] += 1
    #  Un copropriétaire vient peut-être d'être rattaché au lot d'un locataire
    #  arrivant que le conseil a saisi : il en reprend le bail (#3778).
    from app.utils.bailleur_du_lot import adopter_baux_sans_bailleur
    from app.utils.lots_delegues import eteindre
    from app.utils.vente_acheteurs import rattacher_acheteurs

    session.flush()
    #  L'acheteur d'une vente enregistrée s'est peut-être inscrit (#4129) : avant les baux,
    #  dont il devient le bailleur.
    stats["acheteurs_rattaches"] = rattacher_acheteurs(session)
    session.flush()
    eteindre(session)  # un lien retiré plus haut était peut-être celui d'une personne aidée
    stats["baux_repris"] = adopter_baux_sans_bailleur(session)
    return stats


def resoudre_pour_utilisateur(user, session: Session) -> int:
    """Le chemin de la validation d'un compte — rend le nombre d'imports résolus."""
    return resoudre_imports(session, pour_user=user)["resolus"]


def rapprocher_imports(session: Session) -> int:
    """Rapproche les imports EN ATTENTE d'un lot et de comptes — rend le compte.

    C'est l'étape qui précède `resoudre_imports` : elle ne crée **rien**, elle
    remplit `lot_id` et `utilisateurs_json`, et fait passer la ligne d'`en_attente`
    à `lot_lie` ou `utilisateur_lie`. La résolution, elle, écrit en base.

    🔴 Ce bloc était écrit **deux fois dans le même fichier** (`routers/lots.py`,
    lignes 205 et 510 avant #829), et les deux copies avaient déjà dérivé :

    * l'une écrivait ``__import__('json').dumps(…)`` — la marque d'une copie
      faite là où l'import manquait ;
    * l'affectation du statut était à **deux** branches dans l'une, à **trois**
      dans l'autre. Le repli `en_attente` est aujourd'hui inatteignable — on
      n'arrive ici qu'après avoir posé un lot ou des occupants — mais la version
      courte cessera d'être équivalente au premier ajout d'une façon de marquer
      `changed`. C'est la version à trois branches qui est retenue : elle dit ce
      qu'elle veut dire.

    ⚠️ Elle ne committe pas, pour la même raison que `resoudre_imports`.
    """
    from app.models.core import LotImport, StatutLotImport, Utilisateur
    from app.utils.homonymes import a_un_homonyme
    from app.utils.nom_valide import nom_de
    from app.utils.rapprochement_noms import nomme_la_personne

    comptes = session.exec(select(Utilisateur)).all()
    index = index_des_lots(session)

    attente = session.exec(
        select(LotImport).where(LotImport.statut == StatutLotImport.en_attente)
    ).all()

    rapproches = 0
    perimee = lecteur_des_perimees(session)
    for imp in attente:
        #  Une ligne qui a repris son lot (`reprise_import_lots`) est déjà rapprochée.
        change = bool(imp.lot_id)
        if not imp.lot_id:
            lot = lot_a(index, imp.batiment_id, imp.numero)
            if lot:
                imp.lot_id = lot.id
                change = True
        #  Les occupants ne sont cherchés que si la ligne n'en porte aucun : un
        #  rapprochement déjà fait — ou corrigé à la main — ne se réécrit pas.
        if not occupants_de(imp) and imp.nom_coproprietaire and not perimee(imp):
            trouves = [
                {"user_id": c.id, "type_lien": "propriétaire"}
                for c in comptes
                if nomme_la_personne(imp.nom_coproprietaire, *nom_de(c))
                and not perimee(imp, c)
                and not a_un_homonyme(session, c)
            ]
            if trouves:
                imp.utilisateurs_json = json.dumps(trouves, ensure_ascii=False)
                change = True
        if change:
            if imp.lot_id:
                imp.statut = StatutLotImport.lot_lie
            elif occupants_de(imp):
                imp.statut = StatutLotImport.utilisateur_lie
            else:
                imp.statut = StatutLotImport.en_attente
            session.add(imp)
            rapproches += 1
    return rapproches


__all__ = [
    "PlaceAmbigue",
    "lot_de_import_ou_409",
    "TYPES_COPROPRIETAIRES",
    "emplacement",
    "index_des_lots",
    "lot_a",
    "lot_de_import",
    "rapprocher_imports",
    "resoudre_imports",
    "resoudre_pour_utilisateur",
]
