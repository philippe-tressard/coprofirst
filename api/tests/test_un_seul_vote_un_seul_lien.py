"""Un lien par compte et par lot, un vote par personne — tenus par la base (#4368).

Le code seul le vérifiait, par une lecture avant d'écrire : deux envois simultanés lisaient tous
deux « rien », et écrivaient tous deux. Un vote en double comptait deux fois au résultat.
"""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.models.communaute import Idee, OptionSondage, Sondage, VoteIdee, VoteSondage
from app.models.core import RoleUtilisateur, UserLot, Utilisateur
from app.models.copropriete import TypeLot
from app.routers.idees import voter as voter_idee
from app.routers.sondages.participation import DEJA_VOTE, VoteBody
from app.routers.sondages.participation import voter as voter_sondage
from tests.aides_badges import lot_seme
from tests.aides_base import compte
from tests.aides_concurrence import au_moment_de_valider
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`


@pytest.fixture()
def base(moteur):
    """Un résident, un sondage et ses deux options, une idée, un lot : leurs identifiants."""
    with Session(moteur) as s:
        resident = compte(s, prefixe="resident", roles_json=RoleUtilisateur.propriétaire.value)
        sondage, idee = Sondage(question="Peindre le hall ?"), Idee(titre="T", description="D")
        s.add_all([sondage, idee])
        s.flush()
        options = [OptionSondage(sondage_id=sondage.id, libelle=x) for x in ("Oui", "Non")]
        s.add_all(options)
        s.commit()
        lot = lot_seme(s, "12", TypeLot.appartement)
        return {
            "user": resident.id,
            "sondage": sondage.id,
            "options": [o.id for o in options],
            "idee": idee.id,
            "lot": lot.id,
        }


def _vote(base, user_id, rang=0) -> VoteSondage:
    return VoteSondage(sondage_id=base["sondage"], option_id=base["options"][rang], user_id=user_id)


@pytest.mark.parametrize(
    "ligne",
    [
        lambda b, _rang: UserLot(user_id=b["user"], lot_id=b["lot"]),
        #  Une autre option ne fait pas un autre vote.
        lambda b, rang: _vote(b, b["user"], rang),
        lambda b, _rang: VoteIdee(idee_id=b["idee"], user_id=b["user"]),
    ],
    ids=["user_lot", "vote_sondage", "vote_idee"],
)
def test_la_base_refuse_le_double(moteur, base, ligne):
    with Session(moteur) as s:
        s.add(ligne(base, 0))
        s.commit()
        s.add(ligne(base, 1))
        with pytest.raises(IntegrityError):
            s.commit()


def test_les_votes_des_comptes_supprimes_coexistent(moteur, base):
    """La suppression d'un compte garde son vote, sans auteur : plusieurs sont possibles."""
    with Session(moteur) as s:
        s.add_all([_vote(base, None), _vote(base, None)])
        s.add_all([VoteIdee(idee_id=base["idee"], user_id=None) for _ in range(2)])
        s.commit()
        assert len(s.exec(select(VoteSondage)).all()) == len(s.exec(select(VoteIdee)).all()) == 2


def _voter_au_sondage(moteur, base, rang, session=None):
    """Le vote tel que la route le joue ; rend son message, ou le refus."""
    with session or Session(moteur) as s:
        try:
            return voter_sondage(
                base["sondage"],
                VoteBody(option_id=base["options"][rang]),
                BackgroundTasks(),
                s,
                s.get(Utilisateur, base["user"]),
            )["message"]
        except HTTPException as refus:
            return refus.status_code, refus.detail


def _voter_pour_l_idee(moteur, base, _rang, session=None):
    with session or Session(moteur) as s:
        return voter_idee(base["idee"], s, s.get(Utilisateur, base["user"]))["message"]


@pytest.mark.parametrize(
    ("voter", "modele", "second"),
    [
        #  Le refus de celui qui a déjà voté, comme s'il était arrivé après.
        (_voter_au_sondage, VoteSondage, (400, DEJA_VOTE)),
        #  Un double appui sur « Voter » : le vote est là, rien n'a échoué.
        (_voter_pour_l_idee, VoteIdee, "Vote enregistré"),
    ],
    ids=["sondage", "idee"],
)
def test_deux_votes_simultanes_n_en_font_qu_un(moteur, base, monkeypatch, voter, modele, second):
    rendu = []
    with ThreadPoolExecutor(max_workers=1) as fil, Session(moteur) as s:
        au_moment_de_valider(monkeypatch, s, fil, lambda: rendu.append(voter(moteur, base, 1)))
        assert voter(moteur, base, 0, session=s) == "Vote enregistré"
    assert rendu == [second]
    with Session(moteur) as s:
        assert len(s.exec(select(modele)).all()) == 1
