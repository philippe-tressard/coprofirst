"""Le lieu d'un contenu, CALCULÉ par son schéma, dans la langue du lecteur (#3534).

`AvecPerimetreLibelle.perimetre_libelle` — le badge 🔹 servi avec une petite annonce, une
idée, un sondage, une affiche de hall, un badge d'accès, une affaire du suivi — se calcule
à la sérialisation : il ne voit pas la requête. Il lit la langue que la lecture lui pose
(`schemas_libelles_langue`, `dans_la_langue`). Sans elle, le repli d'un nœud supprimé
(« Bât. 99 ») restait français pour tous ; un libellé de l'arbre, lui, reste tel qu'écrit
dans toutes les langues (#3518).

Chaque route est lue par HTTP, en français et en anglais : en français, le texte servi est
celui d'avant, au caractère près.
"""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from app.models.communaute import Idee, PetiteAnnonce, Sondage
from app.models.core import AnnonceHall, RoleUtilisateur, Vigik
from app.utils import horloge
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_suivi import affaire_ouverte

#: Un bâtiment qu'aucun arbre ne porte : le nœud supprimé, ou jamais créé.
ORPHELIN = json.dumps(["bat:99"])
REPLI = {"fr": "Bât. 99", "en": "Block 99"}
LANGUES = ["fr", "en"]


def _poser(moteur, objet) -> int:
    with Session(moteur) as s:
        s.add(objet)
        s.commit()
        return objet.id


def _lieu(http, chemin: str, ident: int) -> str:
    """Le `perimetre_libelle` de l'élément `ident` de la liste servie à `chemin`."""
    reponse = http.get(chemin)
    assert reponse.status_code == 200, reponse.text
    corps = reponse.json()
    lus = corps["affaires"] if isinstance(corps, dict) else corps
    trouves = [e["perimetre_libelle"] for e in lus if e["id"] == ident]
    assert trouves, f"{ident} manque à {chemin}"
    return trouves[0]


def _conseil(moteur, langue: str):
    return client_http(moteur, RoleUtilisateur.conseil_syndical, langue=langue)


# ── La Communauté : petites annonces, idées, sondages ──────────────────────────


@pytest.mark.parametrize("langue", LANGUES)
def test_une_petite_annonce_dit_le_repli_dans_la_langue(moteur, langue):
    http, moi = _conseil(moteur, langue)
    ident = _poser(
        moteur,
        PetiteAnnonce(titre="Vélo", description="…", auteur_id=moi, perimetre_cible=ORPHELIN),
    )
    assert _lieu(http, "/annonces", ident) == REPLI[langue]


@pytest.mark.parametrize("langue", LANGUES)
def test_une_idee_dit_le_repli_dans_la_langue(moteur, langue):
    http, moi = _conseil(moteur, langue)
    ident = _poser(
        moteur, Idee(titre="Composteur", description="…", auteur_id=moi, perimetre_cible=ORPHELIN)
    )
    assert _lieu(http, "/idees", ident) == REPLI[langue]


@pytest.mark.parametrize("langue", LANGUES)
def test_un_sondage_dit_le_repli_dans_la_langue(moteur, langue):
    http, moi = _conseil(moteur, langue)
    ident = _poser(moteur, Sondage(question="Peinture ?", auteur_id=moi, perimetre_cible=ORPHELIN))
    assert _lieu(http, "/sondages", ident) == REPLI[langue]


# ── L'affiche de hall, les badges d'accès, le suivi des affaires ───────────────


@pytest.mark.parametrize("langue", LANGUES)
def test_une_affiche_de_hall_dit_le_repli_dans_la_langue(moteur, langue):
    http, _ = _conseil(moteur, langue)
    affiche = AnnonceHall(
        titre="Eau coupée",
        message="<p>x</p>",
        envoye_le=horloge.maintenant(),
        perimetre_cible=ORPHELIN,
    )
    ident = _poser(moteur, affiche)
    assert _lieu(http, "/annonces-hall", ident) == REPLI[langue]


@pytest.mark.parametrize("langue", LANGUES)
def test_un_badge_du_parc_dit_le_repli_dans_la_langue(moteur, langue):
    http, moi = _conseil(moteur, langue)
    ident = _poser(moteur, Vigik(code="V-099", user_id=moi, perimetre_cible=ORPHELIN))
    assert _lieu(http, "/acces/admin/vigiks", ident) == REPLI[langue]


@pytest.mark.parametrize("langue", LANGUES)
def test_mon_badge_dit_le_repli_dans_la_langue(moteur, monkeypatch, langue):
    """Le porteur se déduit du lot (`acces_de`) : remplacé ici, pour ne lire que le rendu."""
    from app.routers.acces import resident

    http, moi = _conseil(moteur, langue)
    ident = _poser(moteur, Vigik(code="V-098", user_id=moi, perimetre_cible=ORPHELIN))
    monkeypatch.setattr(
        resident,
        "acces_de",
        lambda session, type_acces, _uid: [session.get(type_acces.modele, ident)],
    )
    assert _lieu(http, "/acces/mes-vigiks", ident) == REPLI[langue]


@pytest.mark.parametrize("langue", LANGUES)
def test_une_affaire_du_suivi_dit_le_repli_dans_la_langue(moteur, langue):
    ident = affaire_ouverte(moteur, "Porte du hall", jours=2, perimetre_cible=ORPHELIN)
    http, _ = _conseil(moteur, langue)
    assert _lieu(http, "/suivi-affaires", ident) == REPLI[langue]
