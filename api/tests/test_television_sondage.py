"""Le détail d'un sondage lu par la TV d'un compte (#3390) — en lecture seule, sans personne.

La TV ouvre `GET /sondages/{sondage_id}` depuis #3182 : elle y recevait tout ce que reçoit le
téléphone, `mon_vote` (le vote du compte), les `commentaires` et les `reponses_libres` (du
texte écrit par des personnes) compris. Un écran du salon se lit de toute la pièce : la
portée « tv » RETIENT ces champs, et la règle vit dans la table des portées
(`auth/jetons_appareil.PORTEES["tv"].retenues`), appliquée par
`deps_appareil.projeter_pour_l_appareil` — jamais une condition dans le routeur.

Ce qui se lit ici est ce qui est REÇU (`standards/04` §14) :

- les résultats par option suivent la règle du site (`resultats_sondage_visibles`), sans
  règle propre à la TV : présents quand le téléphone les reçoit, absents sinon ;
- `mon_vote` est toujours nul, même quand le compte a voté ;
- ni `commentaires` ni `reponses_libres` — absents, et non vides : « aucun commentaire »
  serait une autre information, et fausse ;
- `auteur_id` est celui de `GET /sondages`, pour la TV comme pour le téléphone ;
- aucune écriture : voter (réponse libre comprise), commenter, supprimer, modifier,
  clôturer sont refusés au jeton de la TV, et la base n'a pas bougé ;
- chaque champ retenu existe dans la réponse du téléphone : une retenue qui ne retient plus
  rien est morte, et ce test échoue.

La déclaration dans la table, et le câblage de chaque route retenue sur la porte unique :
`test_retenues_appareil.py` ; la règle commune à toutes les routes de la TV (aucun vote,
aucun texte d'une personne, #3417) : `test_televisions.py`.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.main import app
from app.models.core import (
    CommentaireSondage,
    OptionSondage,
    RoleUtilisateur,
    Sondage,
    VoteSondage,
)
from app.utils import horloge
from tests.aides_appareils import jeton_de_tv
from tests.aides_base import compte, poser
from tests.aides_http import base_http, client_http

REFUS = (401, 403)


@pytest.fixture()
def moteur(batiments):
    with base_http() as m:
        yield m


def _tv(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _sondage(moteur, lecteur_id: int, *, resultats_publics: bool, clos: bool) -> int:
    """Un sondage d'un voisin, une option à réponse libre, le vote du lecteur et celui du
    voisin (avec sa réponse libre), et un commentaire du voisin."""
    with Session(moteur) as s:
        voisin = compte(s, prefixe="voisin").id
    cloture = horloge.maintenant() + timedelta(days=-1 if clos else 7)
    (sid,) = poser(
        moteur,
        Sondage(
            question="Fête des voisins ?",
            auteur_id=voisin,
            resultats_publics=resultats_publics,
            cloture_le=cloture,
        ),
    )
    oui, autre = poser(
        moteur,
        OptionSondage(sondage_id=sid, libelle="Oui", ordre=0),
        OptionSondage(sondage_id=sid, libelle="Autre", ordre=1, champ_libre=True),
    )
    poser(
        moteur,
        VoteSondage(sondage_id=sid, option_id=oui, user_id=lecteur_id),
        VoteSondage(sondage_id=sid, option_id=autre, user_id=voisin, reponse_libre="En juin"),
        CommentaireSondage(sondage_id=sid, auteur_id=voisin, contenu="Je m'occupe des tables"),
    )
    return sid


def _lus(moteur, role, **sondage) -> tuple[dict, dict, TestClient, int]:
    telephone, ident = client_http(moteur, role)
    sid = _sondage(moteur, ident, **sondage)
    tv = _tv(jeton_de_tv(moteur, telephone))
    attendu, recu = telephone.get(f"/sondages/{sid}"), tv.get(f"/sondages/{sid}")
    assert attendu.status_code == 200, attendu.text
    assert recu.status_code == 200, recu.text
    return attendu.json(), recu.json(), tv, sid


# ── Ce que la TV reçoit ─────────────────────────────────────────────────────


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_la_tv_ne_recoit_ni_le_vote_du_compte_ni_le_texte_des_personnes(moteur, role):
    telephone, tv, _, _ = _lus(moteur, role, resultats_publics=True, clos=False)
    #  Le téléphone reçoit tout : c'est ce qui rend la retenue observable.
    assert telephone["mon_vote"] is not None
    assert [c["contenu"] for c in telephone["commentaires"]] == ["Je m'occupe des tables"]
    assert telephone["options"][1]["reponses_libres"] == ["En juin"]
    #  La TV : `mon_vote` présent et nul, ni commentaires ni réponses libres.
    assert "mon_vote" in tv and tv["mon_vote"] is None, tv
    assert "commentaires" not in tv, tv
    assert all("reponses_libres" not in o for o in tv["options"]), tv["options"]


@pytest.mark.parametrize(
    "resultats_publics, clos, visibles",
    [(True, False, True), (False, False, False), (False, True, True)],
)
def test_les_resultats_suivent_la_regle_du_site(moteur, resultats_publics, clos, visibles):
    telephone, tv, _, _ = _lus(
        moteur, RoleUtilisateur.résident, resultats_publics=resultats_publics, clos=clos
    )
    assert tv["resultats_visibles"] is telephone["resultats_visibles"] is visibles
    for recu, attendu in zip(tv["options"], telephone["options"], strict=True):
        for champ in ("nb_votes", "part"):
            assert (champ in recu) is (champ in attendu) is visibles, (champ, recu)
            assert recu.get(champ) == attendu.get(champ)
    #  Hors des champs retenus, la TV reçoit exactement ce que reçoit le téléphone.
    sans_retenue = {"mon_vote", "commentaires"}
    assert {k: v for k, v in tv.items() if k not in sans_retenue | {"options"}} == {
        k: v for k, v in telephone.items() if k not in sans_retenue | {"options"}
    }


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_l_auteur_est_celui_de_la_liste(moteur, role):
    telephone, recu, tv, sid = _lus(moteur, role, resultats_publics=True, clos=False)
    (liste,) = [s for s in tv.get("/sondages").json() if s["id"] == sid]
    assert recu["auteur_id"] == liste["auteur_id"] == telephone["auteur_id"]
    #  Le conseil voit l'auteur ; un résident qui ne l'est pas, non (`auteur_servi`).
    assert (recu["auteur_id"] is not None) is (role is RoleUtilisateur.conseil_syndical)


# ── Ce que la TV ne fait pas ────────────────────────────────────────────────


def test_la_tv_n_ecrit_rien_sur_un_sondage(moteur):
    telephone, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    sid = _sondage(moteur, ident, resultats_publics=True, clos=False)
    tv = _tv(jeton_de_tv(moteur, telephone))
    with Session(moteur) as s:
        options = s.exec(select(OptionSondage).where(OptionSondage.sondage_id == sid)).all()
        (commentaire,) = s.exec(
            select(CommentaireSondage).where(CommentaireSondage.sondage_id == sid)
        ).all()
    libre = next(o.id for o in options if o.champ_libre)
    for methode, chemin, corps in (
        ("POST", f"/sondages/{sid}/voter", {"option_id": libre, "reponse_libre": "Juillet"}),
        ("POST", f"/sondages/{sid}/commenter", {"contenu": "Depuis la TV"}),
        ("DELETE", f"/sondages/{sid}/commentaires/{commentaire.id}", None),
        ("PATCH", f"/sondages/{sid}", {"question": "Depuis la TV ?"}),
        ("PATCH", f"/sondages/{sid}/cloturer", None),
        ("DELETE", f"/sondages/{sid}", None),
    ):
        r = tv.request(methode, chemin, json=corps)
        assert r.status_code in REFUS, (methode, chemin, r.status_code, r.text)
    with Session(moteur) as s:
        assert len(s.exec(select(VoteSondage).where(VoteSondage.sondage_id == sid)).all()) == 2
        assert [
            c.contenu
            for c in s.exec(
                select(CommentaireSondage).where(CommentaireSondage.sondage_id == sid)
            ).all()
        ] == ["Je m'occupe des tables"]
        sondage = s.get(Sondage, sid)
        assert sondage.question == "Fête des voisins ?" and not sondage.cloture_forcee
