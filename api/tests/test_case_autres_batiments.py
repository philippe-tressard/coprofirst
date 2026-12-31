"""La case courriel « Des autres bâtiments » : l'écran dit vrai, l'envoi ne bouge pas (#4133).

Le 26/12/2026, le profil proposait à tous une case qui ne changeait rien pour un résident :
un document publié part sans dire son bâtiment, donc suit la PREMIÈRE case. La règle par
bâtiment a été écartée — au réglage par défaut, chacun aurait cessé de recevoir le PV d'AG
d'un autre bâtiment, qu'il reçoit. Trois choses sont tenues ici :

1. l'envoi d'un document d'un autre bâtiment, courriel et cloche, FIGÉ pour chaque réglage ;
2. le compte où la case a un effet, servi à son titulaire (`regle_autres_batiments_mail`) ;
3. tout envoi soumis au profil dit son bâtiment, ou porte ici sa raison.
"""

from __future__ import annotations

import ast
import asyncio
import json

import pytest
from fastapi import BackgroundTasks
from sqlmodel import select

import app.utils.email as module_email
from app.models.core import (
    CategorieDocument,
    Document,
    GenreCivilite,
    MembreCS,
    Notification,
    ProfilAccesDocument,
    StatutUtilisateur,
)
from app.routers.documents_publication import notifier_document_publie
from app.utils.destinataires import autres_batiments_a_un_effet, membres_cs_notifiables
from app.utils.lecture_utilisateur import construire_user_read
from tests.aides_base import compte
from tests.aides_sources import modules_app
from tests.conftest import poser_quatre_batiments


@pytest.fixture()
def batiments(session) -> list[int]:
    """Les quatre bâtiments, dans la base du test : celle où l'envoi se joue."""
    return poser_quatre_batiments(session)


# ── 1. L'envoi d'un document d'un autre bâtiment, figé ─────────────────────────

#: Les lecteurs d'un PV d'AG : le document se lit par eux, d'où qu'il vienne.
LECTEURS = {
    "copropriétaire résident": {"statut": StatutUtilisateur.copropriétaire_résident},
    "copropriétaire bailleur": {"statut": StatutUtilisateur.copropriétaire_bailleur},
    "locataire": {"statut": StatutUtilisateur.locataire},
    "syndic": {"statut": StatutUtilisateur.syndic},
    "conseil": {"roles_json": "résident,conseil_syndical"},
}


@pytest.fixture()
def remis(monkeypatch) -> list[str]:
    """Les adresses que l'envoi unitaire remet au transport — rien ne part vraiment."""
    adresses: list[str] = []

    async def _transport(code, context, session, *, to, **_):
        adresses.extend(to)
        return True

    monkeypatch.setattr(module_email, "envoi_actif", lambda _s: True)
    monkeypatch.setattr(module_email, "_envoyer_modele", _transport)
    return adresses


def _publier(session, batiments, remis, lecteur, reglage) -> tuple[bool, bool]:
    """(courriel, cloche) — un document du bâtiment 2 publié, son lecteur habitant le 1."""
    profil = ProfilAccesDocument(
        code="essai_4133",
        libelle="Essai",
        roles_autorises=json.dumps([valeur.value for valeur in StatutUtilisateur]),
    )
    session.add(profil)
    session.flush()
    categorie = CategorieDocument(code="essai_4133", libelle="Essai", profil_acces_id=profil.id)
    session.add(categorie)
    session.flush()
    auteur = compte(session, roles_json="résident,conseil_syndical", prefixe="auteur")
    lui = compte(
        session,
        prefixe="lecteur",
        batiment_id=batiments[0],
        preferences_notifications=json.dumps(reglage),
        **lecteur,
    )
    doc = Document(
        titre="PV d'AG",
        fichier_nom="pv.pdf",
        fichier_cle="documents/pv.pdf",
        mime_type="application/pdf",
        taille_octets=1,
        categorie_id=categorie.id,
        publie_par_id=auteur.id,
        batiments_ids_json=json.dumps([batiments[1]]),
    )
    session.add(doc)
    session.commit()

    taches = BackgroundTasks()
    notifier_document_publie(doc, auteur, taches, session)
    envois = [t.kwargs for t in taches.tasks if t.kwargs["destinataire_id"] == lui.id]
    assert len(envois) == 1, "le courriel se programme une fois, le profil décide à l'envoi"
    sonnee = session.exec(
        select(Notification).where(
            Notification.destinataire_id == lui.id, Notification.type == "document"
        )
    ).first()
    #  La vraie fonction d'envoi, avec les arguments du routeur : c'est elle qui décide.
    asyncio.run(module_email.send_email(**{**envois[0], "session": session}))
    return remis == [lui.email], sonnee is not None


@pytest.mark.parametrize("autres", [True, False])
@pytest.mark.parametrize("mien", [True, False])
@pytest.mark.parametrize("profil", LECTEURS)
def test_le_document_d_un_autre_batiment_suit_la_premiere_case(
    session, batiments, remis, profil, mien, autres
):
    """Personne ne cesse ni ne commence à le recevoir : changer cela serait un choix."""
    reglage = {
        "mon_batiment_mail": mien,
        "autres_batiments_mail": autres,
        "mon_batiment_app": mien,
        "autres_batiments_app": autres,
    }
    assert _publier(session, batiments, remis, LECTEURS[profil], reglage) == (mien, mien)


@pytest.mark.parametrize("profil", LECTEURS)
def test_au_reglage_par_defaut_il_est_recu(session, batiments, remis, profil):
    assert _publier(session, batiments, remis, LECTEURS[profil], {}) == (True, True)


# ── 2. Le compte où la case a un effet ────────────────────────────────────────


def test_la_case_a_un_effet_pour_qui_recoit_les_nouveaux_dossiers(session, batiments):
    """La même population que l'envoi qui lit la case, jamais une seconde définition."""
    conseiller = compte(session, roles_json="résident,conseil_syndical")
    session.add(
        MembreCS(
            genre=GenreCivilite.mme,
            prenom="A",
            nom="B",
            user_id=conseiller.id,
            batiment_id=batiments[0],
        )
    )
    autres = [
        compte(session, prefixe=f"autre{i}", **champs)
        for i, champs in enumerate([*LECTEURS.values(), {"roles_json": "résident,admin"}])
    ]
    session.commit()

    servis = {uid for uid, _ in membres_cs_notifiables(session)}
    for u in [conseiller, *autres]:
        assert autres_batiments_a_un_effet(session, u.id) is (u.id in servis)
        assert construire_user_read(u, session).regle_autres_batiments_mail is (u.id in servis)
    assert conseiller.id in servis
    assert autres_batiments_a_un_effet(session, None) is False


# ── 3. Tout envoi soumis au profil dit son bâtiment, ou sa raison ──────────────

#: `(module, fonction)` → pourquoi l'envoi suit la première case sans dire de bâtiment.
SANS_BATIMENT: dict[tuple[str, str], str] = {
    ("utils/vente_avis.py", "_ecrire"): "la vente d'un lot : ce qui lui arrive, à lui",
    ("utils/sortie_avis.py", "_dire"): "la fin de sa propre location, ou son annulation (#4132)",
    ("routers/documents_publication.py", "notifier_document_publie"): (
        "un document part à qui peut le lire ; l'écran le dit (#4133, règle figée plus haut)"
    ),
    ("routers/acces/demandes.py", "envoyer_la_liste"): "ses propres badges, à vérifier (#4370)",
    ("routers/acces/demandes.py", "geste"): "l'avancée de sa propre demande de badge",
    ("utils/demandes_acces/gestes.py", "dire_la_decision"): "la réponse à sa demande de badge",
    ("utils/demandes_acces/recap.py", "envoyer"): "ses propres badges, la demande terminée",
    ("routers/tickets/messages.py", "_prevenir"): "un échange auquel il participe",
    ("routers/tickets/notifier_auteur.py", "_notifier_auteur"): "la vie de son propre dossier",
    ("utils/fusion_affaires.py", "prevenir_auteurs"): "la vie de son propre dossier",
    ("utils/reponses.py", "notifier_nouvelle_reponse"): "une réponse à ce qu'il a publié",
    ("utils/reponses.py", "notifier_votants_idee"): "une idée qu'il a soutenue",
    ("utils/courriel_arrivee.py", "envoyer"): "son arrivée, ou celle que son bâtiment accueille",
    ("utils/demandes_acces/creation.py", "_prevenir_le_conseil"): (
        "une décision attendue de tout le conseil"
    ),
    ("utils/synthese_affaire/production.py", "envoyer_avis"): "une relecture attendue du conseil",
    ("utils/points_conseil_expedition.py", "expedier"): "le compte rendu d'un point où il était",
    ("routers/annonces_hall_courriels.py", "_envoyer_email_annonce"): "désignés par la Diffusion",
    ("routers/sondages/crud.py", "create_sondage"): "désignés par la Diffusion (#2006)",
    ("routers/tickets/courriels.py", "envoyer_email_syndic_cs"): "désignés par la Diffusion",
    ("routers/tickets/relance.py", "envoyer_relance_syndic"): "désignés : le syndic, le conseil",
}

#: Les envois qui DISENT leur bâtiment, donc où la seconde case pourrait compter — et pourquoi
#: elle reste sans effet hors du conseil (`destinataires.autres_batiments_a_un_effet`).
AVEC_BATIMENT: dict[tuple[str, str], str] = {
    ("routers/tickets/arrivee.py", "_envoyer_email_cs_creation"): (
        "le nouveau dossier, à `membres_cs_notifiables` : LE courriel que la case règle"
    ),
    ("routers/tickets/actualite.py", "_ecrire_au_syndic_et_au_cs"): (
        "syndic et conseil DÉSIGNÉS (#2006), ou la copie à une adresse sans compte"
    ),
}

ENVOIS = {"send_email", "_send_email", "send_email_group"}


def _nom(noeud: ast.expr) -> str:
    return getattr(noeud, "id", getattr(noeud, "attr", ""))


def _envois_au_profil(arbre: ast.AST) -> list[tuple[str, bool]]:
    """`(fonction, dit son bâtiment)` de chaque envoi que le profil peut écarter — appel direct
    ou confié à une tâche de fond. Un envoi groupé l'est toujours ; un envoi seul, quand il
    nomme son compte."""
    trouves = []
    for f in ast.walk(arbre):
        if not isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        for appel in (n for n in ast.walk(f) if isinstance(n, ast.Call)):
            envoi = ({_nom(appel.func)} | {_nom(a) for a in appel.args}) & ENVOIS
            nommes = {k.arg for k in appel.keywords}
            if "send_email_group" in envoi or (envoi and "destinataire_id" in nommes):
                trouves.append((f.name, "batiments_concernes" in nommes))
    return trouves


def test_chaque_envoi_soumis_au_profil_dit_son_batiment_ou_sa_raison():
    muets, disent = set(), set()
    for m in modules_app():
        if m.rel.startswith("utils/email/"):
            continue
        for fonction, dit in _envois_au_profil(m.arbre):
            (disent if dit else muets).add((m.rel, fonction))
    assert disent == set(AVEC_BATIMENT), (
        "un envoi de plus dit son bâtiment : s'il part à un résident, la case « Des autres "
        "bâtiments » a un effet pour lui — étendre `destinataires.autres_batiments_a_un_effet`, "
        "puis déclarer l'envoi dans AVEC_BATIMENT"
    )
    assert muets == set(SANS_BATIMENT), (
        "un envoi au profil d'un compte passe `batiments_concernes`, ou s'ajoute à "
        "SANS_BATIMENT avec sa raison (et une entrée qui ne sert plus se retire)"
    )


def test_le_releve_voit_un_envoi_muet():
    source = "def f(t):\n    t.add_task(send_email, code='x', destinataire_id=1)\n"
    assert _envois_au_profil(ast.parse(source)) == [("f", False)]
