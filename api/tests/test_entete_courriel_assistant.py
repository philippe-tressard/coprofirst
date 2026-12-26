"""L'assistant lit des rôles en tête d'un courriel versé, jamais un nom (#4137, 26/12/2026).

Les trois envois (synthèse, résumé, fusion) composent leur vrai message, sur un dossier
dont la description ET le fil portent chacun une ligne « Mail reçu de X, transféré par Y ».

La fin relie ces envois aux phrases de la politique de confidentialité, acceptées mot pour mot
le 26/12/2026 (#3303) : un envoi qui change rend la phrase fausse, et le test échoue.
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest

from app.models.affaires_liees import AffaireLiee
from app.models.prestataires import Prestataire
from app.models.tickets import CategorieTicket, Ticket, TicketEvolution
from app.routers.tickets.commun import STATUT_LABELS
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_assistant import RESUME_EXACT, SYNTHESE_EXACTE
from app.utils import horloge
from app.utils.categories_ticket import libelle_categorie
from app.utils.entete_courriel import DEBUT_DE_L_ENTETE
from app.utils.noms import QUALITE_SYNDIC
from app.utils.reponse_courriel import contenu_de_la_suite
from app.utils.synthese_affaire.production import peut_etre_produite
from app.utils.ticket_arrivant import corps_demarches
from tests.aides_base import compte
from tests.aides_courriel import _evolutions, scene  # noqa: F401 — `scene` est une fixture

_ENVOI = datetime(2026, 9, 12, 8, 20)
_CORPS = "La girafe de Zoé Sorel est rouge."


def _synthese(session, ticket):
    from app.utils.synthese_affaire.rassemblement import construire_message, metriques_de

    ticket.statut, ticket.ferme_le = "résolu", horloge.maintenant()
    met = metriques_de(session, ticket, ticket.ferme_le)
    return construire_message(session, ticket, met, STATUT_LABELS)


def _resume(session, ticket):
    from app.utils.suivi_affaires.resumes import message_du_releve

    a = SimpleNamespace(
        id=ticket.id,
        numero=ticket.numero,
        libelle_categorie="Panne",
        perimetre="",
        titre=ticket.titre,
        ouverte_le=ticket.cree_le,
        age_jours=1,
        libelle_statut="Ouvert",
        descriptif="le descriptif de l'écran, avec ses noms",
    )
    releve = SimpleNamespace(jour=horloge.aujourd_hui(), affaires=[a])
    return message_du_releve(session, releve)


def _fusion(session, ticket):
    from app.utils.fusion_en_cours_ia import _consigne_et_message

    return _consigne_et_message(session, [ticket])[1]


@pytest.fixture(params=[_synthese, _resume, _fusion], ids=["synthèse", "résumé", "fusion"])
def envoi(request, monkeypatch):
    monkeypatch.setattr(
        "app.utils.llm.config_llm", lambda *_a, **_k: SimpleNamespace(pret=True, prompt="P")
    )
    return request.param


def _suite(session, ticket, expediteur, *, auteur=None, par=None, texte=_CORPS, **champs):
    session.add(
        TicketEvolution(
            ticket_id=ticket.id,
            type="commentaire",
            contenu=contenu_de_la_suite(expediteur, "", _ENVOI, texte, par),
            auteur_id=auteur.id if auteur else None,
            cree_le=_ENVOI,
            **champs,
        )
    )
    session.commit()


def test_aucun_nom_dans_l_en_tete_et_le_corps_tel_quel(scene, envoi):
    session, ticket, _syndic, cs = scene
    camille = compte(session, prefixe="camille", prenom="Camille", nom="Roussel")
    ticket.description = contenu_de_la_suite(
        "Alix Mercier <a@exemple.test>", "", _ENVOI, _CORPS, "C S"
    )
    session.add(ticket)
    _suite(session, ticket, "Roussel Camille <c@exemple.test>", auteur=cs, par="C S")
    _suite(session, ticket, "Camille R <c@exemple.test>", auteur=camille)
    _suite(session, ticket, "G S <g@syndic.test>", auteur=cs, par="C S")
    _suite(session, ticket, "Luc Perrin <l@syndic.test>", auteur_qualite=QUALITE_SYNDIC)
    avant = [e.contenu for e in _evolutions(session, ticket)]

    message = envoi(session, ticket)

    for nom in ("Mercier", "Roussel", "Camille", "C S", "G S", "Perrin", "de l'écran"):
        assert nom not in message, nom
    quand = "le 12 septembre 2026 à 10:20"
    par_cs = ", transféré par le conseil syndical"
    assert f"Mail reçu d'un correspondant extérieur {quand}{par_cs}" in message
    assert f"Suite (le conseil syndical) : Mail reçu d'un résident {quand}{par_cs}" in message
    assert f"Suite (un résident) : Mail reçu d'un résident {quand} La girafe" in message
    assert f"Mail reçu du syndic {quand}{par_cs}" in message
    assert f"Suite (le syndic) : Mail reçu du syndic {quand} La girafe" in message
    assert message.count(_CORPS) == 5, "ce que la personne a écrit part tel quel"
    #  En base, donc à l'écran, rien n'a changé.
    assert [e.contenu for e in _evolutions(session, ticket)] == avant
    assert "Alix Mercier" in ticket.description


def test_un_compte_supprime_se_dit_ancien_resident(scene, envoi):
    from app.utils.suppression_compte import supprimer_compte

    session, ticket, *_ = scene
    camille = compte(session, prefixe="camille", prenom="Camille", nom="Roussel")
    _suite(session, ticket, "Camille Roussel <c@exemple.test>", auteur=camille)
    supprimer_compte(session, camille.id)
    session.commit()
    session.expire_all()
    assert "Suite (un ancien résident) : Mail reçu d'un ancien résident le" in envoi(
        session, ticket
    )


def test_les_pieces_d_un_transfert_ne_pretent_pas_le_message_a_qui_a_transfere(scene, envoi):
    from app.utils.courriel_pieces_jointes import PIECES_SEULES

    session, ticket, _syndic, cs = scene
    _suite(session, ticket, "Alix Mercier <a@exemple.test>", auteur=cs, texte=PIECES_SEULES)
    assert "Mail reçu d'un correspondant extérieur le" in envoi(session, ticket)


# ── Ce que la politique de confidentialité en dit (#3303) ────────────────────

_POLITIQUE = DEFAULT_LEGAL["politique_confidentialite"]
_CONFIDENTIEL = "même confidentiel ou réservé au conseil syndical"


def test_les_textes_partent_tels_quels_noms_du_site_compris(scene, envoi):
    session, ticket, *_ = scene
    ticket.description = corps_demarches("Zoé Sorel", "", "", [])
    session.add(ticket)
    session.commit()
    assert "Zoé Sorel vient d'emménager" in envoi(session, ticket)

    entete = DEBUT_DE_L_ENTETE.removeprefix("<p><em>").strip()
    phrase = (
        "noms compris s'ils en portent, y compris ceux que le site rédige (l'arrivée d'un "
        f"résident, par exemple)\xa0; seule change la ligne «\xa0{entete} …\xa0», en tête d'un "
        "courriel\xa0: un rôle y remplace chaque nom"
    )
    #  Le résumé et la fusion partagent la leur ; la synthèse a la sienne.
    assert _POLITIQUE.count(phrase) == 2


def test_tout_dossier_clos_se_synthetise_sauf_un_bug():
    def clos(categorie):
        return Ticket(
            titre="t",
            description="d",
            categorie=categorie,
            statut="résolu",
            ferme_le=_ENVOI,
            confidentiel=True,
            reserve_perimetre=True,
        )

    exclues = [c for c in CategorieTicket if not peut_etre_produite(clos(c))]
    assert exclues == [CategorieTicket.bug]
    phrase = f"{_CONFIDENTIEL}, sauf un «\xa0{libelle_categorie(exclues[0])}\xa0»"
    assert phrase in SYNTHESE_EXACTE[0][1] and phrase in _POLITIQUE


def test_un_dossier_confidentiel_entre_au_resume_et_a_la_fusion(scene):
    from app.utils.fusion_en_cours import affaires_du_groupe
    from app.utils.suivi_affaires.releve import releve

    session, ticket, _syndic, cs = scene
    autre = Ticket(
        numero=f"{ticket.numero}-2",
        titre="Fuite, suite",
        description="…",
        categorie="panne",
        auteur_id=cs.id,
        confidentiel=True,
    )
    ticket.confidentiel = True
    session.add_all([ticket, autre])
    session.commit()
    session.add(AffaireLiee(affaire_id=ticket.id, liee_id=autre.id))
    session.commit()

    assert {ticket.id, autre.id} <= {a.id for a in releve(session, user=cs).affaires}
    ids = [ticket.id, autre.id]
    assert {t.id for t in affaires_du_groupe(session, ids)} == set(ids)
    assert f"{_CONFIDENTIEL}, est transmis" in RESUME_EXACT[0][1]
    assert RESUME_EXACT[0][1] in _POLITIQUE


def test_la_synthese_nomme_les_prestataires(scene):
    session, ticket, *_ = scene
    presta = Prestataire(nom="Ascenseurs Exemple", specialite="ascenseur")
    session.add(presta)
    session.commit()
    ticket.prestataire_id = presta.id
    assert "Ascenseurs Exemple" in _synthese(session, ticket)
    assert "Les prestataires du dossier sont nommés." in _POLITIQUE
