"""Les cinq chemins où un message déjà au dossier se doublait encore (#3989, 24/12/2026).

Chacun a son cas INVERSE : deux messages proches mais différents entrent tous les deux.
Dans le doute, le doublon reste — un message perdu ne se retrouve pas.
"""

from __future__ import annotations

import os
from datetime import datetime

import pytest
from sqlmodel import select

from app.models.core import StatutTicket, Ticket
from app.models.courriel import CourrielAClasser, CourrielReleve
from app.models.tickets import STATUTS_TICKET_CLOS
from app.utils import courriel_a_classer as a_classer
from app.utils import courriel_pieces_jointes as pj
from app.utils import fusion_en_cours
from app.utils import versement_transfert as versements
from app.utils.affaires_liees import ajouter_liens
from app.utils.courriel_boite import traiter
from app.utils.courriel_piece_annoncee import PIECE_ABSENTE
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from app.utils.photos import parse_photos
from tests.aides_courriel import (  # noqa: F401 — `monde` et `scene` sont des fixtures
    _AUTH_OK,
    _RELEVE,
    _autre_affaire,
    _entetes_transfert,
    _evolutions,
    _notifs,
    monde,
    scene,
)
from tests.aides_meme_message import (  # noqa: F401 — `assistant` est une fixture
    ANNONCE,
    AUTRES,
    DEVIS,
    EMBOITES,
    FORMES,
    LIEN,
    ULYSSE,
    UTILE,
    assistant,
    corps,
    message_recu,
    pieces_du_message,
)
from tests.aides_purge import purger_ligne

pytestmark = pytest.mark.usefixtures("assistant", "disque_jetable")

_NU, _BANDEAU = FORMES["bandeau avant le texte"]
#: 10:20:37 à Paris : le courriel reçu a la seconde, l'en-tête cité par un transfert non.
_ENVOI = datetime(2026, 9, 12, 8, 20, 37)


def _transferer(monde, texte, piece=None):
    session, _ticket, _syndic, cs, objet = monde
    decision = traiter(
        session,
        _entetes_transfert(cs.email, f"TR: RE: {objet}"),
        texte,
        _RELEVE,
        authentification=_AUTH_OK,
        pieces=pieces_du_message(piece) if piece else None,
    )
    session.commit()
    return decision


def _pieces(session, ticket) -> list[int]:
    """Le nombre de pièces de chaque Suite, dans l'ordre."""
    return [len(parse_photos(e.fichiers_urls)) for e in _evolutions(session, ticket)]


def _fichiers(racine) -> list[str]:
    """Les fichiers du volume. Par `os.walk` : `rglob` désigne un balayage du dépôt, que
    la suite joue sans base (`aides_balayages`)."""
    return [nom for _dossier, _sous, noms in os.walk(racine) for nom in noms]


def _cree_par(monde, texte, **autrement) -> Ticket:
    """Le dossier que CE transfert a créé."""
    session, _ticket, _syndic, cs, _objet = monde
    assert _transferer(monde, corps(None, texte, **autrement)) == ACCEPTE
    return session.exec(
        select(Ticket).where(Ticket.auteur_id == cs.id).order_by(Ticket.id.desc())
    ).first()


# ── 1. Le message qui DÉCRIT le dossier ───────────────────────────────────────


@pytest.mark.parametrize("forme", FORMES)
def test_1_le_message_qui_decrit_le_dossier_ne_s_ajoute_pas_en_suite(monde, forme):
    session = monde[0]
    premier, second = FORMES[forme]
    affaire = _cree_par(monde, premier)
    assert _transferer(monde, corps(affaire, second)) == IGNORE
    assert _evolutions(session, affaire) == []


def test_1_sa_piece_entre_seule(monde):
    session = monde[0]
    affaire = _cree_par(monde, _NU)
    assert _transferer(monde, corps(affaire, _BANDEAU), "jointe") == ACCEPTE
    (suite,) = _evolutions(session, affaire)
    assert pj.PIECES_SEULES in suite.contenu and _pieces(session, affaire) == [1]


@pytest.mark.parametrize("heure", ["10:20", "10:21"])
def test_1_inverse_un_message_proche_de_la_description_entre(monde, heure):
    session = monde[0]
    affaire = _cree_par(monde, DEVIS[0])
    second = DEVIS[1] if heure == "10:20" else DEVIS[0]
    assert _transferer(monde, corps(affaire, f"{second}\n\n{LIEN}", heure=heure)) == ACCEPTE
    assert len(_evolutions(session, affaire)) == 1


def test_1_inverse_une_description_ecrite_a_la_main_ne_compte_pas(monde):
    session, ticket, *_ = monde
    ticket.description, ticket.cree_le = f"<p>{DEVIS[0]}</p>", _ENVOI
    session.add(ticket)
    session.commit()
    assert _transferer(monde, corps(ticket, f"Bonjour,\n{DEVIS[0]}")) == ACCEPTE
    assert len(_evolutions(session, ticket)) == 1


def test_1_inverse_deplace_puis_supprime_il_entre_de_nouveau(monde):
    """La description reconnue ne laisse pas de marque : sans Suite, elle aurait compté
    pour toujours dans le dossier qui la reçoit (#2536)."""
    session, _ticket, _syndic, cs, _objet = monde
    affaire, cible = _cree_par(monde, _NU), _autre_affaire(session, cs)
    _transferer(monde, corps(affaire, _BANDEAU))
    (v,) = versements.versements_de(session, affaire.id)
    versements.reaffecter(session, v, cible, cs)
    session.commit()
    (suite,) = _evolutions(session, cible)
    session.delete(suite)
    session.commit()
    assert _transferer(monde, corps(cible, _BANDEAU)) == ACCEPTE
    assert len(_evolutions(session, cible)) == 1


# ── 2. Le classement à la main ────────────────────────────────────────────────


@pytest.fixture()
def rattacher(monde):
    """Rattache un courriel en attente au dossier de la scène ; rend le bilan."""
    session, ticket, _syndic, cs, _objet = monde
    avant = set(session.exec(select(CourrielReleve.id)).all())

    def geste(texte, *, de=ULYSSE, envoye_le=_ENVOI, piece=None):
        releve = CourrielReleve(decision=a_classer.A_CLASSER, motif=a_classer.MOTIF)
        session.add(releve)
        item = a_classer.retenir(
            session,
            releve,
            {"From": de, "Subject": "Re: outils"},
            message_recu(texte, de=de, piece=piece).as_bytes(),
            envoye_le,
        )
        session.commit()
        bilan = a_classer.rattacher(session, item, ticket, cs)
        session.commit()
        assert item.statut == a_classer.RATTACHE and item.brut is None
        return bilan

    yield geste
    for ligne in session.exec(select(CourrielReleve)).all():
        if ligne.id not in avant:
            for item in session.exec(
                select(CourrielAClasser).where(CourrielAClasser.releve_id == ligne.id)
            ).all():
                purger_ligne(session, CourrielAClasser, item.id)
            purger_ligne(session, CourrielReleve, ligne.id)


def test_2_un_message_classe_a_la_main_deja_transfere_n_apporte_que_sa_piece(monde, rattacher):
    session, ticket, syndic, *_ = monde
    de = f"Gestion Syndic <{syndic.email}>"
    _transferer(monde, corps(ticket, _NU, de=de))
    ticket.statut = StatutTicket.ouvert  # le conseil l'a rouvert depuis
    session.add(ticket)
    session.commit()
    assert "pas doublé" in rattacher(_BANDEAU, de=de)
    assert _pieces(session, ticket) == [0]
    assert "pas doublé" in rattacher(_BANDEAU, de=de, piece="jointe")
    assert _pieces(session, ticket) == [1]
    assert ticket.statut == StatutTicket.ouvert, "un message déjà lu ne change plus l'état"


@pytest.mark.parametrize(
    ("second", "envoye_le"),
    [
        (DEVIS[1], _ENVOI),
        (DEVIS[0], datetime(2026, 9, 19, 8, 20, 37)),
        (DEVIS[0], None),
    ],
    ids=["un montant corrigé dans la minute", "la même relance un autre jour", "sans date"],
)
def test_2_inverse_un_message_proche_classe_a_la_main_entre(monde, rattacher, second, envoye_le):
    session, ticket, *_ = monde
    _transferer(monde, corps(ticket, DEVIS[0]))
    assert "pas doublé" not in rattacher(second, envoye_le=envoye_le)
    assert len(_evolutions(session, ticket)) == 2


# ── 3. Après une fusion de dossiers ───────────────────────────────────────────


def _fusionner(monde, *affaires):
    session, _ticket, _syndic, cs, _objet = monde
    ajouter_liens(session, affaires[0], [affaires[1].id], cs)
    session.flush()
    principale, _ = fusion_en_cours.fusionner(
        session, [a.id for a in affaires], cs, "Jardin d'essai", "<p>Relue par le conseil.</p>"
    )
    session.commit()
    assert principale.statut not in STATUTS_TICKET_CLOS, "close, elle ignorerait tout"
    return principale


def _absorbee(monde, par: str, texte, heure="10:20"):
    """Un dossier absorbé, dont le message est une Suite, une Suite d'ÉTAT ou la description."""
    session, ticket, syndic, cs, _objet = monde
    de = f"Gestion Syndic <{syndic.email}>" if par == "état" else ULYSSE
    if par == "description":
        principale = _cree_par(monde, UTILE, heure="09:00", objet="râteaux")
        return _fusionner(monde, principale, _cree_par(monde, texte, objet="pelles")), de
    autre = _autre_affaire(session, cs)
    _transferer(monde, corps(autre, texte, de=de))
    (suite,) = _evolutions(session, autre)
    assert (suite.type == "etat") == (par == "état")
    return _fusionner(monde, ticket, autre), de


@pytest.mark.parametrize("par", ["suite", "état", "description"])
def test_3_un_message_venu_d_une_fusion_reste_reconnu(monde, par):
    session, _ticket, _syndic, cs, _objet = monde
    principale, de = _absorbee(monde, par, _NU)
    avant = len(_evolutions(session, principale))
    assert _transferer(monde, corps(principale, _BANDEAU, de=de)) == IGNORE
    assert "rien de nouveau" in _notifs(session, cs)[-1].corps
    assert len(_evolutions(session, principale)) == avant


@pytest.mark.parametrize("par", ["suite", "état", "description"])
def test_3_inverse_un_message_proche_entre_apres_une_fusion(monde, par):
    session = monde[0]
    principale, de = _absorbee(monde, par, AUTRES[4])
    avant = len(_evolutions(session, principale))
    assert _transferer(monde, corps(principale, f"{AUTRES[5]}\n\n{LIEN}", de=de)) == ACCEPTE
    assert len(_evolutions(session, principale)) == avant + 1


# ── 4. La réaffectation d'un transfert ────────────────────────────────────────


def _reaffecter(monde, cible):
    session, ticket, _syndic, cs, _objet = monde
    v = versements.versements_de(session, ticket.id)[0]
    versements.reaffecter(session, v, cible, cs)
    session.commit()
    assert _evolutions(session, ticket) == []


@pytest.mark.parametrize("par", ["suite", "description"])
def test_4_reaffecter_ne_double_pas_un_message_recopie_autrement(monde, par):
    session, ticket, _syndic, cs, _objet = monde
    if par == "description":
        cible, attendues = _cree_par(monde, _NU), 0
    else:
        cible, attendues = _autre_affaire(session, cs), 1
        _transferer(monde, corps(cible, _NU))
    _transferer(monde, corps(ticket, _BANDEAU))
    _reaffecter(monde, cible)
    assert len(_evolutions(session, cible)) == attendues


def test_4_une_piece_que_la_cible_n_a_pas_la_suit(monde, disque_jetable):
    """La mention d'une pièce absente reste : la pièce vient d'un autre dossier."""
    session, ticket, _syndic, cs, _objet = monde
    cible = _autre_affaire(session, cs)
    _transferer(monde, corps(cible, ANNONCE))
    _transferer(monde, corps(ticket, f"Bonjour,\n{ANNONCE}"), "jointe")
    _reaffecter(monde, cible)
    (suite,) = _evolutions(session, cible)
    assert _pieces(session, cible) == [1] and PIECE_ABSENTE in suite.contenu
    assert len(_fichiers(disque_jetable)) == 1, "le fichier déplacé reste sur le disque"


def test_4_une_piece_que_la_cible_a_deja_ne_se_double_pas(monde, disque_jetable):
    session, ticket, _syndic, cs, _objet = monde
    cible = _autre_affaire(session, cs)
    for affaire, texte in ((cible, _NU), (ticket, _BANDEAU)):
        _transferer(monde, corps(affaire, texte), "jointe")
    assert len(_fichiers(disque_jetable)) == 2
    _reaffecter(monde, cible)
    assert _pieces(session, cible) == [1]
    (reste,) = _fichiers(disque_jetable)
    (suite,) = _evolutions(session, cible)
    assert reste in suite.fichiers_urls, "c'est la copie sans porteur qui part"


def test_4_la_piece_d_un_message_que_la_description_affiche_n_est_pas_perdue(monde):
    session, ticket, *_ = monde
    cible = _cree_par(monde, _NU)
    _transferer(monde, corps(ticket, _BANDEAU), "jointe")
    _reaffecter(monde, cible)
    assert _pieces(session, cible) == [1]


def test_4_inverse_une_piece_non_reprise_ou_une_note_garde_la_suite(monde):
    """Ce que la Suite dit de plus que le message partirait avec elle."""
    session, ticket, _syndic, cs, _objet = monde
    for ajout in ("plan.exe", "Vu.", "Relancé ce matin."):
        cible = _autre_affaire(session, cs)
        _transferer(monde, corps(cible, _NU))
        _transferer(monde, corps(ticket, _BANDEAU), "refusee" if ajout == "plan.exe" else None)
        (suite,) = _evolutions(session, ticket)
        if ajout == "Vu.":  # au-dessus de l'en-tête
            suite.contenu = f"<p>{ajout}</p>{suite.contenu}"
        elif ajout != "plan.exe":  # sous le message
            suite.contenu += f"<p>{ajout}</p>"
        session.add(suite)
        session.commit()
        _reaffecter(monde, cible)
        dernier = _evolutions(session, cible)[-1].contenu
        assert ajout in dernier


@pytest.mark.parametrize("piece", ["jointe", None])
def test_4_detacher_garde_la_piece_du_message_qui_decrit_le_dossier(monde, disque_jetable, piece):
    session, ticket, _syndic, cs, _objet = monde
    _transferer(monde, corps(ticket, _NU), piece)
    (v,) = versements.versements_de(session, ticket.id)
    nouvelle = versements.detacher(session, v, cs)
    session.commit()
    assert "outils est verte" in nouvelle.description
    assert _pieces(session, nouvelle) == ([1] if piece else [])
    assert len(_fichiers(disque_jetable)) == (1 if piece else 0)
    assert all("outils est verte" not in e.contenu for e in _evolutions(session, nouvelle))


@pytest.mark.parametrize(
    ("premier", "second", "heure"),
    [(*DEVIS, "10:20"), (DEVIS[0], DEVIS[0], "10:21")],
    ids=["un montant corrigé dans la minute", "le même texte à une autre heure"],
)
def test_4_inverse_reaffecter_garde_un_message_proche(monde, premier, second, heure):
    session, ticket, _syndic, cs, _objet = monde
    cible = _autre_affaire(session, cs)
    _transferer(monde, corps(cible, premier))
    _transferer(monde, corps(ticket, second, heure=heure))
    _reaffecter(monde, cible)
    assert len(_evolutions(session, cible)) == 2


def test_4_inverse_un_message_supprime_de_la_cible_y_revient(monde):
    """#2536 : la marque d'une Suite supprimée faisait effacer celle qu'on déplaçait."""
    session, ticket, _syndic, cs, _objet = monde
    cible = _autre_affaire(session, cs)
    _transferer(monde, corps(cible, _NU))
    (suite,) = _evolutions(session, cible)
    session.delete(suite)
    session.commit()
    _transferer(monde, corps(ticket, _NU))
    _reaffecter(monde, cible)
    assert len(_evolutions(session, cible)) == 1


@pytest.mark.parametrize("geste", ["reaffecter", "detacher"])
def test_4_inverse_deux_messages_de_la_meme_minute_suivent_tous_les_deux(monde, geste):
    """Le second est contenu dans le premier : ni l'un ni l'autre n'était dans la cible."""
    session, ticket, _syndic, cs, _objet = monde
    long, court = EMBOITES
    fil = (
        f"{court}\n\nDe : {ULYSSE}\nEnvoyé : samedi 12 septembre 2026 10:20\n"
        f"À : Zoé Inventée <zoe.inventee@exemple.test>\nObjet : outils\n\n{long}"
    )
    _transferer(monde, corps(ticket, fil))
    assert len(_evolutions(session, ticket)) == 2
    if geste == "reaffecter":
        cible, attendues = _autre_affaire(session, cs), 2
        _reaffecter(monde, cible)
    else:
        (v,) = versements.versements_de(session, ticket.id)
        cible, attendues = versements.detacher(session, v, cs), 1  # l'autre la décrit
        session.commit()
    assert len(_evolutions(session, cible)) == attendues


# ── 5. La pièce annoncée, arrivée ensuite ─────────────────────────────────────


def _annonce(monde):
    """La Suite qui annonce une pièce que le courriel transféré ne portait pas."""
    session, ticket, *_ = monde
    _transferer(monde, corps(ticket, ANNONCE))
    (suite,) = _evolutions(session, ticket)
    assert PIECE_ABSENTE in suite.contenu
    return suite


def _repondre(monde, texte, piece):
    session, ticket, syndic, *_ = monde
    return traiter(
        session,
        {
            "From": f"Gestion Syndic <{syndic.email}>",
            "To": "affaire@5hostachy.fr",
            "Subject": f"Re: Affaire #{ticket.numero}",
        },
        texte,
        _ENVOI,
        authentification=_AUTH_OK,
        pieces=pieces_du_message(piece),
    )


def test_5_la_mention_part_quand_le_message_revient_avec_sa_piece(monde):
    session, ticket, *_ = monde
    suite = _annonce(monde)
    assert _transferer(monde, corps(ticket, f"Bonjour,\n{ANNONCE}"), "jointe") == ACCEPTE
    session.refresh(suite)
    assert _pieces(session, ticket) == [1] and PIECE_ABSENTE not in suite.contenu
    assert ANNONCE.partition("'")[0] in suite.contenu, "le texte du message reste"


def test_5_la_mention_part_aussi_quand_il_arrive_directement(monde):
    session, ticket, syndic, *_ = monde
    _transferer(monde, corps(ticket, ANNONCE, de=f"Gestion Syndic <{syndic.email}>"))
    assert _repondre(monde, ANNONCE, "jointe") == ACCEPTE
    (suite,) = _evolutions(session, ticket)
    assert _pieces(session, ticket) == [1] and PIECE_ABSENTE not in suite.contenu


def test_5_la_mention_part_quand_la_piece_etait_deja_au_dossier(monde):
    """Entrée avec un autre message, elle ne se double pas : le dossier la porte."""
    session, ticket, *_ = monde
    suite = _annonce(monde)
    _transferer(monde, corps(ticket, AUTRES[0], heure="11:00"), "jointe")
    session.refresh(suite)
    assert PIECE_ABSENTE in suite.contenu, "la pièce d'un AUTRE message ne prouve rien"
    _transferer(monde, corps(ticket, ANNONCE), "jointe")
    session.refresh(suite)
    assert _pieces(session, ticket) == [0, 1] and PIECE_ABSENTE not in suite.contenu


def test_5_inverse_la_piece_d_une_relance_un_autre_jour_ne_prouve_rien(monde):
    session, ticket, *_ = monde
    suite = _annonce(monde)
    _transferer(monde, corps(ticket, ANNONCE, heure="17:45"), "jointe")
    session.refresh(suite)
    assert PIECE_ABSENTE in suite.contenu


@pytest.mark.parametrize("piece", ["integree", "refusee", "deux", None])
def test_5_inverse_la_mention_reste_sans_la_piece_annoncee(monde, piece):
    """Une image posée dans le corps peut être une signature ; une pièce refusée manque."""
    session, ticket, *_ = monde
    suite = _annonce(monde)
    _transferer(monde, corps(ticket, ANNONCE), piece)
    session.refresh(suite)
    assert suite.contenu.count(PIECE_ABSENTE) == 1
