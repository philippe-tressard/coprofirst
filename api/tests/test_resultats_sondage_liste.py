"""La liste des sondages sert les barres de la carte, sous la règle de la fiche (#3829).

La carte de Communauté › Sondages trace une barre par réponse (maquette A, retenue le
21/12/2026). Ses décomptes viennent de `GET /sondages`, et ils ne doivent partir que là
où la fiche les servirait : `resultats_sondage_visibles` (#397). Une case « Afficher
les résultats avant la clôture » décochée, que la fiche respecterait et que la liste
ignorerait, rouvrirait par la liste le défaut que #397 a fermé sur la fiche.

Ce fichier passe par les deux routes : la liste et la fiche servent la même part,
calculée une fois (`votes_communaute.resultats_par_sondage`).
"""

from datetime import timedelta

from sqlmodel import Session

from app.models.communaute import OptionSondage, Sondage, VoteSondage
from app.routers.sondages.crud import get_sondage, list_sondages
from app.utils import horloge
from tests.aides_base import compte
from tests.aides_sondage import base  # noqa: F401


def _sondage(session: Session, question: str, votes: tuple[int, ...], **kw) -> Sondage:
    """Un sondage à trois réponses ; `votes` donne le nombre de votants de chacune."""
    auteur = compte(session, prefixe=f"auteur-{question}", roles_json="conseil_syndical")
    s = Sondage(question=question, auteur_id=auteur.id, **kw)
    session.add(s)
    session.flush()
    for ordre, (libelle, n) in enumerate(zip(("Favorable", "Défavorable", "Sans avis"), votes)):
        option = OptionSondage(sondage_id=s.id, libelle=libelle, ordre=ordre)
        session.add(option)
        session.flush()
        for i in range(n):
            votant = compte(session, prefixe=f"votant-{question}-{ordre}-{i}")
            session.add(VoteSondage(sondage_id=s.id, option_id=option.id, user_id=votant.id))
    session.commit()
    return s


def _ligne(session: Session, s: Sondage):
    lecteur = compte(session, prefixe=f"lecteur-{s.id}", roles_json="conseil_syndical")
    return {d.id: d for d in list_sondages(session=session, user=lecteur)}[s.id], lecteur


def test_la_liste_sert_les_parts_d_un_sondage_ouvert(base):
    s = _sondage(base, "ouvert", (2, 1, 1))
    ligne, _ = _ligne(base, s)
    assert ligne.cloture is False
    assert [(r.libelle, r.nb_votes, r.part) for r in ligne.resultats] == [
        ("Favorable", 2, 50),
        ("Défavorable", 1, 25),
        ("Sans avis", 1, 25),
    ]


def test_une_reponse_sans_vote_garde_sa_barre_a_zero(base):
    s = _sondage(base, "sans-vote", (3, 0, 1))
    ligne, _ = _ligne(base, s)
    assert [r.part for r in ligne.resultats] == [75, 0, 25]


def test_case_decochee_la_liste_ne_sert_rien_tant_que_le_sondage_est_ouvert(base):
    s = _sondage(base, "masque", (2, 1, 1), resultats_publics=False)
    ligne, _ = _ligne(base, s)
    assert ligne.resultats is None, (
        "la case « Afficher les résultats avant la clôture » est décochée : la liste "
        "ne doit pas servir ce que la fiche retient (#397)"
    )


def test_case_decochee_la_liste_sert_les_resultats_une_fois_clos(base):
    s = _sondage(
        base,
        "masque-clos",
        (1, 1, 2),
        resultats_publics=False,
        cloture_le=horloge.maintenant() - timedelta(hours=1),
    )
    ligne, _ = _ligne(base, s)
    assert ligne.cloture is True
    assert [r.part for r in ligne.resultats] == [25, 25, 50]


def test_la_liste_et_la_fiche_servent_la_meme_part(base):
    s = _sondage(base, "accord", (1, 1, 1))
    ligne, lecteur = _ligne(base, s)
    fiche = get_sondage(s.id, session=base, user=lecteur)
    assert [(o["id"], o["nb_votes"], o["part"]) for o in fiche["options"]] == [
        (r.id, r.nb_votes, r.part) for r in ligne.resultats
    ]
