"""L'historique d'une affaire dans un courriel se dit dans la langue servie (#3322).

Le courriel d'une affaire (`ticket_copie_auteur`, `ticket_syndic`) porte un tableau
d'historique : création, évolutions, liens. Ses libellés étaient composés en français
avant que la langue du courriel soit connue — un auteur réglé en anglais lisait
« Changement d'état : Ouvert → Chez le syndic » dans un courriel anglais. Ils se calculent
désormais au rendu (`selon_langue`), comme l'état d'une affaire dans `ticket_statut_change`
quand elle se clôt par une fusion.

Ce fichier rend le VRAI courriel, depuis le contexte que l'envoi compose, dans les deux
langues : le français est celui d'avant, à la lettre ; l'anglais n'a plus de français du
code ; ce qu'une personne a écrit (un commentaire) reste tel quel.
"""

from __future__ import annotations

from datetime import timedelta

from app.models.affaires_liees import AffaireLiee
from app.models.core import StatutTicket, Ticket, TicketEvolution
from app.models.exploitation import ModeleEmail
from app.routers.tickets.courriels import contexte_ticket_syndic
from app.routers.tickets.relance import _contexte_ticket as contexte_relance
from app.seed.emails import EMAIL_TEMPLATES
from app.utils import horloge
from app.utils.email import _contexte_rendu, composer_email
from app.utils.email.langue_envoi import resoudre
from tests.aides_base import compte
from tests.aides_hasard import marque_unique

COMMENTAIRE = "Le plombier passe lundi"


def _modele(code: str) -> ModeleEmail:
    _code, libelle, sujet, corps, _desactivable = next(t for t in EMAIL_TEMPLATES if t[0] == code)
    return ModeleEmail(code=code, libelle=libelle, sujet=sujet, corps_html=corps)


def _affaire(session, auteur, titre, *, cree_le) -> Ticket:
    t = Ticket(
        numero=f"TK-{marque_unique(6)}",
        titre=titre,
        description="…",
        categorie="panne",
        auteur_id=auteur.id,
        statut=StatutTicket.en_cours,
        cree_le=cree_le,
    )
    session.add(t)
    session.commit()
    session.refresh(t)
    return t


def _monde(session):
    """Une affaire passée chez le syndic, commentée, liée à une autre."""
    cs = compte(session, prefixe="cs", roles_json="conseil_syndical")
    maintenant = horloge.maintenant()
    jour = timedelta(days=1)
    affaire = _affaire(session, cs, "Fuite au 3e", cree_le=maintenant - 10 * jour)
    liee = _affaire(session, cs, "Tache au plafond", cree_le=maintenant - 8 * jour)
    petit, grand = sorted((affaire.id, liee.id))
    session.add(AffaireLiee(affaire_id=petit, liee_id=grand, cree_le=maintenant - 2 * jour))
    evolutions = [
        TicketEvolution(
            ticket_id=affaire.id,
            type="etat",
            ancien_statut="ouvert",
            nouveau_statut="en_cours",
            auteur_id=cs.id,
            cree_le=maintenant - 5 * jour,
        ),
        TicketEvolution(
            ticket_id=affaire.id,
            type="commentaire",
            contenu=COMMENTAIRE,
            auteur_id=cs.id,
            cree_le=maintenant - 4 * jour,
        ),
    ]
    session.add_all(evolutions)
    session.commit()
    return cs, affaire, liee, evolutions


def _courriel(session, ctx, langue: str) -> str:
    """Le courriel tel qu'il part : contexte complété par `_contexte_rendu`, comme l'envoi."""
    complet, site_nom, site_url, pied = _contexte_rendu(session, ctx)
    return composer_email(
        _modele("ticket_copie_auteur"),
        complet,
        site_nom=site_nom,
        site_url=site_url,
        email_footer=pied,
        langue=langue,
    )[1]


def test_l_historique_du_courriel_se_dit_dans_la_langue_servie(session):
    cs, affaire, liee, evolutions = _monde(session)
    ctx = contexte_ticket_syndic(affaire, cs, session, pieces_jointes=[], evolutions=evolutions)
    #  Une création (pas de commentaire en cours) : le tableau d'historique est rendu.
    ctx["is_commentaire"] = False

    francais = _courriel(session, ctx, "fr")
    for attendu in (
        "Création du ticket",
        "Changement d'état : Ouvert → Chez le syndic",
        f"Commentaire : {COMMENTAIRE}",
        f"Lié au dossier #{liee.numero} — {liee.titre}",
    ):
        assert attendu in francais.replace("&#39;", "'"), attendu

    anglais = _courriel(session, ctx, "en").replace("&#39;", "'")
    for attendu in (
        "Case opened",
        "Status change: Open → With the managing agent",
        f"Comment: {COMMENTAIRE}",  # le texte saisi reste dans sa langue
        f"Linked to case #{liee.numero} — {liee.titre}",
    ):
        assert attendu in anglais, attendu
    for francais_du_code in ("Création du ticket", "Changement d'état", "Lié au dossier"):
        assert francais_du_code not in anglais, francais_du_code


def test_la_date_d_une_ligne_suit_la_langue(session):
    cs, affaire, _liee, evolutions = _monde(session)
    ctx = contexte_ticket_syndic(affaire, cs, session, pieces_jointes=[], evolutions=evolutions)
    dates_fr = [h["date"] for h in resoudre(ctx["historique"], "fr")[1:]]
    dates_en = [h["date"] for h in resoudre(ctx["historique"], "en")[1:]]
    assert all(" à " in d for d in dates_fr), dates_fr
    assert all(" à " not in d for d in dates_en) and dates_en != dates_fr, dates_en


def test_l_historique_de_la_relance_se_dit_dans_la_langue_servie(session):
    _cs, affaire, _liee, _evolutions = _monde(session)
    historique = contexte_relance(session, affaire)["historique"]
    assert resoudre(historique, "fr")[0]["label"] == "Création du ticket (statut : Chez le syndic)"
    anglais = resoudre(historique, "en")
    assert anglais[0]["label"] == "Case opened (status: With the managing agent)"
    assert anglais[1]["label"] == "Status change: Open → With the managing agent"
    assert anglais[2]["label"] == "Co-owners' council comment"


def test_l_auteur_d_une_affaire_absorbee_lit_l_etat_dans_sa_langue(session):
    """La clôture par fusion prévient l'auteur par `ticket_statut_change`, comme le
    changement d'état ordinaire (`notifier_auteur`) : l'état se calcule au rendu."""
    from app.utils.fusion_affaires import prevenir_auteurs

    cs, affaire, _liee, _evolutions = _monde(session)
    auteur = compte(session, prefixe="auteur")
    affaire.auteur_id = auteur.id
    affaire.statut = "résolu"
    session.add(affaire)
    session.commit()

    class Taches:
        def __init__(self):
            self.envois = []

        def add_task(self, fonction, *args, **kwargs):
            self.envois.append(kwargs)

    taches = Taches()
    prevenir_auteurs(session, taches, [(affaire, "en_cours")], cs, courriel=True, deja=set())
    (envoi,) = [e for e in taches.envois if e.get("code") == "ticket_statut_change"]
    ticket = envoi["context"]["ticket"]
    assert resoudre(ticket, "fr")["statut"] == "Résolu"
    assert resoudre(ticket, "fr")["ancien_statut"] == "Chez le syndic"
    assert resoudre(ticket, "en")["ancien_statut"] == "With the managing agent"
    assert resoudre(ticket, "en")["statut"] != "Résolu"


def test_l_historique_se_rend_apres_la_fin_de_la_requete(session):
    """Le rendu a lieu dans une tâche de fond, la session de la requête close et ses
    objets expirés par le commit : une ligne ne garde aucun objet de la base, seulement
    ses valeurs (sinon `DetachedInstanceError`, et le courriel ne part pas)."""
    cs, affaire, _liee, evolutions = _monde(session)
    ctx = contexte_ticket_syndic(affaire, cs, session, pieces_jointes=[], evolutions=evolutions)
    relance = contexte_relance(session, affaire)["historique"]
    session.commit()
    session.expunge_all()
    labels = [h["label"] for h in resoudre(ctx["historique"], "en")]
    assert "Status change: Open → With the managing agent" in labels
    assert resoudre(relance, "en")[2]["label"] == "Co-owners' council comment"
