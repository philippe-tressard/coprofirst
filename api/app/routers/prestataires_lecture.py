"""La LECTURE d'un prestataire et d'un contrat — ce qui s'en déduit compris.

Sortie de `routers/prestataires.py` le 04/11/2026 (#2507), qui touchait les 500
lignes : les champs servis à l'app iOS (note moyenne, prochaine visite, échéance,
fréquence, équipement effectif) s'ajoutaient à la lecture, pas aux routes. La
liste, les archives (`prestataires_archivage`), la création, la correction et la
synthèse d'un prestataire passent toutes par ici : un champ déduit ne garde pas sa
valeur par défaut sur l'une d'elles (#1687, classe de #1563).
"""

from __future__ import annotations

import json

from sqlalchemy import func
from sqlmodel import Session, select

from app.models.core import ContratEntretien, Prestataire, Utilisateur
from app.routers.prestataires_schemas import (
    ContratLie,
    ContratRead,
    PrestataireContactLu,
    PrestataireRead,
)
from app.utils.archivage import est_archivable
from app.utils.carnet_entretien import type_equipement_resolu
from app.utils.echeance_contrat import poser_echeance
from app.utils.frequence_contrat import frequence_libelle
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.lecture import lire_objet
from app.utils.notes_prestataires import SANS_AVIS, notes_des_prestataires
from app.utils.recuperer import ou_rien, precharger
from app.utils.remplacement_contrat import contrats_lies
from app.utils.selection_documents import nb_documents_par_contrat
from app.utils.echeance_contrat import resiliation_effective


def lire_prestataires(session: Session, prests: list[Prestataire]) -> list[PrestataireRead]:
    """Les fiches, leur note et leur prochaine visite lues en une fois pour la liste."""
    ids = [p.id for p in prests]
    notes = notes_des_prestataires(session, ids)
    #  La prochaine visite d'un prestataire : la plus proche de ses contrats EN COURS
    #  (les archivés ne prévoient plus rien) — ce que la carte montrait, calculé
    #  dans l'écran sur la liste des contrats chargée (`nextVisitForPrest`).
    visites: dict[int, object] = {}
    if ids:
        for c in session.exec(
            select(ContratEntretien).where(ContratEntretien.prestataire_id.in_(ids))  # type: ignore[union-attr]
        ).all():
            if (
                c.prochaine_visite
                and not est_archivable("contrat", c)
                and not resiliation_effective(c)
            ):
                courante = visites.get(c.prestataire_id)
                if courante is None or c.prochaine_visite < courante:
                    visites[c.prestataire_id] = c.prochaine_visite
    lus = []
    for p in prests:
        data = PrestataireRead.model_validate(p)
        #  Calculé par la règle déclarée, jamais relu de `actif` par l'écran (#1538).
        data.archivee = est_archivable("prestataire", p)
        #  🔴 Validés, jamais affectés bruts (#3789) : une affectation sur un schéma déjà
        #  construit ne revalide rien, et des dictionnaires servis sans leur `nom_affiche`
        #  calculé faisaient échouer le décodage de l'app iOS, qui l'exige — les trois
        #  onglets de Prestataires restaient vides ; le site perdait le nom du contact.
        if p.contacts_json:
            try:
                data.contacts = [
                    PrestataireContactLu.model_validate(c) for c in json.loads(p.contacts_json)
                ]
            except Exception:  # noqa: BLE001 — un JSON abîmé en base ne casse pas la lecture
                data.contacts = []
        data.note_moyenne, data.nb_notations = notes.get(p.id, SANS_AVIS)
        data.prochaine_visite = visites.get(p.id)
        lus.append(data)
    return lus


def lire_prestataire(session: Session, p: Prestataire) -> PrestataireRead:
    """Une fiche, par le même chemin que la liste."""
    return lire_prestataires(session, [p])[0]


def lister_prestataires(session: Session, archivees: bool) -> list[PrestataireRead]:
    """Les fiches courantes, ou celles des Archives (`GET /prestataires/archives`).

    Par ordre ALPHABÉTIQUE (#1145) : on cherche une entreprise par son nom, et
    l'ordre d'insertion n'aidait personne. Sans tenir compte de la casse.
    📦 Le partage courants / Archives suit la règle déclarée (#1538), comme les
    affiches de hall : la décision vit dans `REGLES`, pas dans un `WHERE`.
    """
    prests = session.exec(select(Prestataire).order_by(func.lower(Prestataire.nom))).all()
    return lire_prestataires(
        session, [p for p in prests if est_archivable("prestataire", p) == archivees]
    )


def lister_contrats(
    session: Session, archivees: bool, *, lecteur: Utilisateur, langue: str = LANGUE_PAR_DEFAUT
) -> list[ContratRead]:
    """Les contrats courants, ou ceux des Archives (`GET …/contrats/archives`), lus par
    `lecteur` (le ✨ se juge sur les documents qu'il lit)."""
    contrats = [
        c
        for c in session.exec(select(ContratEntretien)).all()
        if est_archivable("contrat", c) == archivees
    ]
    return lire_contrats(session, contrats, lecteur=lecteur, langue=langue)


def lire_contrats(
    session: Session,
    contrats: list[ContratEntretien],
    *,
    lecteur: Utilisateur,
    langue: str = LANGUE_PAR_DEFAUT,
) -> list[ContratRead]:
    """La lecture d'un contrat, ce qui s'en DÉDUIT compris : échéance, archivage, ✨.

    La liste et la synthèse d'un prestataire passent par elle : la synthèse les
    relisait par `ContratRead.model_validate` seul, et `date_fin`, `reconduit`,
    `echu`… y gardaient leur valeur par défaut (#1687, classe de #1563).
    """
    #  Le ✨ par la règle du geste (`utils/synthese_disponibilite`), pour tous les
    #  contrats d'un coup et pour CE lecteur.
    from app.utils.synthese_disponibilite import syntheses_disponibles

    proposables = syntheses_disponibles(session, contrats, lecteur)
    #  Les prestataires des contrats, chargés d'une requête : l'équipement effectif
    #  lit leur spécialité (#1838). La liste est GARDÉE tant que les lectures durent.
    #  Les contrats à l'autre bout d'un remplacement, lus pour toute la liste, avec le
    #  prestataire de chacun (`utils/remplacement_contrat`).
    remplacants, remplaces = contrats_lies(session, contrats)
    voisins = [*remplacants.values(), *(a for anciens in remplaces.values() for a in anciens)]
    prestataires = precharger(
        session, Prestataire, [c.prestataire_id for c in [*contrats, *voisins]]
    )
    noms = {p.id: p.nom for p in prestataires}
    #  Les documents que `lecteur` lit, comptés pour toute la liste en une requête (#3483).
    nb_documents = nb_documents_par_contrat(session, lecteur, [c.id for c in contrats])

    def lie(c: ContratEntretien) -> ContratLie:
        return lire_objet(
            ContratLie, c, prestataire_nom=noms.get(c.prestataire_id, f"#{c.prestataire_id}")
        )

    lus = []
    for c in contrats:
        lu = poser_echeance(ContratRead.model_validate(c), c)
        lu.archivee = est_archivable("contrat", c)
        lu.synthese_disponible = c.id in proposables
        lu.frequence_libelle = frequence_libelle(c.frequence_type, c.frequence_valeur, langue)
        prest = ou_rien(session, Prestataire, c.prestataire_id)
        lu.equipement_effectif = type_equipement_resolu(c, prest.specialite if prest else None)
        lu.remplace_par = lie(remplacants[c.id]) if c.id in remplacants else None
        lu.remplace = [lie(a) for a in remplaces.get(c.id, [])]
        lu.nb_documents = nb_documents.get(c.id)
        lus.append(lu)
    del prestataires
    return lus


def lire_contrat(
    session: Session, c: ContratEntretien, *, lecteur: Utilisateur, langue: str = LANGUE_PAR_DEFAUT
) -> ContratRead:
    """Un contrat, par le même chemin que la liste."""
    return lire_contrats(session, [c], lecteur=lecteur, langue=langue)[0]


__all__ = [
    "lire_contrat",
    "lire_contrats",
    "lire_prestataire",
    "lire_prestataires",
    "lister_contrats",
    "lister_prestataires",
]
