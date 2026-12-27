"""Un message transféré qui ressemble à un autre n'est plus écarté (#3998, 24/12/2026).

🔴 Le premier tri d'un transfert reconnaissait un message à ses lettres et ses chiffres,
ou à ses 200 premiers caractères, sans regarder sa date : une relance dans les mêmes mots
et un devis corrigé de « 1,5 » en « 15 » étaient « déjà dans le dossier ». Perdus.
"""

from __future__ import annotations

import pytest
from sqlmodel import select

from app.models.courriel import MessageVerse
from app.utils import courriel_meme_message as meme_message
from app.utils import llm
from app.utils import versement_transfert as versements
from app.utils.courriel_authenticite import Authenticite
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from app.utils.courriel_transfert import decider_transfert
from tests.aides_courriel import (  # noqa: F401 — `monde` et `scene` sont des fixtures
    _AUTH_OK,
    _RELEVE,
    _entetes_transfert,
    _evolutions,
    _notifs,
    monde,
    scene,
)
from tests.aides_meme_message import (  # noqa: F401 — `assistant` est une fixture
    AUTRES,
    DEVIS,
    FORMES,
    UTILE,
    assistant,
    corps,
    cree_par,
    pieces_par_suite,
    transferer,
)

pytestmark = pytest.mark.usefixtures("assistant", "disque_jetable")

_PIED = "Gérance fictive, 1 place du Test, ouvert du lundi au vendredi. " * 6
_AUTRE = "3 girafes sont arrivées au jardin d'essai ce matin."


@pytest.fixture(params=["suite", "description"])
def dossier(request, monde):
    """Rend `(verser le premier message, le dossier qui le porte)`."""

    def premier(texte):
        if request.param == "description":
            return cree_par(monde, texte)
        assert transferer(monde, corps(monde[1], texte)) == ACCEPTE
        return monde[1]

    premier.deja = 1 if request.param == "suite" else 0
    return premier


@pytest.mark.parametrize("sens", [1, -1], ids=["1,5 puis 15", "15 puis 1,5"])
@pytest.mark.parametrize("heure", ["10:20", "10:50"])
def test_un_montant_corrige_entre(monde, dossier, sens, heure):
    avant, apres = DEVIS[::sens]
    ticket = dossier(avant)
    assert transferer(monde, corps(ticket, apres, heure=heure)) == ACCEPTE
    suites = _evolutions(monde[0], ticket)
    assert len(suites) == dossier.deja + 1 and apres in suites[-1].contenu.replace("&#x27;", "'")


@pytest.mark.parametrize("texte", [DEVIS[0], AUTRES[0]], ids=["long", "court"])
def test_la_meme_relance_un_autre_jour_entre_une_fois(monde, dossier, texte):
    ticket = dossier(texte)
    relance = corps(ticket, texte).replace("12 septembre", "15 septembre")
    assert transferer(monde, relance) == ACCEPTE
    assert transferer(monde, relance) == IGNORE, "la relance elle-même ne se double pas"
    assert transferer(monde, corps(ticket, texte)) == IGNORE, "ni le premier message"
    assert len(_evolutions(monde[0], ticket)) == dossier.deja + 1


def test_chaque_piece_rejoint_le_message_qui_la_portait(monde):
    """La relance d'abord avec la sienne, puis le premier message renvoyé avec la sienne."""
    session, ticket, *_ = monde
    transferer(monde, corps(ticket, DEVIS[0]))
    relance = corps(ticket, DEVIS[0], heure="17:45")
    assert transferer(monde, relance, "jointe") == ACCEPTE
    assert pieces_par_suite(session, ticket) == [0, 1]
    _suite, seconde = _evolutions(session, ticket)
    seconde.fichiers_urls = "[]"  # la pièce n'est plus au dossier : elle peut revenir
    session.add(seconde)
    session.commit()
    assert transferer(monde, corps(ticket, DEVIS[0]), "jointe") == ACCEPTE
    assert pieces_par_suite(session, ticket) == [1, 0]


def test_la_piece_ne_va_pas_a_un_autre_message_de_la_meme_minute(monde):
    session, ticket, *_ = monde
    for texte in (AUTRES[1], AUTRES[0]):
        transferer(monde, corps(ticket, texte))
    assert transferer(monde, corps(ticket, AUTRES[1]), "jointe") == ACCEPTE
    assert pieces_par_suite(session, ticket) == [1, 0]


def test_deux_relances_dans_un_meme_fil_entrent_toutes_les_deux(monde):
    session, ticket, *_ = monde
    fil = corps(ticket, AUTRES[1], heure="17:45") + (
        "\nLe 12 septembre 2026 à 10:20, Ulysse Fictif <ulysse.fictif@exemple.test> a écrit :\n\n"
        f"> {AUTRES[1]}\n"
    )
    assert transferer(monde, fil) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2
    assert transferer(monde, fil) == IGNORE


def test_un_message_au_meme_debut_entre(monde):
    """Ses 200 premiers caractères ne disent pas ce qui les suit."""
    session, ticket, *_ = monde
    transferer(monde, corps(ticket, f"{_PIED}\n\n{AUTRES[1]}"))
    assert transferer(monde, corps(ticket, f"{_PIED}\n\n{AUTRES[0]}", heure="11:05")) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 2


def test_un_message_recopie_mot_pour_mot_reste_unique(monde, monkeypatch):
    """Sans l'assistant : le texte reçu suffit, quoi qu'il en ferait la seconde fois."""
    from app.utils import courriel_transfert

    session, ticket, *_ = monde
    transferer(monde, corps(ticket, f"{UTILE}\n\n{_AUTRE}"))
    monkeypatch.setattr(
        courriel_transfert, "mettre_en_forme", lambda *_: pytest.fail("mis en forme de nouveau")
    )
    espace = f"{UTILE}\n\n{_AUTRE}".replace("\n\n", "\n \n").replace("'", "’")
    assert transferer(monde, corps(ticket, espace)) == IGNORE
    assert len(_evolutions(session, ticket)) == 1


def test_une_description_corrigee_a_la_main_reste_reconnue(monde):
    session = monde[0]
    ticket = cree_par(monde, DEVIS[0])
    ticket.description = "<p>Le conseil résume : la fontaine sera réparée.</p>"
    session.add(ticket)
    session.commit()
    assert transferer(monde, corps(ticket, DEVIS[0])) == IGNORE
    assert _evolutions(session, ticket) == []


@pytest.mark.parametrize(("texte", "attendu"), [(DEVIS[0], IGNORE), (DEVIS[1], ACCEPTE)])
def test_une_copie_a_la_main_ne_vaut_que_pour_le_meme_texte(monde, texte, attendu):
    session, ticket, *_ = monde
    ticket.description = f"<p>Reçu ce matin : {DEVIS[0]}</p>"
    session.add(ticket)
    session.commit()
    assert transferer(monde, corps(ticket, texte)) == attendu


def test_un_message_ecarte_le_reste(monde):
    """#2536 : une marque sans Suite, dans un dossier que ce transfert n'a pas créé, est
    celle d'un merci du conseil — il n'y a rien à perdre."""
    session, ticket, _syndic, cs, _objet = monde
    transferer(monde, corps(ticket, AUTRES[2]))
    (suite,) = _evolutions(session, ticket)
    marque = session.exec(select(MessageVerse).where(MessageVerse.evolution_id == suite.id)).one()
    marque.evolution_id = None
    session.add(marque)
    session.delete(suite)
    session.commit()
    assert transferer(monde, corps(ticket, AUTRES[2], heure="18:00")) == IGNORE


def test_une_relance_apres_un_detachement_entre(monde):
    """Le dossier détaché est décrit par le message : sa marque n'a pas de Suite non plus."""
    session, ticket, _syndic, cs, _objet = monde
    transferer(monde, corps(ticket, DEVIS[0]))
    (v,) = versements.versements_de(session, ticket.id)
    nouvelle = versements.detacher(session, v, cs)
    session.commit()
    assert transferer(monde, corps(nouvelle, DEVIS[0])) == IGNORE
    assert transferer(monde, corps(nouvelle, DEVIS[0], heure="17:45")) == ACCEPTE
    assert len(_evolutions(session, nouvelle)) == 1


# ── Le même message, recopié autrement ────────────────────────────────────────

_LONG = f"{_PIED}\n\n{AUTRES[1]}"


@pytest.fixture()
def assistant_coupe(monkeypatch):
    async def refuse(*_, **__):
        raise llm.ErreurLLM("coupé")

    monkeypatch.setattr(llm, "demander", refuse)


@pytest.mark.parametrize("forme", ["lien de la signature", "image de la signature"])
def test_une_signature_recopiee_autrement_ne_double_pas_sans_l_assistant(
    monde, dossier, assistant_coupe, forme
):
    premier, second = (f"{_LONG}\n\n{t}" for t in FORMES[forme])
    ticket = dossier(premier)
    assert transferer(monde, corps(ticket, second)) == IGNORE
    assert len(_evolutions(monde[0], ticket)) == dossier.deja


def test_un_message_court_a_la_signature_recopiee_dans_un_meme_fil_entre_une_fois(monde):
    session, ticket, *_ = monde
    fil = corps(ticket, "D'accord. a@exemple.test") + (
        "\nLe 12 septembre 2026 à 10:20, Ulysse Fictif <ulysse.fictif@exemple.test> a écrit :\n\n"
        "> D'accord. a@exemple.test <mailto:a@exemple.test>\n"
    )
    assert transferer(monde, fil) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 1


def test_le_meme_message_avec_et_sans_ses_secondes_entre_une_fois(monde):
    session, ticket, *_ = monde
    fil = corps(ticket, AUTRES[1], heure="10:20:37") + (
        "\nLe 12 septembre 2026 à 10:20, Ulysse Fictif <ulysse.fictif@exemple.test> a écrit :\n\n"
        f"> {AUTRES[1]}\n"
    )
    assert transferer(monde, fil) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 1


def test_la_piece_va_au_bon_montant(monde):
    session, ticket, *_ = monde
    for texte in DEVIS:
        transferer(monde, corps(ticket, texte))
    assert transferer(monde, corps(ticket, DEVIS[0]), "jointe") == ACCEPTE
    assert pieces_par_suite(session, ticket) == [1, 0]


@pytest.mark.parametrize(
    ("avant", "apres", "meme"),
    [
        ("150 000 €", "1 500,00 €", False),
        ("le 1/12", "le 11/2", False),
        ("1", "15", False),
        ("15, contre 1,5 avant", "1,5", False),
        ("1 500 €", "1\u00a0500\n€", True),
        ("a@exemple.test", "a@exemple.test <mailto:a@exemple.test>", True),
    ],
)
def test_ce_qui_separe_deux_textes(avant, apres, meme):
    debut = "Le devis de la fontaine du jardin d'essai se lit ainsi : "
    assert meme_message._contient(debut + avant, debut + apres) is meme


# ── Ce que le relevé garde d'un message non doublé ────────────────────────────


def test_le_releve_dit_la_date_et_la_raison_sans_le_texte_ni_l_auteur(monde):
    session, ticket, _syndic, cs, objet = monde
    texte = corps(ticket, DEVIS[0])
    transferer(monde, texte)
    decision, motif, _affaire = decider_transfert(
        session,
        _entetes_transfert(cs.email, f"TR: RE: {objet}"),
        texte,
        _RELEVE,
        None,
        Authenticite(*_AUTH_OK, cs.email),
    )
    assert decision == IGNORE
    assert motif.endswith("— non doublé(s) : 12/09/2026 10:20 (marque)")
    assert "Fictif" not in motif and "fontaine" not in motif
    assert "non doublé" not in _notifs(session, cs)[-1].corps, "le détail reste au relevé"
