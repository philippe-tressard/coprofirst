"""Un courriel qu'aucune affaire ne désigne attend d'être classé (#2555).

Le cas d'origine, le 05/11/2026 : « Re: Portillon Hostachy », d'un membre du
conseil, refusé — « rien ne permet de dire à quel ticket » — alors que l'affaire
du portillon était ouverte. Le message était perdu pour le site.
"""

from __future__ import annotations

from datetime import datetime
from email.message import EmailMessage

import pytest
from fastapi import HTTPException
from sqlmodel import select

from app.erreurs_globales import corps_du_refus
from app.models.core import Ticket, TicketEvolution
from app.models.courriel import CourrielAClasser, CourrielReleve
from app.models.tickets import StatutTicket
from app.routers import courriels_affaires as route
from app.utils import courriel_a_classer as a_classer
from app.utils.courriel_boite import traiter
from app.utils.courriel_ingestion import A_CLASSER, IGNORE, REFUSE
from tests.aides_courriel import (  # noqa: F401 — `scene` est une fixture
    _AUTH_OK,
    _evolutions,
    monde,
    _notifs,
    scene,
)
from tests.aides_purge import purger_ligne
from tests.conftest import requete_de_test

_RECU = datetime(2026, 11, 5, 11, 29)


def _brut(de: str, sujet: str, texte: str, *, en_reponse_a: str | None = None) -> bytes:
    m = EmailMessage()
    m["From"] = de
    m["To"] = "affaire@5hostachy.fr"
    m["Subject"] = sujet
    if en_reponse_a:
        m["In-Reply-To"] = en_reponse_a
    m.set_content(texte)
    return m.as_bytes()


def _recevoir(session, de, sujet="Re: Portillon bd Hostachy", texte="Il est encore bloqué.", **k):
    brut = _brut(de, sujet, texte, **k)
    entetes = {"From": de, "To": "affaire@5hostachy.fr", "Subject": sujet}
    if k.get("en_reponse_a"):
        entetes["In-Reply-To"] = k["en_reponse_a"]
    return traiter(session, entetes, texte, _RECU, authentification=_AUTH_OK, brut=brut)


@pytest.fixture()
def file(scene):
    """La scène, et ce que la file y laisse — purgé à la fin."""
    session, ticket, syndic, cs = scene
    ticket.titre = "Portillon bd Hostachy bloqué fermé"
    session.add(ticket)
    session.commit()
    yield session, ticket, syndic, cs
    for item in session.exec(select(CourrielAClasser)).all():
        purger_ligne(session, CourrielAClasser, item.id)
    for ligne in session.exec(select(CourrielReleve)).all():
        purger_ligne(session, CourrielReleve, ligne.id)
    session.commit()


def _item(session) -> CourrielAClasser:
    (item,) = session.exec(select(CourrielAClasser)).all()
    return item


# ── Ce qui entre dans la file ─────────────────────────────────────────────────


def test_le_cas_d_origine_attend_d_etre_classe_et_le_conseil_est_prevenu(file):
    session, _ticket, _syndic, cs = file
    decision = _recevoir(session, cs.email, en_reponse_a="<perso@icloud.test>")
    assert decision == A_CLASSER
    item = _item(session)
    assert item.statut == a_classer.A_CLASSER and item.brut
    assert any("classé" in n.titre for n in _notifs(session, cs))


def test_un_message_d_un_connu_qui_ne_cite_rien_attend_aussi(file):
    """Sans `In-Reply-To` ni numéro : il était IGNORÉ sans un mot."""
    session, _ticket, syndic, _cs = file
    assert _recevoir(session, syndic.email, sujet="Portillon") == A_CLASSER


def test_un_inconnu_n_entre_pas_dans_la_file(file):
    session, *_ = file
    assert _recevoir(session, "promo@ailleurs.test", sujet="Offre") == IGNORE
    decision = _recevoir(session, "x@ailleurs.test", en_reponse_a="<a@b.test>")
    assert decision == REFUSE
    assert session.exec(select(CourrielAClasser)).all() == []


def test_un_message_non_authentifie_n_entre_pas_dans_la_file(file):
    session, _t, _s, cs = file
    entetes = {"From": cs.email, "To": "affaire@5hostachy.fr", "Subject": "Portillon"}
    decision = traiter(session, entetes, "x", _RECU, authentification=(False, "non signé"))
    assert decision == IGNORE
    assert session.exec(select(CourrielAClasser)).all() == []


# ── Les suggestions ───────────────────────────────────────────────────────────


def test_l_affaire_ouverte_du_meme_sujet_est_suggeree(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Re: Portillon Hostachy")
    assert [t.id for t in a_classer.suggestions(session, _item(session))][:1] == [ticket.id]


def test_une_affaire_close_n_est_pas_suggeree(file):
    session, ticket, _syndic, cs = file
    ticket.statut = StatutTicket.résolu
    session.add(ticket)
    session.commit()
    _recevoir(session, cs.email, sujet="Re: Portillon Hostachy")
    assert ticket.id not in [t.id for t in a_classer.suggestions(session, _item(session))]


# ── Les trois gestes ──────────────────────────────────────────────────────────


def test_rattacher_verse_le_message_au_fil_et_efface_son_contenu(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email, texte="Toujours bloqué ce matin.")
    item = _item(session)
    reponse = route.rattacher(
        requete_de_test(), item.id, route.Rattachement(numero=f"#{ticket.numero}"), cs, session
    )
    assert reponse.ticket_id == ticket.id
    (suite,) = _evolutions(session, ticket)
    assert "Toujours bloqué ce matin." in suite.contenu
    assert "transféré par" in suite.contenu
    session.refresh(item)
    assert item.statut == a_classer.RATTACHE and item.brut is None
    releve = session.get(CourrielReleve, item.releve_id)
    assert releve.ticket_id == ticket.id and "rattaché" in releve.motif


def test_creer_ouvre_une_affaire_du_conseil(file):
    session, _ticket, syndic, cs = file
    _recevoir(session, syndic.email, sujet="Fuite au 3e", texte="Une fuite au plafond.")
    reponse = route.creer(requete_de_test(), _item(session).id, cs, session)
    neuve = session.get(Ticket, reponse.ticket_id)
    assert neuve.titre == "Fuite au 3e"
    assert "Une fuite au plafond." in neuve.description
    for evol in session.exec(
        select(TicketEvolution).where(TicketEvolution.ticket_id == neuve.id)
    ).all():
        purger_ligne(session, TicketEvolution, evol.id)
    purger_ligne(session, Ticket, neuve.id)
    session.commit()


def test_ecarter_n_ecrit_rien(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email)
    item = _item(session)
    route.ecarter(item.id, cs, session)
    assert _evolutions(session, ticket) == []
    session.refresh(item)
    assert item.statut == a_classer.ECARTE and item.brut is None


def test_un_message_deja_classe_ne_se_classe_pas_deux_fois(file):
    session, _ticket, _syndic, cs = file
    _recevoir(session, cs.email)
    item = _item(session)
    route.ecarter(item.id, cs, session)
    with pytest.raises(HTTPException) as refus:
        route.creer(requete_de_test(), item.id, cs, session)
    assert refus.value.status_code == 409
    #  Le motif se lit dans la langue de la réponse (#3514) ; en français, tel qu'avant.
    assert corps_du_refus(refus.value, "fr")["detail"] == "Ce message a déjà été classé."
    assert corps_du_refus(refus.value, "en")["detail"] == "This message has already been sorted."


def test_on_ne_rattache_pas_a_une_affaire_close_ni_inconnue(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email)
    item = _item(session)
    with pytest.raises(HTTPException) as inconnue:
        route.rattacher(
            requete_de_test(), item.id, route.Rattachement(numero="TK-000000"), cs, session
        )
    assert inconnue.value.status_code == 404
    ticket.statut = StatutTicket.résolu
    session.add(ticket)
    session.commit()
    with pytest.raises(HTTPException) as close:
        route.rattacher(
            requete_de_test(), item.id, route.Rattachement(numero=ticket.numero), cs, session
        )
    assert close.value.status_code == 409
    #  Le numéro garde sa casse : `capitalize()` l'écrivait « #tk-… » avant #3514.
    assert corps_du_refus(close.value, "fr")["detail"] == f"Le dossier #{ticket.numero} est clos."
    assert corps_du_refus(close.value, "en")["detail"] == f"Case #{ticket.numero} is closed."


def test_le_journal_porte_l_apercu_et_les_suggestions(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Re: Portillon Hostachy", texte="Bloqué depuis hier.")
    journal = route.courriels_affaires(cs, session)
    (ligne,) = [m for m in journal.messages if m.a_classer]
    assert ligne.decision == A_CLASSER
    assert ligne.a_classer.apercu == "Bloqué depuis hier."
    assert ligne.a_classer.suggestions[0].numero == ticket.numero


# ── Un message RÉEXPÉDIÉ, l'objet réécrit (06/11/2026) ────────────────────────

#: Le cas réel : un membre du conseil réexpédie le courriel d'une résidente en
#: réécrivant l'objet — rien n'annonce un transfert, et le message attend d'être
#: classé. Noms et adresses fictifs.
_REEXPEDIE = (
    "\n\nDébut du message réexpédié :\n\n"
    "De: Alice Martin <alice.martin@exemple.test>\n"
    "Objet: Portillon Hostachy\n"
    "Date: 5 novembre 2026 à 11:11:00 UTC+1\n"
    "À: Paul Morel <paul.morel@exemple.test>\n\n"
    "Bonjour Paul,\n\n"
    "À quoi sert le trou sur le mur à gauche du portillon ?\n"
    "J'ai vu ce matin un technicien y introduire une clé.\n\n"
    "Merci\nAlice\n"
)


def test_creer_depuis_un_message_reexpedie_garde_le_texte_et_son_auteur(file):
    """🔴 La description était vide (le message de la résidente, lu comme une
    citation, était retiré) et nommait qui réexpédiait au lieu de qui écrivait."""
    session, _ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet=" trou sur le mur à gauche du portillon ?", texte=_REEXPEDIE)
    neuve = session.get(
        Ticket, route.creer(requete_de_test(), _item(session).id, cs, session).ticket_id
    )
    assert "À quoi sert le trou sur le mur" in neuve.description
    assert "Alice Martin" in neuve.description
    assert neuve.saisi_pour_nom == "Alice Martin"
    for evol in session.exec(
        select(TicketEvolution).where(TicketEvolution.ticket_id == neuve.id)
    ).all():
        purger_ligne(session, TicketEvolution, evol.id)
    purger_ligne(session, Ticket, neuve.id)
    session.commit()


def test_rattacher_un_message_reexpedie_verse_le_message_d_origine(file):
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Re: Portillon", texte=_REEXPEDIE)
    route.rattacher(
        requete_de_test(), _item(session).id, route.Rattachement(numero=ticket.numero), cs, session
    )
    (suite,) = _evolutions(session, ticket)
    assert "À quoi sert le trou sur le mur" in suite.contenu
    assert "Alice Martin" in suite.contenu


def test_un_message_fait_d_une_seule_citation_ne_donne_jamais_une_description_vide(file):
    session, _ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Portillon", texte="> Le portillon reste bloqué.\n")
    neuve = session.get(
        Ticket, route.creer(requete_de_test(), _item(session).id, cs, session).ticket_id
    )
    assert "Le portillon reste bloqué." in neuve.description
    purger_ligne(session, Ticket, neuve.id)
    session.commit()


# ── Une RÉPONSE qui cite le fil (#3590, 14/12/2026) ───────────────────────────

#: Le cas réel : un membre du conseil répond au fil d'une affaire ; sa réponse
#: cite celle d'un copropriétaire, qui citait le courriel du site. Le
#: copropriétaire n'avait pas écrit à l'adresse des affaires. Noms fictifs.
_REPONSE_QUI_CITE = (
    "Pouvez-vous lancer la réinitialisation des badges ?\n\n"
    "Membre du conseil\n\n"
    "> Le 5 nov. 2026 à 11:58, Paul Morel <paul.morel@exemple.test> a écrit :\n"
    "> \n"
    "> Je laisse le conseil donner les suites à cette réinitialisation.\n"
    "> \n"
    ">> Le 5 nov. 2026 à 10:40, CoproFirst <noreply@5hostachy.fr> a écrit :\n"
    ">> \n"
    ">> Une suite a été ajoutée au dossier.\n"
)


def test_rattacher_une_reponse_verse_aussi_le_message_qu_elle_cite(file, monde):
    """🔴 Seule la réponse entrait : le message cité restait dans « Message d'origine »."""
    session, ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Re: Badges - #TK-000001", texte=_REPONSE_QUI_CITE)
    route.rattacher(
        requete_de_test(), _item(session).id, route.Rattachement(numero=ticket.numero), cs, session
    )
    cite, reponse = _evolutions(session, ticket)
    assert "Paul Morel" in cite.contenu and "donner les suites" in cite.contenu
    assert "réinitialisation des badges" in reponse.contenu
    #  Le courriel du site, cité tout au fond, n'entre pas : l'affaire l'a déjà.
    assert all("Une suite a été ajoutée" not in e.contenu for e in (cite, reponse))
    assert cite.cree_le < reponse.cree_le


def test_une_reponse_qui_ne_cite_que_le_site_reste_une_seule_suite(file, monde):
    session, ticket, _syndic, cs = file
    texte = (
        "Toujours bloqué.\n\n"
        "> Le 5 nov. 2026 à 10:40, CoproFirst <noreply@5hostachy.fr> a écrit :\n"
        "> \n> Une suite a été ajoutée au dossier.\n"
    )
    _recevoir(session, cs.email, sujet="Re: Portillon", texte=texte)
    route.rattacher(
        requete_de_test(), _item(session).id, route.Rattachement(numero=ticket.numero), cs, session
    )
    (suite,) = _evolutions(session, ticket)
    assert "Toujours bloqué." in suite.contenu and "Une suite a été ajoutée" not in suite.contenu


def test_creer_depuis_une_reponse_qui_cite_decrit_l_affaire_par_le_message_cite(file, monde):
    """L'affaire d'un fil : décrite par son plus ancien message, au nom de son auteur."""
    session, _ticket, _syndic, cs = file
    _recevoir(session, cs.email, sujet="Re: Badges", texte=_REPONSE_QUI_CITE)
    neuve = session.get(
        Ticket, route.creer(requete_de_test(), _item(session).id, cs, session).ticket_id
    )
    assert "donner les suites" in neuve.description
    assert neuve.saisi_pour_nom == "Paul Morel"
    (suite,) = _evolutions(session, neuve)
    assert "réinitialisation des badges" in suite.contenu


def test_rattacher_un_message_deja_au_fil_ne_le_double_pas(file, monde):
    """🔴 16/12/2026 : la réponse du syndic, entrée au fil par un transfert du matin,
    attendait encore d'être classée ; rattachée, elle s'écrivait une seconde fois.
    Le transfert cite l'heure d'envoi du courriel reçu (`_RECU`) : c'est le même message."""
    session, ticket, syndic, cs = file
    texte = "Notre service juridique étudie la procédure en référé et vous revient."
    _recevoir(
        session,
        cs.email,
        sujet="Badges",
        texte=(
            "\n\nDébut du message réexpédié :\n\n"
            f"De: Gestion Syndic <{syndic.email}>\nObjet: Badges\n"
            "Date: 5 novembre 2026 à 12:29:00 UTC+1\n\n" + texte + "\n"
        ),
    )
    route.rattacher(
        requete_de_test(), _item(session).id, route.Rattachement(numero=ticket.numero), cs, session
    )
    _recevoir(session, syndic.email, sujet="RE: Badges", texte=texte)
    item = [
        i for i in session.exec(select(CourrielAClasser)).all() if i.statut == a_classer.A_CLASSER
    ][0]
    bilan = route.rattacher(
        requete_de_test(), item.id, route.Rattachement(numero=ticket.numero), cs, session
    ).bilan
    assert sum("service juridique" in e.contenu for e in _evolutions(session, ticket)) == 1
    assert "pas doublé" in bilan
