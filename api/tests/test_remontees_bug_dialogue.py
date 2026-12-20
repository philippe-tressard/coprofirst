"""🐛 Le dialogue d'un bug remonté avec son auteur, dans son dossier (#3732, spec §4).

Ce que ces tests tiennent :

- **le contrat fermé** — seul un commentaire marqué, d'un auteur de confiance, atteint le
  dossier ; son texte libre y entre échappé ; une réponse part en bloc, sans nom ;
- **le relais** — la prise en charge à l'ouverture, une question qui ouvre la relance, les
  écrits PUBLICS de l'auteur relayés (ni le gestionnaire, ni une note interne), la relance
  à 7 jours puis la clôture à 21, un passage rejoué qui ne prévient pas deux fois ;
- **la fin du suivi** — clôture, ticket disparu, purge échue ;
- **le transport** — un appel par page pour tout le dépôt, le commentaire, la clôture, et
  un ticket disparu qui se dit. Aucun appel réseau ne part.
"""

from __future__ import annotations

import json
from datetime import timedelta

import httpx
import pytest
from sqlmodel import select

from app.models.core import MessageTicket, Notification, Ticket, TicketEvolution
from app.models.remontees import RemonteeBug, RemonteeMessage
from app.utils import horloge
from app.utils.noms import QUALITE_ASSISTANCE, nom_auteur
from app.utils.remontees_bug import contrat, dialogue, file, github
from app.utils.remontees_bug.contrat import CONSERVATION_JOURS
from tests.aides_base import compte
from tests.aides_remontees_bug import client_github as _client, cle_rsa  # noqa: F401 — la fixture

MAINTENANT = horloge.maintenant()
NUMERO = 42


def _commentaire(id_, corps, *, numero=NUMERO, association="OWNER", auteur="editeur"):
    return github.Commentaire(
        id=id_, numero=numero, corps=corps, association=association, auteur=auteur
    )


def _question(texte="Sur quel écran ?"):
    return f"<!-- coprofirst:question -->\n{texte}"


class Faux:
    """GitHub, tel que le relais le voit : des commentaires lus, des gestes notés."""

    def __init__(self, commentaires=()):
        self.commentaires = list(commentaires)
        self.commentes: list[tuple[int, str]] = []
        self.clos: list[int] = []
        self.lectures = 0

    def lire(self, depuis):
        self.lectures += 1
        return self.commentaires

    def commenter(self, numero, corps):
        self.commentes.append((numero, corps))
        return 900_000 + len(self.commentes)

    def clore(self, numero):
        self.clos.append(numero)

    def gestes(self):
        return dict(lire=self.lire, commenter=self.commenter, clore=self.clore)


@pytest.fixture()
def suivi(session):
    """Un dossier Bug, son auteur, et sa remontée envoyée (ticket n° 42)."""
    auteur = compte(session, prefixe="auteur", nom="Exemple", prenom="Camille")
    ticket = Ticket(
        numero="TK-0007",
        titre="Écran blanc",
        description="<p>Rien.</p>",
        categorie="bug",
        statut="ouvert",
        auteur_id=auteur.id,
    )
    session.add(ticket)
    session.commit()
    ligne = RemonteeBug(
        ticket_id=ticket.id, statut=file.ENVOYE, numero_ticket=NUMERO, envoye_le=MAINTENANT
    )
    session.add(ligne)
    session.commit()
    return ticket, auteur, ligne


def _suites(session, ticket):
    return session.exec(
        select(TicketEvolution)
        .where(TicketEvolution.ticket_id == ticket.id)
        .order_by(TicketEvolution.id)
    ).all()


def _repondre(session, ticket, auteur_id, contenu, quand, *, interne=False):
    suite = TicketEvolution(
        ticket_id=ticket.id,
        type="reponse",
        contenu="Message interne" if interne else contenu,
        auteur_id=auteur_id,
        cree_le=quand,
    )
    session.add(suite)
    session.flush()
    session.add(
        MessageTicket(
            ticket_id=ticket.id,
            auteur_id=auteur_id,
            contenu=contenu,
            interne=interne,
            evolution_id=suite.id,
        )
    )
    session.commit()


# ── Le contrat fermé ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "corps",
    [
        "Analyse : le bouton n'est pas branché.",  # l'analyse du robot
        "OK",  # la validation de l'éditeur
        "<!-- coprofirst:inconnu -->\ntexte",
        "<!-- coprofirst:question -->",  # une question sans texte
        "<!-- coprofirst:correction -->\nversion: 4.x",
        "préambule\n<!-- coprofirst:question -->\ntexte",  # la marque en première ligne seule
    ],
)
def test_un_commentaire_hors_contrat_n_atteint_pas_le_dossier(corps):
    assert contrat.lire_entrant(corps) is None


def test_les_messages_du_contrat_se_lisent():
    assert contrat.lire_entrant(_question("Quel écran ?")) == contrat.Entrant(
        type="question", texte="Quel écran ?"
    )
    assert contrat.lire_entrant("<!-- coprofirst:correction -->\nversion: 4.3.1").version == "4.3.1"
    assert contrat.lire_entrant("<!-- coprofirst:cloture -->").type == "cloture"
    assert len(contrat.lire_entrant(_question("x" * 5000)).texte) == contrat.MESSAGE_MAX


def test_seuls_l_editeur_et_l_app_sont_de_confiance():
    assert contrat.de_confiance("OWNER", "editeur")
    assert contrat.de_confiance("NONE", contrat.APP_DE_CONFIANCE)
    assert not contrat.de_confiance("CONTRIBUTOR", "quelqu-un")


def test_la_reponse_part_en_bloc_averti():
    corps = contrat.corps_de_reponse("C'est l'écran ```Profil``` @quelqu-un")
    assert contrat.AVERTISSEMENT in corps
    assert "````text" in corps  # la clôture dépasse les accents graves du texte
    assert contrat.lire_entrant(corps) is None  # une réponse relayée ne revient jamais


def test_le_texte_libre_entre_echappe_et_les_phrases_se_disent_dans_la_langue():
    html = dialogue.rediger("question", "fr", texte="<script>alert(1)</script>")
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "sans votre nom" in html
    assert "without your name" in dialogue.rediger("question", "en", texte="x")
    assert "4.3.1" in dialogue.rediger("correction", "en", version="4.3.1")


def test_l_assistance_signe_sans_compte():
    assert nom_auteur(None, QUALITE_ASSISTANCE) == "Assistance CoproFirst"


# ── Le relais ───────────────────────────────────────────────────────────────


def test_la_prise_en_charge_previent_l_auteur(session, suivi):
    ticket, auteur, ligne = suivi
    dialogue.prendre_en_charge(session, ligne, MAINTENANT)
    session.commit()
    (suite,) = _suites(session, ticket)
    assert (suite.auteur_id, suite.auteur_qualite, suite.type) == (
        None,
        QUALITE_ASSISTANCE,
        "commentaire",
    )
    assert "transmis à l'éditeur" in suite.contenu
    cloche = session.exec(select(Notification).where(Notification.destinataire_id == auteur.id))
    assert "Assistance CoproFirst" in cloche.one().titre


def test_seule_une_question_de_confiance_atteint_le_dossier_une_seule_fois(session, suivi):
    ticket, _, ligne = suivi
    faux = Faux(
        [
            _commentaire(1, "Analyse interne : bouton non branché."),
            _commentaire(2, _question(), association="CONTRIBUTOR", auteur="intrus"),
            _commentaire(3, _question(), numero=999),  # un autre ticket
            _commentaire(4, _question("Sur quel écran ?")),
        ]
    )
    assert dialogue.relayer(session, MAINTENANT, **faux.gestes()) == (1, 0)
    (suite,) = _suites(session, ticket)
    assert "Sur quel écran ?" in suite.contenu and "Analyse" not in suite.contenu
    session.refresh(ligne)
    assert ligne.question_posee_le == MAINTENANT
    #  Rejoué, le passage ne réécrit rien.
    assert dialogue.relayer(session, MAINTENANT, **faux.gestes()) == (0, 0)
    assert len(_suites(session, ticket)) == 1


def test_seuls_les_ecrits_publics_de_l_auteur_repartent(session, suivi):
    ticket, auteur, ligne = suivi
    gestionnaire = compte(session, prefixe="gestionnaire")
    faux = Faux([_commentaire(4, _question())])
    dialogue.relayer(session, MAINTENANT, **faux.gestes())
    apres = MAINTENANT + timedelta(hours=1)
    _repondre(session, ticket, gestionnaire.id, "Note du gestionnaire", apres)
    _repondre(session, ticket, auteur.id, "Mot interne", apres, interne=True)
    _repondre(session, ticket, auteur.id, "<p>L'écran <b>Profil</b>.</p>", apres)
    assert dialogue.relayer(session, apres, **faux.gestes()) == (0, 1)
    ((numero, corps),) = faux.commentes
    assert numero == NUMERO and "L'écran Profil" in corps
    for absent in ("Camille", "Exemple", "gestionnaire", "interne", "<b>"):
        assert absent not in corps
    session.refresh(ligne)
    assert ligne.question_posee_le is None  # la question a sa réponse
    #  Une réponse ne part qu'une fois.
    dialogue.relayer(session, apres, **faux.gestes())
    assert len(faux.commentes) == 1


def test_une_question_sans_reponse_est_rappelee_puis_close(session, suivi):
    ticket, _, ligne = suivi
    faux = Faux([_commentaire(4, _question())])
    dialogue.relayer(session, MAINTENANT, **faux.gestes())
    j7 = MAINTENANT + dialogue.RELANCE
    dialogue.relayer(session, j7, **faux.gestes())
    dialogue.relayer(session, j7 + timedelta(hours=1), **faux.gestes())
    assert sum("Rappel" in s.contenu for s in _suites(session, ticket)) == 1
    dialogue.relayer(session, MAINTENANT + dialogue.CLOTURE, **faux.gestes())
    assert faux.clos == [NUMERO]
    assert "faute de réponse" in faux.commentes[-1][1]
    assert "Faute de réponse" in _suites(session, ticket)[-1].contenu
    session.refresh(ligne)
    assert ligne.suivi_clos
    session.refresh(ticket)
    assert ticket.statut == "ouvert"  # le dossier reste au gestionnaire du site


def test_la_cloture_du_robot_arrete_le_suivi(session, suivi):
    _, _, ligne = suivi
    faux = Faux([_commentaire(5, "<!-- coprofirst:cloture -->")])
    dialogue.relayer(session, MAINTENANT, **faux.gestes())
    session.refresh(ligne)
    assert ligne.suivi_clos
    assert dialogue.relayer(session, MAINTENANT, **faux.gestes()) == (0, 0)


def test_un_ticket_disparu_arrete_le_suivi(session, suivi):
    ticket, auteur, ligne = suivi
    dialogue.relayer(session, MAINTENANT, **Faux([_commentaire(4, _question())]).gestes())
    apres = MAINTENANT + timedelta(hours=1)
    _repondre(session, ticket, auteur.id, "Profil", apres)

    def disparu(numero, corps):
        raise github.TicketDisparu("commentaire : ticket introuvable (HTTP 404)")

    dialogue.relayer(session, apres, lire=lambda d: [], commenter=disparu, clore=lambda n: None)
    session.refresh(ligne)
    assert ligne.suivi_clos


def test_un_ticket_purge_ne_se_suit_plus_sans_appeler_github(session, suivi):
    _, _, ligne = suivi
    faux = Faux()
    plus_tard = MAINTENANT + timedelta(days=CONSERVATION_JOURS + 1)
    assert dialogue.relayer(session, plus_tard, **faux.gestes()) == (0, 0)
    assert faux.lectures == 0
    session.refresh(ligne)
    assert ligne.suivi_clos


def test_le_dialogue_part_avec_l_affaire(session, suivi):
    ticket, _, ligne = suivi
    dialogue.prendre_en_charge(session, ligne, MAINTENANT)
    session.commit()
    file.oublier(session, ticket.id)
    session.commit()
    assert session.exec(select(RemonteeMessage)).all() == []
    assert session.exec(select(RemonteeBug)).all() == []


# ── Le transport ────────────────────────────────────────────────────────────

JETON = "/app/installations/456/access_tokens"


def test_les_commentaires_se_lisent_pour_tout_le_depot(cle_rsa):
    vues: list[httpx.Request] = []
    brut = {
        "id": 7,
        "issue_url": f"https://api.github.com/repos/{github.DEPOT}/issues/42",
        "body": "corps",
        "author_association": "OWNER",
        "user": {"login": "editeur"},
    }
    client = _client(
        {
            JETON: httpx.Response(201, json={"token": "j"}),
            f"/repos/{github.DEPOT}/issues/comments": httpx.Response(200, json=[brut]),
        },
        vues,
    )
    (c,) = github.commentaires_depuis(MAINTENANT, client=client)
    assert c == github.Commentaire(7, 42, "corps", "OWNER", "editeur")
    assert vues[1].url.params["since"].endswith("Z")


def test_commenter_et_clore(cle_rsa):
    vues: list[httpx.Request] = []
    client = _client(
        {
            JETON: httpx.Response(201, json={"token": "j"}),
            f"/repos/{github.DEPOT}/issues/42/comments": httpx.Response(201, json={"id": 77}),
            f"/repos/{github.DEPOT}/issues/42": httpx.Response(200, json={}),
        },
        vues,
    )
    assert github.commenter(42, "texte", client=client) == 77
    github.clore(42, client=client)
    assert json.loads(vues[-1].content) == {"state": "closed", "state_reason": "not_planned"}


def test_un_ticket_disparu_se_dit(cle_rsa):
    client = _client(
        {
            JETON: httpx.Response(201, json={"token": "j"}),
            f"/repos/{github.DEPOT}/issues/42/comments": httpx.Response(410, json={}),
        },
        [],
    )
    with pytest.raises(github.TicketDisparu, match=r"HTTP 410"):
        github.commenter(42, "texte", client=client)
