"""La cloche dans la langue de son destinataire (#3298).

Décision de Philippe du 09/12/2026 (#3291) : une notification se rédige dans la langue de
qui la reçoit, au moment où elle part. Les appelants écrivent en français, tels
qu'aujourd'hui ; `utils/cloche._poser` reconnaît le titre et le corps dans la section
`notifications` du catalogue (`utils/messages_api.json`) et les rend dans la langue du
compte (`langue.langue_des_envois` : son choix, sinon le français).

Ce que ce fichier tient :

1. chaque titre et corps que le CODE écrit (`sonner`, `sonner_systeme`, leurs relais) est
   au catalogue ; ce qui se calcule ailleurs — un contenu saisi, une valeur composée — se
   déclare, sous un plafond qui ne fait que baisser ;
2. la section est saine : mêmes valeurs `{…}` dans les deux langues, valeurs traduites
   prises dans le gabarit (le glossaire : `test_messages_api.py`, qui lit toutes les sections) ;
3. aucune régression : un compte qui n'a rien choisi reçoit la notification d'aujourd'hui,
   à l'octet ; un contenu saisi passe tel qu'écrit.
"""

from __future__ import annotations

import re

import pytest

from app.models.core import Notification, Utilisateur
from app.utils import cloche, messages_api
from app.utils.communaute import NOTIFICATION_BAN
from tests.aides_messages_api import textes_de_la_cloche

#: Les titres et corps que la cloche reçoit d'ailleurs que d'un littéral : le texte ne se
#: lit qu'à l'exécution. Un CONTENU SAISI (une description, un message, un motif écrit par
#: le conseil) reste dans sa langue — décision du 09/12/2026 ; le reste est une dette du
#: chantier (#3291), que la cloche traduit quand même si elle la reconnaît. Une entrée qui
#: ne sert plus fait échouer le test ; le plafond ne fait que baisser (`standards/05` §2).
DYNAMIQUES: dict[str, str] = {
    "utils/alerte_actualite.py:corps_de_l_alerte(suite, ticket.description, repli=repli)": (
        "contenu saisi : le début de l'actualité ou du dossier ; ses replis sont au catalogue (#4053)"
    ),
    "routers/admin/acces.py:body.motif_refus": "contenu saisi : le motif du refus",
    "routers/admin/comptes.py:body.motif": "contenu saisi : le motif du refus",
    "routers/admin/profils.py:body.motif_refus": "contenu saisi : le motif du refus",
    "routers/acces/resident.py:f'{nom_affiche(user.prenom, user.nom)} — {noms_du_lot[langue_des_envois(membre)]}'": (
        "le demandeur, et le nom du lot déjà composé dans la langue du destinataire (#3975)"
    ),
    "routers/acces/demandes.py:(body.motif or '').strip()": "contenu saisi : le motif du refus",
    "routers/acces/demandes.py:None": "aucun motif : le repli de la porte est au catalogue",
    "utils/demandes_acces/gestes.py:phrase_de_remise(session, commande, langue=LANGUE_PAR_DEFAUT)": (
        "les trois phrases de remise sont au catalogue, traduites entières (#4370)"
    ),
    "utils/demandes_acces/stock.py:phrases[langue_des_envois(membre)]": (
        "les lignes du stock, déjà dites dans la langue du destinataire (#4370)"
    ),
    "routers/avis.py:couper_au_mot(avis.titre, 200)": "contenu saisi : le titre de l'avis",
    "routers/documents_publication.py:doc.description": "contenu saisi : la description du document",
    "routers/documents_publication.py:doc.titre": "contenu saisi : le titre du document",
    "routers/tickets/arrivee.py:couper_au_mot(ticket.description, 200)": "contenu saisi : la description",
    "routers/tickets/courriels.py:couper_au_mot(ticket.description, 200)": "contenu saisi : la description",
    "routers/tickets/messages.py:couper_au_mot(contenu, 200)": "contenu saisi : le message",
    "routers/tickets/notifier_auteur.py:couper_au_mot(body.contenu, 200)": "contenu saisi : le message",
    "utils/reponses.py:couper_au_mot(extrait, 200)": "contenu saisi : la réponse",
    "utils/reponses.py:couper_au_mot(idee_titre, 200)": "contenu saisi : le titre de l'idée",
    "routers/signalements.py:f'{cible.libelle} — {couper_au_mot(motif, 150)}'": (
        "contenu saisi : l'objet signalé et le motif du signalement"
    ),
    "utils/alerte_actualite.py:f'⚡ {ticket.titre}'": "contenu saisi : le titre de l'actualité",
    "routers/admin/utilisateurs.py:notif_titre": "NOTIFICATION_BAN, lue ci-dessous",
    "routers/admin/utilisateurs.py:notif_corps": "NOTIFICATION_BAN, lue ci-dessous",
    "utils/courriel_transfert.py:motif_affaire_close(ticket.numero)": (
        "phrase de versement_transfert.motif_affaire_close, au catalogue (test ci-dessous)"
    ),
    "utils/courriel_transfert.py:_bilan(creee, ajoutees, len(deja), jointes)": (
        "dette : morceaux joints par « ; », restent en français"
    ),
    "routers/tickets/mise_a_jour.py:' ; '.join(changes)": (
        "dette : les changements, joints par « ; », écrits aussi au fil — restent en français"
    ),
    "routers/admin/arrivants.py:"
    "f'''<p>Bienvenue {escape(user.prenom)} ! Nous sommes heureux de vous accueillir dans "
    "notre résidence. Vous trouverez dans cette application toutes les informations "
    "pratiques : actualités, documents, contacts et services.</p><p><strong>Consignes de "
    "la copropriété</strong><br>Règlement intérieur, consignes de tri, modalités d'accès, "
    "stationnement et contacts utiles sont réunis dans votre fiche d'accueil : <a "
    'href="{FICHE_URL}" target="_blank" rel="noopener">consulter les consignes de la '
    "copropriété</a>.</p>''' + demarches_html": (
        "dette : l'accueil en HTML, composé avec les démarches — reste en français"
    ),
}

#: 21 depuis le 23/12/2026 (#3975) : la demande de badge quitte `TROP_COURTS`, où elle restait
#: en français ; son corps est composé dans la langue du destinataire. Aucune dette ajoutée.
#: 22 depuis le 25/12/2026 (#4053) : le corps d'une alerte ⚡, une phrase fixe, devient le
#: début de l'actualité, un contenu saisi. Aucune dette ajoutée.
PLAFOND_DYNAMIQUES = 26


@pytest.fixture(scope="module")
def textes():
    return textes_de_la_cloche()


def test_l_extraction_voit_la_cloche(textes):
    """Le contrôle lit-il encore quelque chose ? Un motif trop étroit serait vert à vide."""
    modules = {t.rel for t in textes}
    assert len(textes) >= 80 and len(modules) >= 25, (len(textes), len(modules))
    #  Un relais (`prevenir_gestionnaire`) est lu chez ses appelants.
    assert any(t.rel == "utils/rattachement_bailleur.py" and t.nature == "phrase" for t in textes)
    #  Un nom local se suit jusqu'à son littéral (`notif_titre = "…"`).
    assert any(t.texte == "Votre compte a été activé" for t in textes)


#: Les gabarits du code qui restent en français : trop courts pour être reconnus sans
#: risquer de traduire un contenu saisi (`test_la_section_est_saine`). Un corps de quelques
#: mots, dont les valeurs sont des données (un nom, un numéro, un code de badge).
TROP_COURTS: dict[str, str] = {
    "{code} — accès : {portee}.": "le code du badge et ses portes, des données",
}


def test_les_gabarits_trop_courts_servent_encore(textes):
    assert set(TROP_COURTS) <= {t.texte for t in textes}


def test_chaque_texte_ecrit_par_le_code_est_au_catalogue(textes):
    connus = messages_api.catalogue("notifications").par_phrase
    absents = sorted(
        {
            f"{t.rel}:{t.ligne} « {t.texte} »"
            for t in textes
            if t.nature != "dynamique" and t.texte not in TROP_COURTS
        }
        - {f"{t.rel}:{t.ligne} « {t.texte} »" for t in textes if t.texte in connus}
    )
    assert not absents, (
        "Titres ou corps de la cloche absents de la section `notifications` de "
        "utils/messages_api.json :\n  " + "\n  ".join(absents)
    )


def test_les_textes_dynamiques_sont_declares_sous_plafond(textes):
    trouves = {t.cle for t in textes if t.nature == "dynamique"}
    assert not trouves - set(DYNAMIQUES), (
        "À déclarer dans DYNAMIQUES (contenu saisi, ou dette) :\n  "
        + "\n  ".join(sorted(trouves - set(DYNAMIQUES)))
    )
    assert not set(DYNAMIQUES) - trouves, f"ne servent plus : {sorted(set(DYNAMIQUES) - trouves)}"
    assert len(DYNAMIQUES) <= PLAFOND_DYNAMIQUES


def test_les_textes_composes_ailleurs_sont_au_catalogue():
    from app.utils import alerte_actualite, alerte_dossier
    from app.utils.versement_transfert import motif_affaire_close

    connus = messages_api.catalogue("notifications")
    for module in (alerte_actualite, alerte_dossier):
        assert module.CORPS_DE_REPLI in connus.par_phrase
    for titre, corps in NOTIFICATION_BAN.values():
        assert titre in connus.par_phrase and corps in connus.par_phrase, titre
    assert messages_api.reconnaitre(motif_affaire_close(12), "notifications") is not None


_PARAMETRE = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


def test_la_section_est_saine():
    fautifs = []
    for m in messages_api.catalogue("notifications").messages:
        if sorted(_PARAMETRE.findall(m.francais)) != sorted(_PARAMETRE.findall(m.anglais)):
            fautifs.append(f"{m.code} : valeurs {{…}} différentes entre fr et en")
        if not set(m.traduits) <= set(_PARAMETRE.findall(m.francais)):
            fautifs.append(f"{m.code} : valeur traduite hors du gabarit")
        if _PARAMETRE.search(m.francais) and not _assez_ancre(m.francais):
            fautifs.append(f"{m.code} : un gabarit si court reconnaîtrait un contenu saisi")
    assert not fautifs, "\n".join(fautifs)


#: Un gabarit garde assez de lettres à lui : « {nom} — lot {numero} » reconnaîtrait
#: une description saisie (« Fuite — lot 12 ») et la traduirait (#3298).
_LETTRE = re.compile(r"[A-Za-zÀ-ÿ]")


def _assez_ancre(gabarit: str) -> bool:
    """Douze lettres à lui ; ou huit, s'il COMMENCE par un mot (« Commande {type} : … »)."""
    lettres = len(_LETTRE.findall(_PARAMETRE.sub("", gabarit)))
    return lettres >= 12 or (lettres >= 8 and bool(_LETTRE.match(gabarit)))


# ── 3. Le comportement ──────────────────────────────────────────────────────────


def test_en_francais_rien_ne_se_recompose():
    champs = {"titre": "Rôle ajouté", "corps": "Le rôle Admin vous a été attribué.", "type": "x"}
    assert cloche.rediger(champs, "fr") is champs


def test_un_contenu_saisi_ne_se_reconnait_pas_dans_un_gabarit():
    """Une description qui ressemble à un corps du code reste telle qu'écrite."""
    for saisi in ("Fuite — lot 12", "Porte — accès : hall.", "Rôle ajouté au planning"):
        assert cloche.rediger({"corps": saisi}, "en") == {"corps": saisi}


def test_en_anglais_le_code_se_traduit_et_le_saisi_reste():
    rendu = cloche.rediger(
        {
            "titre": "Le rôle Conseil syndical vous a été attribué.",
            "corps": "Une fuite au troisième étage",
            "type": "system",
        },
        "en",
    )
    assert rendu["titre"] == "You have been given the Co-owners' council role."
    assert rendu["corps"] == "Une fuite au troisième étage"
    assert rendu["type"] == "system"
    assert cloche.rediger({"titre": "Nouveau ticket : Fuite au 3e"}, "en") == {
        "titre": "New case: Fuite au 3e"
    }
    assert cloche.rediger({"titre": "Ticket #TK-1 — statut : Résolu"}, "en") == {
        "titre": "Case #TK-1 — status: Resolved"
    }


def test_les_redactions_d_un_titre():
    assert cloche.redactions("Bienvenue dans la résidence !") == {
        "Bienvenue dans la résidence !",
        "Welcome to the residence!",
    }


@pytest.mark.parametrize(
    ("choix", "attendu"),
    [(None, "Rôle ajouté"), ("fr", "Rôle ajouté"), ("en", "Role added")],
)
def test_la_notification_posee_suit_le_choix_du_compte(session, choix, attendu):
    """Un compte qui n'a rien choisi reçoit la notification d'aujourd'hui (#3291)."""
    from sqlmodel import select

    user = Utilisateur(
        nom="Ito", prenom="Reine", email=f"cloche-{choix}@exemple.test", langue=choix
    )
    session.add(user)
    session.commit()
    cloche.sonner_systeme(
        session, "compte", destinataire_id=user.id, type="system", titre="Rôle ajouté"
    )
    session.commit()
    posee = session.exec(select(Notification).where(Notification.destinataire_id == user.id)).one()
    assert posee.titre == attendu
