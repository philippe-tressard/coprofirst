"""« Mail reçu de X … » ne garde pas le nom d'un compte supprimé (#4137, 26/12/2026).

`supprimer_compte` déliait l'auteur du dossier et du fil, et l'écran disait « Ancien
résident » à côté d'une ligne qui nommait encore la personne. Chaque chemin qui écrit cette
ligne est joué par la vraie relève, puis le compte supprimé par le vrai geste.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlmodel import select

from app.models.core import Ticket, TicketEvolution
from app.models.courriel import MessageVerse
from app.utils import courriel_pieces_jointes as pj
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from app.utils.courriel_meme_message import suite_jumelle
from app.utils.entete_courriel import DEBUT_DE_L_ENTETE, entetes, ligne_d_entete, reecrire
from app.utils.reponse_courriel import contenu_de_la_suite
from app.utils.suppression_compte import supprimer_compte
from tests.aides_base import compte
from tests.aides_courriel import (  # noqa: F401 — `monde` et `scene` sont des fixtures
    _AUTH_OK,
    _autre_affaire,
    _entetes_reponse,
    _evolutions,
    monde,
    scene,
)
from tests.aides_hasard import marque_unique
from tests.aides_meme_message import (  # noqa: F401 — `assistant` est une fixture
    AUTRES,
    UTILE,
    assistant,
    corps,
    cree_par,
    transferer,
)

pytestmark = pytest.mark.usefixtures("disque_jetable")

#: Le corps cite aussi le nom : ce que la personne a écrit ne change jamais.
_TEXTE = f"{AUTRES[1]} Signé Camille Roussel."
_SANS_NOM = "<p><em>Mail reçu de la part d'un ancien résident le 12 septembre 2026 à 10:20"
_ENVOI = datetime(2026, 9, 12, 8, 20)


def _camille(session, role="résident"):
    return compte(session, prefixe="camille", prenom="Camille", nom="Roussel", roles_json=role)


def _supprimer(session, personne):
    supprimer_compte(session, personne.id)
    session.commit()
    session.expire_all()


def _de(personne, nom="Camille Roussel"):
    return f"{nom} <{personne.email}>"


def _repondre(session, ticket, personne, texte=_TEXTE):
    ticket.auteur_id = personne.id
    session.add(ticket)
    session.commit()
    traiter(
        session,
        _entetes_reponse(ticket.jeton_courriel, de=_de(personne, "Cam")),
        texte,
        _ENVOI,
        authentification=_AUTH_OK,
    )
    session.commit()


# ── Chaque ligne perd le nom, et elle seule ───────────────────────────────────


def test_une_reponse_directe_perd_le_nom_de_son_auteur(monde):
    """Le nom affiché par le courriel (« Cam ») n'est pas celui du compte : la Suite signée
    suffit à dire à qui est la ligne."""
    session, ticket, *_ = monde
    camille = _camille(session)
    _repondre(session, ticket, camille)
    (suite,) = _evolutions(session, ticket)
    assert "Mail reçu de Cam le" in suite.contenu
    corps_avant = suite.contenu.partition("</p>")[2]
    _supprimer(session, camille)
    (suite,) = _evolutions(session, ticket)
    assert suite.contenu == f"{_SANS_NOM}</em></p>{corps_avant}"
    assert "Signé Camille Roussel." in suite.contenu


@pytest.mark.parametrize("nom", ["Camille Roussel", "Cam"])
@pytest.mark.parametrize("avec_assistant", [False, True])
def test_un_message_transfere_par_un_autre_perd_le_nom_de_son_auteur(
    monde, request, avec_assistant, nom
):
    """L'auteur n'est dans aucune colonne : la marque du versement le reconnaît, quel que
    soit le nom affiché. Qui a transféré reste nommé."""
    if avec_assistant:
        request.getfixturevalue("assistant")
    session, ticket, *_ = monde
    camille = _camille(session)
    texte = UTILE if avec_assistant else _TEXTE
    assert transferer(monde, corps(ticket, texte, de=_de(camille, nom))) == ACCEPTE
    _supprimer(session, camille)
    (suite,) = _evolutions(session, ticket)
    assert suite.contenu.startswith(f"{_SANS_NOM}, transféré par C S</em></p>")


def test_qui_a_transfere_perd_son_nom_et_l_auteur_garde_le_sien(monde):
    session, ticket, syndic, _cs, objet = monde
    camille = _camille(session, "conseil_syndical")
    autre = (session, ticket, syndic, camille, objet)
    assert transferer(autre, corps(ticket, _TEXTE)) == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert "Mail reçu de Ulysse Fictif" in suite.contenu
    _supprimer(session, camille)
    (suite,) = _evolutions(session, ticket)
    assert entetes(suite.contenu)[0].nom == "Ulysse Fictif"
    assert entetes(suite.contenu)[0].par == "un ancien résident"


def test_la_description_du_dossier_ouvert_par_son_message_le_perd_aussi(monde):
    session = monde[0]
    camille = _camille(session)
    affaire = cree_par(monde, _TEXTE, de=_de(camille, "Cam"))
    assert affaire.saisi_pour_user_id == camille.id
    #  Une fusion la recopie dans le fil d'un autre dossier : la même ligne suit.
    session.add(
        TicketEvolution(
            ticket_id=monde[1].id,
            type="commentaire",
            contenu=f"<p><strong>Ouverture de {affaire.numero} — X</strong></p>{affaire.description}",
            auteur_id=affaire.auteur_id,
            cree_le=affaire.cree_le,
        )
    )
    session.commit()
    _supprimer(session, camille)
    assert affaire.description.startswith(f"{_SANS_NOM}, transféré par C S</em></p>")
    (suite,) = _evolutions(session, monde[1])
    assert _SANS_NOM in suite.contenu and suite.contenu.startswith("<p><strong>Ouverture de")


def test_saisi_pour_ne_prend_pas_le_message_d_un_autre(monde):
    """Le conseiller a ouvert le dossier par SON courriel, puis l'a dit « saisi pour »."""
    session, _ticket, _syndic, cs, _objet = monde
    camille, affaire = _camille(session), _autre_affaire(session, cs)
    affaire.description = contenu_de_la_suite("Alix <a@exemple.test>", "", _ENVOI, _TEXTE)
    affaire.saisi_pour_user_id = camille.id
    session.add(affaire)
    session.commit()
    _supprimer(session, camille)
    assert "Mail reçu de Alix le" in affaire.description


def test_les_pieces_d_un_transfert_ne_nomment_pas_qui_a_transfere(monde):
    """La Suite des pièces est signée de qui a transféré sans le dire : le nom d'un
    correspondant extérieur y reste quand le compte du conseiller part."""
    session, ticket, *_ = monde
    camille = _camille(session, "conseil_syndical")
    session.add(
        TicketEvolution(
            ticket_id=ticket.id,
            type="commentaire",
            contenu=contenu_de_la_suite(
                "Ulysse Fictif <u@exemple.test>", "", _ENVOI, pj.PIECES_SEULES
            ),
            auteur_id=camille.id,
            cree_le=_ENVOI,
        )
    )
    session.commit()
    _supprimer(session, camille)
    (suite,) = _evolutions(session, ticket)
    assert "Mail reçu de Ulysse Fictif le" in suite.contenu


def test_un_homonyme_et_un_correspondant_exterieur_gardent_leur_nom(monde):
    session, ticket, *_ = monde
    camille, homonyme = _camille(session), _camille(session)
    for heure, de in (("10:20", _de(homonyme)), ("10:21", "Ulysse Fictif <u@exemple.test>")):
        assert transferer(monde, corps(ticket, f"{_TEXTE} {heure}", de=de, heure=heure)) == ACCEPTE
    avant = [s.contenu for s in _evolutions(session, ticket)]
    _supprimer(session, camille)
    assert [s.contenu for s in _evolutions(session, ticket)] == avant
    _supprimer(session, homonyme)
    assert _evolutions(session, ticket)[0].contenu.startswith(_SANS_NOM)


# ── Un message déjà versé se reconnaît toujours ───────────────────────────────


@pytest.mark.parametrize("supprime", [False, True], ids=["en-tête d'avant", "en-tête d'après"])
@pytest.mark.parametrize("avec_assistant", [False, True])
def test_le_meme_message_renvoye_n_est_pas_double(monde, request, avec_assistant, supprime):
    if avec_assistant:
        request.getfixturevalue("assistant")
    session, ticket, *_ = monde
    camille = _camille(session)
    de, texte = _de(camille), UTILE if avec_assistant else _TEXTE
    assert transferer(monde, corps(ticket, texte, de=de)) == ACCEPTE
    if supprime:
        _supprimer(session, camille)
    assert transferer(monde, corps(ticket, texte, de=de)) == IGNORE
    assert len(_evolutions(session, ticket)) == 1


@pytest.mark.parametrize("supprime", [False, True], ids=["en-tête d'avant", "en-tête d'après"])
@pytest.mark.parametrize("marque", ["", "<p><em>↪ Venue de TK-1</em></p>"], ids=["nue", "fusion"])
def test_sans_marque_l_affichage_suffit(monde, marque, supprime):
    """`suite_jumelle` seule : l'en-tête renvoyé porte le nom, celui en place ne l'a plus."""
    session, ticket, *_ = monde
    camille = _camille(session)
    _repondre(session, ticket, camille)
    (suite,) = _evolutions(session, ticket)
    suite.contenu = marque + suite.contenu
    session.add(suite)
    session.commit()
    assert not session.exec(select(MessageVerse).where(MessageVerse.ticket_id == ticket.id)).all()
    renvoye = contenu_de_la_suite("Cam <c@exemple.test>", "", _ENVOI, _TEXTE)
    if supprime:
        _supprimer(session, camille)
    assert suite_jumelle(session, ticket, renvoye, _ENVOI) is not None
    #  Un autre message, à la même minute, entre toujours ; un texte trop court aussi.
    for autre in ("Un hérisson traverse la cour du jardin d'essai, sans se presser.", "Non."):
        contenu = contenu_de_la_suite("Cam <c@exemple.test>", "", _ENVOI, autre)
        assert suite_jumelle(session, ticket, contenu, _ENVOI) is None


def test_une_relance_dans_les_memes_mots_entre_apres_la_suppression(monde):
    """La Suite sans nom reste celle d'un courriel : prise pour une copie à la main, sans
    date, elle ferait écarter la relance d'un autre jour."""
    session, ticket, *_ = monde
    camille = _camille(session)
    de = _de(camille)
    assert transferer(monde, corps(ticket, _TEXTE, de=de)) == ACCEPTE
    _supprimer(session, camille)
    assert transferer(monde, corps(ticket, _TEXTE, de=de, heure="17:45")) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2


# ── La forme de la ligne ──────────────────────────────────────────────────────


@pytest.mark.parametrize("nom", ["Jean le 3 mai 2026 à 10:00", "A & B <x>", "", "l'agence"])
@pytest.mark.parametrize("par", [None, "Paul MARTIN"])
def test_la_ligne_ecrite_se_relit(nom, par):
    ligne = ligne_d_entete(nom, "1 janvier 2026 à 09:05", par)
    (lue,) = entetes(f"{ligne}<p>Mail reçu de Paul le 2 janvier 2026 à 10:00</p>")
    assert (lue.ligne, lue.nom, lue.par) == (ligne, nom, par)
    assert reecrire(ligne, lambda _e: (None, None)) == ligne


def test_la_ligne_sans_nom_reste_une_ligne_d_en_tete():
    from app.utils.entete_courriel import AUTEUR_SUPPRIME

    ligne = ligne_d_entete("Paul", "1 janvier 2026 à 09:05")
    sans = reecrire(ligne, lambda _e: (f"de {AUTEUR_SUPPRIME}", None))
    assert sans.startswith(DEBUT_DE_L_ENTETE) and entetes(sans)[0].nom == AUTEUR_SUPPRIME


@pytest.mark.parametrize("libelle", ["Mail reçu", "Réponse"], ids=["actuel", "avant le 28/09"])
def test_sans_marque_ni_signature_le_nom_complet_du_compte_suffit(monde, libelle):
    """Le dernier recours, dans l'ordre « NOM Prénom » d'une messagerie. Un nom unique : la
    base de la suite garde les comptes des autres tests, et un homonyme retient le geste."""
    session, _ticket, _syndic, cs, _objet = monde
    nom = f"Roussel-{marque_unique(8)}"
    camille = compte(session, prefixe="camille", prenom="Camille", nom=nom)
    affaire = _autre_affaire(session, cs)
    date = "le 26 septembre 2026 à 08:58"
    affaire.description = f"<p><em>{libelle} de {nom.upper()} Camille {date}</em></p>"
    session.add(affaire)
    session.commit()
    _supprimer(session, camille)
    lue = session.get(Ticket, affaire.id).description
    assert lue == f"<p><em>{libelle} de la part d'un ancien résident {date}</em></p>"
