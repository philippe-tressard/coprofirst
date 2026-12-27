"""Un nom changé par la personne s'affiche, mais ne la rapproche de rien avant confirmation.

Le garde-fou lit le code : un rapprochement qui comparerait `compte.nom` au lieu du nom validé
(`utils/nom_valide`) rouvrirait la règle en silence.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from sqlmodel import Session, select

from app.models.core import (
    ConfigSite,
    LotImport,
    Notification,
    RoleUtilisateur,
    StatutLotImport,
    StatutUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
)
from app.utils.nom_valide import ancien_nom, changer_son_nom, cles_de, nom_de
from app.utils.resolution_lots import rapprocher_imports, resoudre_imports
from tests.aides_base import compte
from tests.aides_http import client_http
from tests.aides_location import lot_neuf, rattacher_au_lot
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

APP = Path(__file__).resolve().parents[1] / "app"


def _personne() -> Utilisateur:
    return Utilisateur(nom="PERRIN", prenom="Jean", email="jean@exemple.test")


@pytest.mark.parametrize(
    ("nom", "prenom", "garde"),
    [
        ("DURAND", None, True),
        (None, "Anne", True),
        ("Perrin", "JEAN", False),
        ("PERRIN", "Jean", False),
        (None, None, False),
    ],
)
def test_seul_un_autre_nom_garde_l_ancien(nom, prenom, garde):
    u = _personne()
    changer_son_nom(u, nom, prenom)
    assert (u.nom, u.prenom) == (nom or "PERRIN", prenom or "Jean")
    assert (ancien_nom(u) is not None) is garde
    if garde:
        assert nom_de(u) == ("PERRIN", "Jean")


def test_deux_changements_gardent_le_premier_et_le_retour_l_efface():
    u = _personne()
    changer_son_nom(u, "DURAND", None)
    changer_son_nom(u, "MARTIN", "Paul")
    assert nom_de(u) == ("PERRIN", "Jean") and ancien_nom(u) == "Jean PERRIN"
    changer_son_nom(u, "PERRIN", "Jean")
    assert ancien_nom(u) is None and cles_de(u) == cles_de(_personne())


def _lots_de(moteur, ident: int) -> int:
    """Rejoue l'import comme le fait l'administration, et compte les lots de ce compte."""
    with Session(moteur) as s:
        rapprocher_imports(s)
        s.flush()
        resoudre_imports(s)
        s.commit()
        return len(s.exec(select(UserLot).where(UserLot.user_id == ident)).all())


def test_de_son_profil_a_la_confirmation(moteur):
    http, ident = client_http(moteur, RoleUtilisateur.propriétaire)
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    with Session(moteur) as s:
        u = s.get(Utilisateur, ident)
        u.nom, u.prenom = "PERRIN", "Jean"
        u.statut = StatutUtilisateur.copropriétaire_résident
        s.add_all([u, LotImport(numero="12", type_raw="AP", nom_coproprietaire="DURAND Anne")])
        s.commit()

    servi = http.patch("/auth/me", json={"nom": "Durand", "prenom": "Anne"})
    assert servi.status_code == 200 and servi.json()["nom_affiche"] == "Anne DURAND"
    assert _lots_de(moteur, ident) == 0

    def fiche():
        return next(c for c in admin.get("/admin/utilisateurs").json() if c["id"] == ident)

    assert fiche()["ancien_nom"] == "Jean PERRIN"
    #  La fiche renvoie le nom qu'elle affiche, même pour un téléphone : ce n'est pas une réponse.
    corps = {"nom": "DURAND", "prenom": "Anne", "telephone": "0102030405"}
    assert admin.patch(f"/admin/utilisateurs/{ident}", json=corps).status_code == 200
    assert fiche()["ancien_nom"] == "Jean PERRIN"
    r = admin.patch(f"/admin/utilisateurs/{ident}", json={"nom_confirme": True})
    assert r.status_code == 200, r.text
    assert fiche()["ancien_nom"] is None
    assert _lots_de(moteur, ident) == 1


def test_le_gestionnaire_l_apprend_une_fois(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    _, admin = client_http(moteur, RoleUtilisateur.admin)
    with Session(moteur) as s:
        s.add(ConfigSite(cle="site_manager_user_id", valeur=str(admin)))
        s.commit()
    for nom in ("Durand", "Martin", "Martin"):
        assert http.patch("/auth/me", json={"nom": nom}).status_code == 200
    with Session(moteur) as s:
        titres = [n.titre for n in s.exec(select(Notification)) if n.destinataire_id == admin]
    assert titres == ["Un compte a changé de nom"]


def test_un_lien_reste_quand_le_fichier_prend_le_nouveau_nom(moteur):
    """Personne ne perd son lot parce que le syndic a connu son nouveau nom avant l'administration."""
    with Session(moteur) as s:
        u = compte(s, prefixe="nouveau", nom="PERRIN", prenom="Jeanne")
        lot = lot_neuf(s, "12")
        rattacher_au_lot(s, u, lot, TypeLien.propriétaire)
        changer_son_nom(u, "DURAND", None)
        ligne = LotImport(
            numero="12",
            type_raw="AP",
            nom_coproprietaire="DURAND Jeanne",
            lot_id=lot.id,
            statut=StatutLotImport.utilisateur_lie,
            utilisateurs_json=json.dumps([{"user_id": u.id, "type_lien": "propriétaire"}]),
        )
        s.add_all([u, ligne])
        s.commit()
        resoudre_imports(s)
        s.commit()
        assert s.exec(select(UserLot).where(UserLot.user_id == u.id)).one().actif
        assert ligne.statut == StatutLotImport.lot_lie  # la ligne attend le conseil


#: Qui écrit le nom d'un compte : la porte, et l'administration, qui le valide du même geste.
ECRIVAINS = {"utils/nom_valide.py", "routers/admin/utilisateurs.py"}


def test_le_nom_d_un_compte_ne_s_ecrit_que_par_la_porte():
    """L'affectation directe et la boucle `setattr`, sur une variable qui porte un compte."""
    comptes = {"user", "compte", "utilisateur", "current_user", "u", "moi", "cible", "locataire"}
    ecrit = set()
    for fichier in APP.rglob("*.py"):
        for n in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            cibles = n.targets if isinstance(n, ast.Assign) else []
            direct = any(
                isinstance(c, ast.Attribute)
                and c.attr in ("nom", "prenom")
                and ast.unparse(c.value) in comptes
                for cible in cibles
                for c in ast.walk(cible)
            )
            boucle = (
                isinstance(n, ast.Call)
                and getattr(n.func, "id", "") == "setattr"
                and ast.unparse(n.args[0]) in comptes
            )
            if direct or boucle:
                ecrit.add(fichier.relative_to(APP).as_posix())
    assert ecrit == ECRIVAINS, "changer un nom passe par `nom_valide.changer_son_nom`"


def test_l_administration_qui_corrige_un_nom_le_valide(moteur):
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    with Session(moteur) as s:
        u = compte(s, prefixe="corrige", nom="PERRIN", prenom="Jean")
        changer_son_nom(u, "DURAND", None)
        s.add(u)
        s.commit()
        ident = u.id
    assert admin.patch(f"/admin/utilisateurs/{ident}", json={"nom": "Martin"}).status_code == 200
    with Session(moteur) as s:
        assert nom_de(s.get(Utilisateur, ident)) == ("MARTIN", "Jean")


def test_la_validation_du_conseil_retient_le_nom_affiche(moteur):
    cs, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        u = compte(s, prefixe="attente", nom="PERRIN", prenom="Jean", actif=False)
        u.nom_valide, u.prenom_valide = "MARTIN", "Paul"
        s.add(u)
        s.commit()
        ident = u.id
    assert cs.post(f"/admin/comptes/{ident}/traiter", json={"action": "valider"}).status_code == 200
    with Session(moteur) as s:
        assert ancien_nom(s.get(Utilisateur, ident)) is None


COMPARAISONS = {"_cle_de_nom", "_user_keys", "nomme_la_personne", "cle_de_personne"}

#: (fichier, ce dont le nom est lu) → pourquoi ce n'est pas le nom d'un compte à rapprocher.
DECLARES = {
    ("routers/admin/fiches_sans_compte.py", "u"): "une fiche montre au conseil les comptes du même "
    "nom affiché : rien ne se rattache",
    ("routers/admin/fiches_sans_compte.py", "p"): "une personne sans compte",
    ("routers/admin/fiches_sans_compte.py", "mentions[0]"): "une personne sans compte",
    ("routers/admin/fiches_annuaire.py", "mention"): "une personne sans compte",
    ("utils/liaison_annuaire.py", "membre"): "un membre du conseil ou du syndic",
    ("utils/annuaire.py", "ancien"): "un membre du conseil ou du syndic",
    ("utils/annuaire.py", "entree"): "un membre du conseil ou du syndic",
    ("utils/vente_depuis_fichier.py", "a"): "un acheteur sans compte",
    ("utils/vente_acheteurs.py", "partie"): "un acheteur sans compte",
    ("utils/resolution_lots.py", "compte"): "garder un lien déjà posé : la ligne attend le conseil",
    ("utils/bienvenue_locataire.py", "user"): "un accueil déjà fait : il tait une annonce",
}


def test_aucun_rapprochement_ne_lit_le_nom_affiche_d_un_compte():
    """Ne voit pas un nom passé en argument à une aide : `auto_match_service.count_lots_for_user`
    compte pour l'écran du conseil les lots d'un compte EN ATTENTE, dont le nom affiché est le bon."""
    lus = set()
    for fichier in APP.rglob("*.py"):
        rel = fichier.relative_to(APP).as_posix()
        for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
            if not (isinstance(noeud, ast.Call) and getattr(noeud.func, "id", "") in COMPARAISONS):
                continue
            for arg in noeud.args:
                for n in ast.walk(arg):
                    if isinstance(n, ast.Attribute) and n.attr in ("nom", "prenom"):
                        lus.add((rel, ast.unparse(n.value)))
    assert lus - set(DECLARES) == set(), "passer par `nom_valide.nom_de`, `cle_de` ou `cles_de`"
    assert set(DECLARES) - lus == set(), "déclarations qui ne servent plus"
