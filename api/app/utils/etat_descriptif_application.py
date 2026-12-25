"""L'état descriptif, de la table de passage au patrimoine (#2213).

Les règles de lecture et de contrôle sont PURES et vivent dans `utils/etat_descriptif` ;
ce module-ci les branche sur la base : poser un fichier dans la table de passage,
confronter ses lignes à l'application, puis — tous contrôles passés — écrire la
désignation de chaque lot, ses tantièmes, et re-dériver ses périmètres.

## Les règles de résolution (spec `lots-et-perimetres.md` §8)

- une **place** ou une **cave** est située dans le bâtiment que le fichier nomme (ou
  dans aucun) et desservie par la circulation qu'il nomme — **plus jamais** par le
  bâtiment de son propriétaire, comme le faisait la liste du syndic ;
- une circulation vide ou « / » : accès direct ;
- un **logement** garde son bâtiment (un écart est un constat bloquant, jamais une
  correction silencieuse), et sa circulation est son bâtiment ;
- un double emplacement reste **un** lot ;
- rejouer le même fichier ne crée rien en double : il met à jour les numérateurs et
  dit ce qui a changé.
"""

from __future__ import annotations

import json
from sqlmodel import Session, delete, select

from app.models.charges import CleDeCharges, QuotePartLot
from app.models.copropriete import Batiment, Lot, NatureLot
from app.models.etat_descriptif import ImportEtatDescriptif, LigneEtatDescriptif
from app.utils import horloge
from app.utils.constats import applicable
from app.utils.designation_lot import nature_du_lot
from app.utils.etat_descriptif import (
    Cle,
    Lecture,
    Ligne,
    LotConnu,
    code_de_cle,
    controler,
    lire,
    numero_de_lot,
)
from app.utils.etat_descriptif_mentions import designation_de, lettre_de, nature_de, niveau_de
from app.utils.import_xlsx import normaliser
from app.utils.lecture import lire_objet
from app.utils.perimetres import perimetre_du_batiment
from app.utils.perimetres.lots import rederiver


#: Les issues d'une lecture du règlement par l'assistant (#2218), notées dans
#: l'en-tête de l'import qu'elle remplit.
LECTURE_EN_COURS = "en_cours"
LECTURE_TERMINEE = "terminee"
LECTURE_ECHEC = "echec"


class EtatDescriptifRefuse(Exception):
    """L'application est refusée : un contrôle bloque, ou rien n'est en attente."""


def en_attente(session: Session) -> ImportEtatDescriptif | None:
    """Le dernier fichier téléversé — appliqué ou non."""
    return session.exec(
        select(ImportEtatDescriptif).order_by(ImportEtatDescriptif.id.desc())
    ).first()


def dernier_applique(session: Session) -> ImportEtatDescriptif | None:
    """Le dernier fichier APPLIQUÉ au patrimoine, `None` si aucun ne l'a été."""
    return session.exec(
        select(ImportEtatDescriptif)
        .where(ImportEtatDescriptif.applique_le.is_not(None))  # type: ignore[union-attr]
        .order_by(ImportEtatDescriptif.applique_le.desc())  # type: ignore[union-attr]
    ).first()


def _ouvrir(session: Session, en_tete: dict) -> ImportEtatDescriptif:
    """Remplace ce qui attend par un import neuf (le dernier appliqué reste en trace)."""
    for ancien in session.exec(
        select(ImportEtatDescriptif).where(ImportEtatDescriptif.applique_le.is_(None))  # type: ignore[union-attr]
    ).all():
        session.exec(delete(LigneEtatDescriptif).where(LigneEtatDescriptif.import_id == ancien.id))
        session.delete(ancien)
    imp = ImportEtatDescriptif(entete_json=json.dumps(en_tete, ensure_ascii=False))
    session.add(imp)
    session.flush()
    return imp


def ecrire(
    session: Session,
    imp: ImportEtatDescriptif,
    rows: list,
    descriptions: dict[str, str] | None = None,
    **issue,
) -> None:
    """Lit les lignes d'un tableau et les range sous `imp` — fichier ou lecture de l'IA.

    `issue` s'ajoute à ce que la lecture dit d'elle-même (la lecture de l'IA y
    note son issue) : les deux chemins remplissent la MÊME table de passage, et
    passent donc par les mêmes contrôles avant « Appliquer ».
    """
    lecture = lire(rows, descriptions)
    imp.entete_json = json.dumps(
        {
            "cles": [c.model_dump() for c in lecture.cles],
            "avec_circulation": lecture.avec_circulation,
            "erreurs": lecture.erreurs,
            **issue,
        },
        ensure_ascii=False,
    )
    session.add(imp)
    for ligne in lecture.lignes:
        session.add(
            LigneEtatDescriptif(
                import_id=imp.id,
                quotes_json=json.dumps(ligne.quotes),
                **ligne.model_dump(exclude={"quotes"}),
            )
        )
    session.flush()


def poser(
    session: Session, rows: list, descriptions: dict[str, str] | None = None
) -> ImportEtatDescriptif:
    """Remplace le fichier en attente par celui-ci (et ce que finance chaque clé, #2251)."""
    imp = _ouvrir(session, {})
    ecrire(session, imp, rows, descriptions)
    return imp


def ouvrir_lecture_ia(session: Session) -> ImportEtatDescriptif:
    """Un import vide, « lecture en cours » : l'IA le remplira en tâche de fond (#2218)."""
    return _ouvrir(session, {"lecture_ia": LECTURE_EN_COURS})


def noter_echec(session: Session, imp: ImportEtatDescriptif, erreur: str) -> None:
    """La lecture de l'IA a échoué : l'import le dit, sans ligne ni constat de fichier."""
    imp.entete_json = json.dumps(
        {"lecture_ia": LECTURE_ECHEC, "erreur_ia": erreur}, ensure_ascii=False
    )
    session.add(imp)
    session.flush()


def entete(imp: ImportEtatDescriptif) -> dict:
    """Ce que l'en-tête de l'import dit — clés, circulation, et l'issue d'une lecture."""
    return json.loads(imp.entete_json or "{}")


def relire(session: Session, imp: ImportEtatDescriptif) -> Lecture:
    """La lecture telle que la table de passage la garde."""
    lu_entete = entete(imp)
    lignes = session.exec(
        select(LigneEtatDescriptif)
        .where(LigneEtatDescriptif.import_id == imp.id)
        .order_by(LigneEtatDescriptif.rang)
    ).all()
    cles = [Cle(**c) for c in lu_entete.get("cles", [])]
    erreurs = list(lu_entete.get("erreurs", []))
    #  Un fichier rangé quand deux colonnes partageaient un code (« Escalier A » et
    #  « Escalier A' », 25/10/2026) : ses tantièmes se sont écrasés au rangement, il
    #  ne se répare pas — il se réimporte. Ses clés reprennent le code d'aujourd'hui,
    #  qui ne se répète plus : l'écran se rend, et dit quoi faire.
    if any(cle.code != code_de_cle(cle.libelle) for cle in cles):
        cles = [cle.model_copy(update={"code": code_de_cle(cle.libelle)}) for cle in cles]
        erreurs.append("Fichier rangé par une version précédente : importez-le de nouveau.")
    return Lecture(
        cles=cles,
        lignes=[lire_objet(Ligne, lu, quotes=json.loads(lu.quotes_json or "{}")) for lu in lignes],
        avec_circulation=bool(lu_entete.get("avec_circulation", True)),
        erreurs=erreurs,
    )


def lettres_connues(session: Session) -> dict[str, int]:
    """Lettre RCP normalisée → `batiment.id`, pour les bâtiments qui en ont une."""
    return {
        normaliser(b.lettre_rcp): b.id
        for b in session.exec(select(Batiment)).all()
        if b.lettre_rcp and normaliser(b.lettre_rcp)
    }


def _contexte(session: Session):
    lots = session.exec(select(Lot)).all()
    lettres = lettres_connues(session)
    avec_noeud = {b.id for b in session.exec(select(Batiment)).all() if perimetre_du_batiment(b.id)}
    connus = [LotConnu(numero_de_lot(lu.numero), lu.batiment_id, nature_du_lot(lu)) for lu in lots]
    return lots, lettres, avec_noeud, connus


def constats(session: Session, imp: ImportEtatDescriptif):
    lecture = relire(session, imp)
    _, lettres, avec_noeud, connus = _contexte(session)
    return lecture, controler(lecture, connus, lettres, avec_noeud)


def appliquer(session: Session) -> dict:
    """Écrit l'état descriptif en attente dans le patrimoine ; lève s'il est bloqué.

    L'appelant valide la transaction : tout ou rien.
    """
    imp = en_attente(session)
    if imp is None or imp.applique_le is not None:
        raise EtatDescriptifRefuse("Aucun état descriptif en attente.")
    lecture = relire(session, imp)
    lots, lettres, avec_noeud, connus = _contexte(session)
    if not applicable(controler(lecture, connus, lettres, avec_noeud)):
        raise EtatDescriptifRefuse("Un contrôle bloque l'application.")

    cles: dict[str, CleDeCharges] = {c.code: c for c in session.exec(select(CleDeCharges)).all()}
    cles_creees = 0
    for rang, cle in enumerate(lecture.cles):
        existante = cles.get(cle.code)
        if existante is None:
            existante = CleDeCharges(
                code=cle.code, libelle=cle.libelle, denominateur=cle.denominateur, ordre=rang
            )
            cles_creees += 1
        else:
            existante.libelle, existante.denominateur, existante.ordre = (
                cle.libelle,
                cle.denominateur,
                rang,
            )
        #  Une définition lue remplace la précédente ; un fichier sans feuille « Clés »
        #  n'efface pas celle qu'un import antérieur a posée (#2251).
        if cle.description:
            existante.description = cle.description
        session.add(existante)
        cles[cle.code] = existante
    session.flush()

    par_numero = {numero_de_lot(lu.numero): lu for lu in lots}
    ids_des_cles = [cles[c.code].id for c in lecture.cles]
    parts = {
        (p.lot_id, p.cle_id): p
        for p in session.exec(
            select(QuotePartLot).where(QuotePartLot.cle_id.in_(ids_des_cles))  # type: ignore[union-attr]
        ).all()
    }
    touches: list[Lot] = []
    quotes_modifiees = 0
    for ligne in lecture.lignes:
        lot = par_numero.get(ligne.lot)
        if lot is None:
            continue  # lot d'origine divisé : il reste en historique
        nature = nature_de(ligne.nature)
        lot.nature = nature
        lot.designation_reglement = designation_de(ligne.nature)
        lot.numero_usage = ligne.numero_usage
        niveau = niveau_de(ligne.niveau)
        if niveau is not None:
            lot.etage = niveau
        lettre_bat = lettre_de(ligne.batiment)
        if nature in (NatureLot.cave, NatureLot.parking):
            lot.batiment_id = lettres.get(lettre_bat) if lettre_bat else None
            if lecture.avec_circulation:
                lettre_circ = lettre_de(ligne.circulation)
                noeud = perimetre_du_batiment(lettres.get(lettre_circ)) if lettre_circ else None
                lot.circulation_perimetre_id = noeud.id if noeud else None
        else:
            noeud = perimetre_du_batiment(lot.batiment_id)
            lot.circulation_perimetre_id = noeud.id if noeud else None
        session.add(lot)
        touches.append(lot)
        for cle in lecture.cles:
            cle_id = cles[cle.code].id
            voulu = ligne.quotes.get(cle.code)
            existante = parts.get((lot.id, cle_id))
            #  Vide ou zéro : le lot ne contribue pas à cette clé, il n'a pas de part.
            if not voulu:
                if existante is not None:
                    session.delete(existante)
                    quotes_modifiees += 1
            elif existante is None:
                session.add(QuotePartLot(lot_id=lot.id, cle_id=cle_id, numerateur=voulu))
                quotes_modifiees += 1
            elif existante.numerateur != voulu:
                existante.numerateur = voulu
                session.add(existante)
                quotes_modifiees += 1
    session.flush()
    perimetres = rederiver(session, touches)
    imp.applique_le = horloge.maintenant()
    session.add(imp)
    return {
        "lots": len(touches),
        "cles_creees": cles_creees,
        "quotes_modifiees": quotes_modifiees,
        "perimetres_modifies": perimetres,
    }
