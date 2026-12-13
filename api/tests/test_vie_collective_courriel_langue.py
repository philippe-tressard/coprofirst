"""Les mots du code dans les courriels de la vie collective suivent la langue (#3322, (b)).

`reponse_communaute` dit « a répondu à votre annonce » et `idee_statut` « l'idée est
désormais Retenue ». Ces deux valeurs sont des textes du code, que l'appelant passe en
français (`rubrique_label="votre annonce"`, `_STATUT_NOTIF_LABELS`) : le courriel anglais
les montrait telles quelles. Elles se placent par `selon_langue(texte, …)`, et chacune doit
être au catalogue (`messages_api.json`, section `textes`) — sinon `texte` rend le français
sans un mot.
"""

from __future__ import annotations

import ast

from app.utils import messages_api
from tests.aides_sources import modules_app


def _rubriques_passees() -> set[str]:
    """Chaque `rubrique_label="…"` écrit par un appelant, dans `app/`."""
    vues: set[str] = set()
    for module in modules_app():
        for noeud in ast.walk(module.arbre):
            if isinstance(noeud, ast.Call):
                for mot in noeud.keywords:
                    if mot.arg == "rubrique_label" and isinstance(mot.value, ast.Constant):
                        vues.add(mot.value.value)
    return vues


def test_chaque_rubrique_et_chaque_statut_d_idee_sont_au_catalogue():
    from app.routers.idees import _STATUT_NOTIF_LABELS

    rubriques = _rubriques_passees()
    assert {"votre annonce", "votre idée", "votre sondage"} <= rubriques, "cas zéro"
    textes = messages_api.catalogue().textes
    absents = sorted((rubriques | set(_STATUT_NOTIF_LABELS.values())) - set(textes))
    assert not absents, f"au catalogue `textes` de messages_api.json : {absents}"


class _Taches:
    def __init__(self):
        self.envois: list[dict] = []

    def add_task(self, _fonction, *_args, **kwargs):
        self.envois.append(kwargs)


def test_la_reponse_et_le_statut_d_une_idee_se_disent_dans_la_langue_du_courriel(session):
    from app.utils.email.langue_envoi import resoudre
    from app.utils.reponses import notifier_nouvelle_reponse, notifier_votants_idee
    from tests.aides_base import compte

    createur, auteur = compte(session, prefixe="createur"), compte(session, prefixe="auteur")
    taches = _Taches()
    notifier_nouvelle_reponse(
        session,
        taches,
        createur_id=createur.id,
        auteur=auteur,
        rubrique_label="votre annonce",
        sujet="Vélo à donner",
        extrait="Toujours disponible ?",
        lien_path="/annonces",
    )
    notifier_votants_idee(
        session,
        taches,
        votant_ids=[createur.id],
        idee_titre="Un composteur",
        statut_label="Retenue",
    )
    reponse, idee = (e["context"] for e in taches.envois)
    assert resoudre(reponse, "fr")["reponse"]["rubrique_label"] == "votre annonce"
    assert resoudre(reponse, "en")["reponse"]["rubrique_label"] == "your listing"
    assert resoudre(idee, "fr")["idee"]["statut_label"] == "Retenue"
    assert resoudre(idee, "en")["idee"]["statut_label"] == "Adopted"
