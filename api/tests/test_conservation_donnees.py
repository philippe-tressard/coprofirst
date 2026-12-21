"""Les durées arbitrées le 21/12/2026 sont appliquées (#3803).

Avant ce lot, aucune purge ne touchait les réponses aux relances, le nom et l'adresse
d'un versement, ni les délégations terminées : une durée sans purge est fictive
(`standards/14` §1). Chaque règle est jouée ici par le geste réel, des deux côtés de
sa limite.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlmodel import select

from app.models.courriel import RelanceCourriel, ReponseRelance, VersementCourriel
from app.models.delegations import Delegation, StatutDelegation
from app.utils import conservation_donnees as conservation
from app.utils.versement_transfert import valider
from tests.aides_affaire import _compte, _creer, session  # noqa: F401

MAINTENANT = datetime(2026, 12, 21, 12, 0)
AUJOURD_HUI = date(2026, 12, 21)


def _purger(session):
    comptes = conservation.purger(session, MAINTENANT, AUJOURD_HUI)
    session.commit()
    session.expire_all()
    return comptes


def test_les_reponses_aux_relances_partent_avec_la_relance_a_trois_ans(session):
    limite = MAINTENANT - timedelta(days=conservation.CONSERVATION_RELANCES_JOURS)
    for jeton, cree in (
        ("vieille", limite - timedelta(days=1)),
        ("recente", limite + timedelta(days=1)),
    ):
        r = RelanceCourriel(jeton=jeton, cree_le=cree)
        session.add(r)
        session.flush()
        session.add(ReponseRelance(relance_id=r.id, expediteur="syndic@example.com", contenu="Vu."))
    session.commit()

    assert _purger(session)["relances"] == 2
    assert {r.jeton for r in session.exec(select(RelanceCourriel))} == {"recente"}
    assert len(session.exec(select(ReponseRelance)).all()) == 1


def _versement(session, ticket_id, auteur_id, **champs) -> VersementCourriel:
    v = VersementCourriel(
        ticket_id=ticket_id,
        transfere_par_id=auteur_id,
        premier_nom="Camille Exemple",
        premier_adresse="camille@example.com",
        **champs,
    )
    session.add(v)
    session.commit()
    return v


def test_le_versement_perd_son_auteur_a_la_validation_ou_a_quatre_vingt_dix_jours(session):
    conseil = _compte(session)
    affaire = _creer(session, conseil, categorie="panne")
    limite = MAINTENANT - timedelta(days=conservation.CONSERVATION_VERSEMENTS_JOURS)
    ancien = _versement(session, affaire.id, conseil.id, cree_le=limite - timedelta(days=1))
    recent = _versement(session, affaire.id, conseil.id, cree_le=limite + timedelta(days=1))
    valide = _versement(session, affaire.id, conseil.id, cree_le=limite + timedelta(days=1))

    #  Le geste : valider vide le nom et l'adresse tout de suite.
    valider(session, valide, conseil)
    session.commit()
    assert (valide.premier_nom, valide.premier_adresse) == (None, None)

    _purger(session)
    lus = {
        v.id: (v.premier_nom, v.premier_adresse) for v in session.exec(select(VersementCourriel))
    }
    assert lus[ancien.id] == (None, None)
    assert lus[recent.id] == ("Camille Exemple", "camille@example.com")
    assert len(lus) == 3, "la ligne reste : elle permet encore d'annuler le versement"


def _delegation(session, **champs) -> int:
    d = Delegation(
        mandant_id=_compte(session).id,
        aidant_id=_compte(session).id,
        motif="Hospitalisation",
        **champs,
    )
    session.add(d)
    session.commit()
    return d.id


def test_la_delegation_finie_perd_son_motif_puis_part_a_un_an(session):
    un_an = timedelta(days=conservation.CONSERVATION_DELEGATIONS_JOURS)
    revoquee_vieille = _delegation(
        session, statut=StatutDelegation.revoquee, revoque_le=MAINTENANT - un_an - timedelta(days=1)
    )
    revoquee_recente = _delegation(
        session, statut=StatutDelegation.revoquee, revoque_le=MAINTENANT - timedelta(days=30)
    )
    echue_vieille = _delegation(
        session, statut=StatutDelegation.active, date_fin=AUJOURD_HUI - un_an - timedelta(days=1)
    )
    echue_hier = _delegation(
        session, statut=StatutDelegation.active, date_fin=AUJOURD_HUI - timedelta(days=1)
    )
    en_cours = _delegation(session, statut=StatutDelegation.active, date_fin=AUJOURD_HUI)
    sans_fin = _delegation(session, statut=StatutDelegation.active)

    _purger(session)
    restantes = {d.id: d.motif for d in session.exec(select(Delegation))}
    assert revoquee_vieille not in restantes and echue_vieille not in restantes
    assert restantes[revoquee_recente] == "" and restantes[echue_hier] == ""
    assert restantes[en_cours] == "Hospitalisation"
    assert restantes[sans_fin] == "Hospitalisation"


def test_une_seconde_purge_ne_trouve_plus_rien(session):
    _delegation(
        session, statut=StatutDelegation.revoquee, revoque_le=MAINTENANT - timedelta(days=3)
    )
    _purger(session)
    assert _purger(session) == {"relances": 0, "versements": 0, "delegations": 0}


def test_revoquer_efface_le_motif_tout_de_suite():
    from app.models.core import RoleUtilisateur
    from tests.aides_http import base_http, client_http

    with base_http() as moteur:
        cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        _, aidant_id = client_http(moteur, RoleUtilisateur.résident)
        mandant, mandant_id = client_http(moteur, RoleUtilisateur.résident)
        cree = cs.post(
            "/delegations",
            json={"mandant_id": mandant_id, "aidant_id": aidant_id, "motif": "Hospitalisation"},
        )
        assert cree.status_code == 201, cree.text
        assert cree.json()["motif"] == "Hospitalisation"
        revoquee = mandant.post(f"/delegations/{cree.json()['id']}/revoquer")
        assert revoquee.status_code == 200
        assert revoquee.json()["motif"] == ""
