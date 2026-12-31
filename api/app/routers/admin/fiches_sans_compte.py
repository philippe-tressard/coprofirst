"""La fiche d'une personne SANS compte (#3972) : ce que ses baux et le fichier des lots en
disent, assemblé comme la fiche d'un compte (`fiches_assemblage`) dont elle partage les
lectures. Qui est cette personne se lit dans `utils/annuaire_sans_compte`."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from sqlmodel import Session, select

from app.models.bailleur import LocationBail, StatutBail
from app.models.core import RoleUtilisateur, Utilisateur
from app.routers.admin.fiches_assemblage import lots_de_la_personne
from app.routers.admin.fiches_lecture import Nommeur, Verifications, acces_fiche, baux_fiche
from app.routers.admin.fiches_schemas import FicheSansCompte, PersonneLiee
from app.utils.annuaire_sans_compte import FICHIER, Annuaire
from app.utils.comptes import condition_hors_comptes_techniques
from app.utils.lecture_lots import designations
from app.utils.libelles_fiche import libelle_lien, libelle_lien_du_fichier
from app.utils.messages_api import formuler
from app.utils.noms import cle_de_personne, nom_affiche


def _distinctes(valeurs: Iterable[str | None], cle: Callable[[str], str]) -> list[str]:
    """Chaque coordonnée une fois, telle que saisie la première fois, dans l'ordre."""
    vues: dict[str, str] = {}
    for v in valeurs:
        if v and v.strip():
            vues.setdefault(cle(v.strip()), v.strip())
    return list(vues.values())


def _comptes_du_nom(nommeur: Nommeur, cle: str) -> list[PersonneLiee]:
    """Les comptes qui portent ce nom — sans les comptes techniques pour le conseil."""
    requete = select(Utilisateur).order_by(Utilisateur.id)
    if not nommeur.par_admin:
        requete = requete.where(condition_hors_comptes_techniques())
    return [
        nommeur.compte(u.id)
        for u in nommeur.session.exec(requete).all()
        if cle_de_personne(nom_affiche(u.prenom, u.nom)) == cle
    ]


def fiche_sans_compte(
    session: Session, reference: str, lecteur: Utilisateur, langue: str
) -> FicheSansCompte | None:
    """Tout ce que l'application sait d'une personne sans compte — `None` si la référence ne
    désigne plus personne : elle s'est inscrite, son bail est terminé, le fichier a changé."""
    par_admin = lecteur.has_role(RoleUtilisateur.admin)
    mentions = Annuaire.lire(session, par_admin).personne(reference)
    if not mentions:
        return None
    cle = cle_de_personne(mentions[0].nom)
    nommeur = Nommeur(session, langue, lecteur, soi=cle)
    verifications = Verifications(session, langue)
    libelles = {
        m.lien: libelle_lien_du_fichier(langue)
        if m.source == FICHIER
        else libelle_lien(m.lien, langue)
        for m in mentions
    }
    #  Un lot une fois : propriétaire ET locataire du même lot, c'est le premier qui se dit.
    liens: dict[int, tuple] = {}
    for m in mentions:
        liens.setdefault(m.lot.id, (m.lot, m.lien, libelles[m.lien]))
    lues = designations(session, [m.lot for m in mentions], lambda _lot: True, langue)
    possedes = {m.lot.id for m in mentions if m.source == FICHIER}
    #  Ses baux de locataire, passés compris ; et ceux, en cours, des lots qu'elle possède sans
    #  bailleur inscrit. Un bail TERMINÉ sans bailleur a pu être celui du propriétaire d'avant.
    baux = [
        b
        for b in session.exec(select(LocationBail)).all()
        if (
            not b.locataire_id
            and cle_de_personne(nom_affiche(b.locataire_prenom, b.locataire_nom)) == cle
        )
        or (b.lot_id in possedes and not b.bailleur_id and b.statut != StatutBail.termine)
    ]
    en_cours = [m.bail for m in mentions if m.bail]
    return FicheSansCompte(
        reference=reference,
        nom_affiche=mentions[0].nom,
        liens_libelles=list(libelles.values()),
        sources=list(dict.fromkeys(m.source for m in mentions)),
        courriels=_distinctes((b.locataire_email for b in en_cours), str.casefold),
        telephones=_distinctes(
            (b.locataire_telephone for b in en_cours), lambda t: re.sub(r"[^0-9+]", "", t)
        ),
        comptes_du_meme_nom=_comptes_du_nom(nommeur, cle),
        avertissement=formuler(
            "Lots réunis par le nom : deux homonymes sans compte partagent cette fiche.",
            langue,
            "patrimoine",
        )
        if len(liens) > 1
        else None,
        lots=lots_de_la_personne(
            nommeur,
            list(liens.values()),
            lues,
            lambda p: p.id is None and cle_de_personne(p.nom) == cle,
        ),
        baux=baux_fiche(nommeur, baux),
        acces=acces_fiche(nommeur, verifications.objets_du_sans_compte(mentions)),
        a_verifier=verifications.du_sans_compte(
            mentions, {lot_id: d.alertes for lot_id, d in lues.items()}
        ),
    )
