"""Rattacher une ligne d'import à son badge — écrit une fois (#1194).

## Ce qui a changé le 23/09/2026

Résoudre une ligne **exigeait un compte** propriétaire (422 sinon), puis
attribuait le badge à des personnes, une par une, dans `user_vigik` /
`user_telecommande`. Deux conséquences mesurées : la majorité des lignes ne
pouvaient pas se résoudre, et un conjoint inscrit plus tard ne voyait rien.

La ligne se résout désormais **par son lot** : c'est lui qui est obligatoire,
et les porteurs s'en déduisent à la lecture (`utils/porteurs_acces`). Aucune
attribution n'est plus écrite.

## 🔴 Ce que ce module remplace

La création de l'objet était écrite **deux fois** : `socle_imports.resoudre`
(l'écran) et `_auto_match_acces` (l'inscription d'un résident). Une troisième
aurait suivi avec le rattachement en masse.

## Un code, un objet

Le code d'un badge est unique (migration 0213). Les fichiers du syndic, eux,
répètent des codes — 16 fois pour les télécommandes. Une seconde ligne qui porte
un code déjà connu se rattache donc à l'objet existant au lieu d'en créer un.
"""

from __future__ import annotations

from collections.abc import Collection

from app.utils import horloge

from fastapi import HTTPException
from sqlmodel import Session, or_, select

from app.models.core import StatutAcces, StatutImport, Utilisateur
from app.utils.acces_passation import garde_sa_main, suivre_la_main
from app.utils.acces_possession import chez_le_locataire, possesseur
from app.utils.bailleur_du_lot import etranger_au_lot
from app.utils.lots_rattaches import a_quitte_le_lot, est_au_lot, loue_le_lot
from app.utils.noms import nom_affiche
from app.utils.recuperer import ou_rien
from app.utils.ventes import sorti_par_une_vente


def exiger_code_libre(session: Session, type_acces, code: str, sauf_id: int | None = None) -> None:
    """Refuse un code déjà porté par un AUTRE badge — 400, et non l'erreur d'intégrité.

    Trois gestes créent ou renomment un badge à la main : le parc du conseil
    syndical (création, correction) et la déclaration par un résident. Le code
    était vérifié « pour cette personne », jamais pour tout le parc : deux objets
    pouvaient porter le même numéro gravé.
    """
    modele = type_acces.modele
    autre = session.exec(select(modele).where(modele.code == code)).first()
    if autre is not None and autre.id != sauf_id:
        raise HTTPException(400, f"{type_acces.libelle} {code} déjà enregistré")


def codes_places(session: Session, modele) -> set[str]:
    """Les codes que le parc a déjà placés : sur un lot, ou chez un prestataire (#4030).

    Le parc fait foi (`lot_des_imports`) : une ligne de classeur n'a plus rien à lui
    apprendre. Réimporter un export l'aurait remise « en attente » dès que le nom du
    copropriétaire a changé, et « Rattacher » aurait repris le badge à son locataire. Un
    badge en réserve n'est pas placé : le classeur peut encore lui donner un lot.
    """
    return set(
        session.exec(
            select(modele.code).where(
                or_(modele.lot_id.is_not(None), modele.prestataire_id.is_not(None))
            )
        ).all()
    )


def en_stock(imp) -> bool:
    """Une ligne « STOCK » : un badge de réserve, pas encore affecté (23/09/2026).

    Le fichier du syndic écrit « STOCK » à la place du propriétaire. Le badge
    existe, dans un tiroir : il entre au parc SANS lot, et le conseil syndical
    l'affecte le jour où il le remet.
    """
    from app.utils.rapprochement_noms import _cle_de_nom

    return _cle_de_nom(imp.nom_proprietaire) == "stock"


def peut_se_rattacher(type_acces, imp) -> bool:
    """Une ligne se rattache si elle a un code et un lot — ou si elle est en stock."""
    return (
        imp.statut in (StatutImport.en_attente, StatutImport.proprietaire_lie)
        and (bool(imp.lot_id) or en_stock(imp))
        and bool(getattr(imp, type_acces.colonne_code_import))
    )


def detenteur_actuel(
    session: Session, imp, en_main: int | None = None, *, choisis: Collection[str] = ()
) -> int | None:
    """Qui détient le badge de cette ligne aujourd'hui — la seule porte pour l'écrire d'après elle.

    `possesseur` ne connaît que le fichier ; ce qu'il dit ne vaut plus pour :

    - celui qu'une vente a sorti du lot depuis (#4129) : `en_main`, qui a le badge de ce lot hors
      locataire, le garde ;
    - un propriétaire étranger à un lot qui a ses copropriétaires inscrits (#4169, #4176).

    `choisis` : les champs que le conseil vient de remplir. Son choix d'un locataire vaut même sur
    un lot vendu, celui d'un propriétaire même s'il n'est pas encore rattaché.
    """
    detenteur = possesseur(imp)
    if not detenteur or not imp.lot_id:
        return detenteur
    choisi = ("user_locataire_id" if imp.chez_locataire else "user_proprietaire_id") in choisis
    #  Revenu par un bail, son lien d'avant reste éteint.
    if imp.chez_locataire and (choisi or est_au_lot(session, detenteur, imp.lot_id)):
        return detenteur
    if sorti_par_une_vente(session, detenteur, imp.lot_id):
        return en_main if en_main != detenteur else None
    if not (imp.chez_locataire or choisi) and etranger_au_lot(session, detenteur, imp.lot_id):
        return None
    return detenteur


def locataire_parti(session: Session, imp) -> str | None:
    """Le nom du locataire à qui la ligne donne le badge, s'il a quitté le lot depuis."""
    if not (imp.chez_locataire and a_quitte_le_lot(session, imp.user_locataire_id, imp.lot_id)):
        return None
    compte = ou_rien(session, Utilisateur, imp.user_locataire_id)
    return nom_affiche(compte.prenom, compte.nom) if compte else None


def _sans_le_parti(session: Session, imp, objet) -> None:
    """Le badge n'est plus chez le locataire que la ligne nomme : elle dit alors où il est. Remis
    depuis à un autre, connu ou non, il y reste ; sinon il revient au propriétaire."""
    chez_lui = objet.user_id == imp.user_locataire_id
    imp.chez_locataire = False
    proprietaire = detenteur_actuel(session, imp)
    en_place = objet.lot_id == imp.lot_id and objet.chez_locataire
    if not chez_lui and (en_place or proprietaire is None):
        imp.chez_locataire = bool(objet.chez_locataire)
    else:
        objet.user_id = proprietaire
    imp.user_locataire_id = objet.user_id if imp.chez_locataire else None


def _a_defaut(session: Session, imp, objet) -> int | None:
    """La ligne ne donne le badge à personne qui soit du lot : à qui, alors ?

    Au vendeur qu'elle nomme encore, s'il est resté locataire. Sinon, celui qui l'avait le garde,
    s'il peut l'avoir là où elle le met : un propriétaire n'est pas « le locataire », ni l'inverse,
    et celui d'un autre lot ne devient pas porteur de celui-ci."""
    if not imp.chez_locataire and loue_le_lot(session, imp.user_proprietaire_id, imp.lot_id):
        return imp.user_proprietaire_id
    if not objet.user_id or bool(objet.chez_locataire) != bool(imp.chez_locataire):
        return None
    if imp.chez_locataire or objet.lot_id == imp.lot_id:
        return objet.user_id
    if est_au_lot(session, objet.user_id, imp.lot_id):
        return objet.user_id
    return None if etranger_au_lot(session, objet.user_id, imp.lot_id) else objet.user_id


def rattacher(type_acces, imp, session: Session, acteur_id: int | None = None):
    """Pose le badge de cette ligne sur son lot, et rend l'objet. Sans `commit`."""
    if imp.statut == StatutImport.resolu:
        raise HTTPException(400, "Import déjà résolu")
    if imp.statut == StatutImport.ignore:
        raise HTTPException(400, "Cet import est ignoré")
    code = getattr(imp, type_acces.colonne_code_import)
    if not code:
        raise HTTPException(422, f"Cet import n'a pas de référence ({type_acces.libelle})")
    if not imp.lot_id and not en_stock(imp):
        raise HTTPException(422, "Choisissez le lot avant de rattacher")

    modele = type_acces.modele
    objet = session.exec(select(modele).where(modele.code == code)).first()
    if objet is None:
        objet = modele(code=code, statut=StatutAcces.actif)
    if garde_sa_main(session, objet, imp):
        aligner_sur_le_badge(imp, objet)
    elif locataire_parti(session, imp):
        _sans_le_parti(session, imp, objet)
    else:
        objet.user_id = detenteur_actuel(session, imp) or _a_defaut(session, imp, objet)
    en_main, locataire = objet.user_id, objet.user_id if imp.chez_locataire else None
    if suivre_la_main(session, type_acces.cle, objet, imp, locataire, acteur_id):
        en_main = detenteur_actuel(session, imp)  # jamais l'ancien locataire, ni son bailleur
    objet.user_id = en_main
    objet.lot_id = imp.lot_id
    objet.chez_locataire = chez_le_locataire(imp)
    #  🔴 Ce que le badge OUVRE, déduit de son lot comme partout ailleurs : le
    #  rattachement ne le posait pas, et la colonne « Accès » restait vide sur
    #  tout le parc importé (signalé le 23/09/2026). Une valeur déjà posée ne
    #  se remplace pas.
    from app.utils.acces_choix import completer_objet
    from app.utils.acces_gestes import _acces_json

    if objet.perimetre_cible is None:
        objet.perimetre_cible = _acces_json(
            session,
            type_acces,
            None,
            objet.lot_id,
            objet.user_id,
            objet.statut,
            objet.exception_cs,
        )
    #  Une valeur déjà posée reçoit ses portillons, si le badge est actif (17/12/2026).
    completer_objet(session, type_acces, objet)
    session.add(objet)
    session.flush()

    imp.statut = StatutImport.resolu
    setattr(imp, type_acces.colonne_import, objet.id)
    imp.resolu_le = horloge.maintenant()
    session.add(imp)
    return objet


def lue_sur_le_badge(objet) -> dict:
    """Ce qu'une ligne résolue dit de son badge : où il est aujourd'hui, pas ce que disait le
    fichier. Remis depuis à un locataire, le refus d'avant ne vaut plus."""
    ou = {"lot_id": objet.lot_id, "chez_locataire": bool(objet.chez_locataire)}
    if objet.chez_locataire:
        ou |= {"user_locataire_id": objet.user_id, "refuse_par_locataire": False}
    return ou


def aligner_sur_le_badge(ligne, objet) -> None:
    """La ligne reprend ce que dit son badge. Sans `commit`."""
    for champ, valeur in lue_sur_le_badge(objet).items():
        if champ in type(ligne).model_fields:
            setattr(ligne, champ, valeur)


def synchroniser_import(session: Session, type_acces, objet) -> None:
    """Le PARC corrige, l'IMPORT suit — demandé le 23/09/2026.

    « Est-ce que cette vue enrichie peut compléter les imports, notamment quand
    une modification manuelle est faite ? » Le sens inverse existait déjà : une
    ligne corrigée à l'import redescend sur son badge (`socle_imports.patch`).
    Celui-ci manquait — un badge saisi ou corrigé au parc laissait sa ligne du
    fichier « en attente », et « Rattacher » l'aurait proposée une seconde fois.

    - la ligne qui porte le CODE du badge s'y rattache, sur son lot ;
    - une ligne rattachée à ce badge sous un AUTRE code (le code a été corrigé
      au parc) est libérée : elle ne désigne plus cet objet.

    Une ligne ignorée le reste : c'est une décision prise. Sans `commit`.
    """
    modele = type_acces.modele_import
    lien = getattr(modele, type_acces.colonne_import)
    for ligne in session.exec(select(modele).where(lien == objet.id)).all():
        if getattr(ligne, type_acces.colonne_code_import) != objet.code:
            setattr(ligne, type_acces.colonne_import, None)
            ligne.statut = (
                StatutImport.proprietaire_lie
                if ligne.user_proprietaire_id
                else StatutImport.en_attente
            )
            ligne.resolu_le = None
            session.add(ligne)
    for ligne in session.exec(
        select(modele).where(
            type_acces.champ_code_import == objet.code,
            modele.statut != StatutImport.ignore,
        )
    ).all():
        setattr(ligne, type_acces.colonne_import, objet.id)
        aligner_sur_le_badge(ligne, objet)
        if ligne.statut != StatutImport.resolu:
            ligne.statut = StatutImport.resolu
            ligne.resolu_le = horloge.maintenant()
        session.add(ligne)


def changer_de_main(session: Session, type_acces, objet, user_id: int | None, acteur) -> None:
    """Le badge passe en main de `user_id` (vide : de personne), et sa ligne d'import suit.
    Le geste d'une personne, daté et signé. Sans `commit`."""
    from app.utils.acces_gestes import noter_modifie

    objet.user_id = user_id
    noter_modifie(objet, acteur)
    session.add(objet)
    synchroniser_import(session, type_acces, objet)


def _le_stock_a_bouge(session: Session) -> None:
    """Une ligne « STOCK » entre en réserve, ou un badge en réserve trouve son lot (#4370)."""
    from app.utils.demandes_acces.stock import apres_mouvement  # il lit ce module

    apres_mouvement(session)


def rattacher_les_reconnues(type_acces, session: Session, acteur_id: int | None = None) -> dict:
    """Le rattachement en masse : toutes les lignes dont le lot est connu."""
    modele = type_acces.modele_import
    lignes = session.exec(
        select(modele).where(
            modele.statut.in_([StatutImport.en_attente, StatutImport.proprietaire_lie])
        )
    ).all()
    rattachees, partis = 0, []
    for imp in lignes:
        if peut_se_rattacher(type_acces, imp):
            partis.append(locataire_parti(session, imp))
            rattacher(type_acces, imp, session, acteur_id)
            rattachees += 1
    _le_stock_a_bouge(session)
    session.commit()
    return {
        "rattachees": rattachees,
        "restantes": len(lignes) - rattachees,
        "deja_partis": sorted({nom for nom in partis if nom}),
    }


def reprendre_resolues_sans_lot(type_acces, session: Session) -> int:
    """Rend au rapprochement les lignes « résolues » SANS lot (#1338). Sans `commit`.

    Résolues sous l'ancien modèle (par personne, avant #1194), elles échappaient
    à tout ce qui cherche un lot — le rapprochement ne lit que les lignes en
    attente. Signalé le 26/09/2026 sur « FAURE » : dix télécommandes, deux
    parkings connus du fichier des lots, aucune rattachée.

    - leur badge a un lot au parc → la ligne le RECOPIE, et reste résolue ;
    - il est en réserve → rien : la rendre redonnerait le badge à l'ancien lot (#4370) ;
    - il n'a pas de lot → elle repasse à rattacher : la règle du nom propose son lot,
      et « Rattacher » reste le geste de l'administration. Le lien au badge est
      gardé, et le rattachement réemploie ce badge (par son code) au lieu d'en
      créer un second.

    Rend le nombre de lignes rendues au rapprochement.
    """
    from app.utils.demandes_acces.stock import est_en_stock  # il lit ce module

    modele = type_acces.modele_import
    lignes = session.exec(
        select(modele).where(
            modele.statut == StatutImport.resolu,
            modele.lot_id == None,  # noqa: E711
        )
    ).all()
    reprises = 0
    for ligne in lignes:
        objet_id = getattr(ligne, type_acces.colonne_import)
        objet = session.get(type_acces.modele, objet_id) if objet_id else None
        if objet is not None and objet.lot_id:
            ligne.lot_id = objet.lot_id
        elif not (en_stock(ligne) or (objet is not None and est_en_stock(objet))):
            ligne.statut = (
                StatutImport.proprietaire_lie
                if ligne.user_proprietaire_id
                else StatutImport.en_attente
            )
            reprises += 1
        session.add(ligne)
    return reprises


__all__ = [
    "aligner_sur_le_badge",
    "lue_sur_le_badge",
    "locataire_parti",
    "changer_de_main",
    "codes_places",
    "detenteur_actuel",
    "en_stock",
    "exiger_code_libre",
    "peut_se_rattacher",
    "rattacher",
    "rattacher_les_reconnues",
    "reprendre_resolues_sans_lot",
    "synchroniser_import",
]
