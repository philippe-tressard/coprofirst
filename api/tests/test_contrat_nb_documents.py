"""Le nombre de documents d'un contrat, servi sur `ContratRead` (#3483).

La capsule « 📄 N » d'une carte de contrat repliée se lisait par une requête par contrat
(`GET /documents?contrat_id=`) dans les trois clients. Le serveur sert ce nombre, et ce
fichier tient deux choses :

- **la sécurité** : le nombre est celui de la liste que le compte lirait, au document
  près — même sélection que `GET /documents` (`utils/selection_documents`), même porte de
  visibilité (`document_visible`). Un document que le compte ne lit pas n'y compte pas :
  le conseil ne lit pas un texte réservé à l'administration ; une pièce jointe d'affaire
  ou une annexe de fiche, que la liste écarte, n'y entrent pas ;
- **pas une lecture par contrat** : le nombre de requêtes de la liste des contrats est le
  même pour 2 et pour 10 contrats (`api-scaffold` §4).
"""

from __future__ import annotations

from collections import Counter

import pytest
from sqlmodel import Session, select

from app.models.copropriete import Copropriete
from app.models.core import (
    CategorieDocument,
    Document,
    ProfilAccesDocument,
    RoleUtilisateur,
    Ticket,
)
from app.models.prestataires import ContratEntretien, Prestataire
from tests.aides_base import requetes_emises
from tests.aides_http import base_http, client_http
from tests.aides_http import moteur_fixture  # noqa: F401 — la fixture `moteur`

#: Les rôles qui lisent les contrats (`require_cs_or_admin`).
LECTEURS = (RoleUtilisateur.admin, RoleUtilisateur.conseil_syndical)


def _categorie_reservee(s: Session) -> int:
    """Une catégorie que seule l'administration lit (`CATEGORIES_ADMIN_SEUL`)."""
    existante = s.exec(
        select(CategorieDocument).where(CategorieDocument.code == "texte_reglement")
    ).first()
    if existante:
        return existante.id
    profil = ProfilAccesDocument(code="admin_temoin", libelle="Témoin", roles_autorises="[]")
    s.add(profil)
    s.flush()
    categorie = CategorieDocument(
        code="texte_reglement", libelle="Texte du règlement", profil_acces_id=profil.id
    )
    s.add(categorie)
    s.flush()
    return categorie.id


def _contrats(s: Session, n: int) -> list[int]:
    copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
    presta = Prestataire(nom="Ascenseurs Témoin", specialite="ascenseur")
    s.add_all([copro, presta])
    s.flush()
    contrats = [
        ContratEntretien(copropriete_id=copro.id, prestataire_id=presta.id, libelle=f"C{i}")
        for i in range(n)
    ]
    s.add_all(contrats)
    s.flush()
    return [c.id for c in contrats]


def _document(s: Session, contrat_id: int, titre: str, **champs) -> None:
    s.add(Document(titre=titre, fichier_nom=f"{titre}.pdf", contrat_id=contrat_id, **champs))


def _peupler(moteur) -> tuple[int, int]:
    """Deux contrats : l'un porte quatre documents de quatre régimes, l'autre aucun."""
    with Session(moteur) as s:
        plein, vide = _contrats(s, 2)
        ticket = Ticket(numero="TK-000001", titre="Panne", description="…")
        s.add(ticket)
        s.flush()
        _document(s, plein, "contrat-signe")
        _document(s, plein, "reglement", categorie_id=_categorie_reservee(s))
        #  Ni l'une ni l'autre n'est un document de la bibliothèque : la liste les écarte.
        _document(s, plein, "piece-jointe", ticket_id=ticket.id)
        s.flush()
        fiche = s.exec(select(Document).where(Document.titre == "contrat-signe")).one()
        _document(s, plein, "annexe", document_parent_id=fiche.id)
        s.commit()
        return plein, vide


@pytest.mark.parametrize("role", LECTEURS)
def test_le_nombre_est_celui_de_la_liste_que_le_compte_lit(moteur, role):
    plein, vide = _peupler(moteur)
    http, _ = client_http(moteur, role)
    contrats = http.get("/prestataires/contrats")
    assert contrats.status_code == 200, contrats.text
    servis = {c["id"]: c["nb_documents"] for c in contrats.json()}
    for ident in (plein, vide):
        lus = http.get("/documents", params={"contrat_id": ident})
        assert lus.status_code == 200, lus.text
        assert servis[ident] == len(lus.json()), (role, ident)
    #  Le cas zéro, écrit en clair : le conseil ne compte pas le texte réservé.
    attendu = 2 if role == RoleUtilisateur.admin else 1
    assert (servis[plein], servis[vide]) == (attendu, 0)


@pytest.mark.parametrize("role", LECTEURS)
def test_un_contrat_archive_sert_aussi_son_nombre(moteur, role):
    #  La carte d'un contrat rangé montre sa capsule comme une autre : sans le nombre
    #  servi par `…/contrats/archives`, elle dirait « 📄 0 » à tort.
    plein, _ = _peupler(moteur)
    http, _ = client_http(moteur, role)
    rangement = http.patch(f"/prestataires/contrats/{plein}/archivage", json={"archivee": True})
    assert rangement.status_code == 204, rangement.text
    archives = {
        c["id"]: c["nb_documents"] for c in http.get("/prestataires/contrats/archives").json()
    }
    lus = http.get("/documents", params={"contrat_id": plein}).json()
    assert archives[plein] == len(lus) == (2 if role == RoleUtilisateur.admin else 1)


@pytest.mark.parametrize("role", LECTEURS)
def test_la_modification_d_un_contrat_rend_le_meme_nombre(moteur, role):
    plein, _ = _peupler(moteur)
    http, _ = client_http(moteur, role)
    liste = {c["id"]: c for c in http.get("/prestataires/contrats").json()}
    corps = {
        k: liste[plein][k]
        for k in ("copropriete_id", "prestataire_id", "libelle", "date_debut", "type_equipement")
    }
    modifie = http.patch(f"/prestataires/contrats/{plein}", json=corps)
    assert modifie.status_code == 200, modifie.text
    assert modifie.json()["nb_documents"] == liste[plein]["nb_documents"]


def _requetes(n: int, role: RoleUtilisateur) -> list[str]:
    with base_http() as moteur:
        http, _ = client_http(moteur, role)
        with Session(moteur) as s:
            reservee = _categorie_reservee(s)
            for i, ident in enumerate(_contrats(s, n)):
                _document(s, ident, f"doc-{i}")
                _document(s, ident, f"reglement-{i}", categorie_id=reservee)
            s.commit()
        with requetes_emises(moteur) as vues:
            reponse = http.get("/prestataires/contrats")
        assert reponse.status_code == 200, reponse.text
        attendu = 2 if role == RoleUtilisateur.admin else 1
        assert {c["nb_documents"] for c in reponse.json()} == {attendu}
        return vues


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("role", LECTEURS)
def test_le_compte_de_requetes_ne_croit_pas_avec_les_contrats(role):
    peu, beaucoup = _requetes(2, role), _requetes(10, role)
    repetees = Counter(" ".join(v.split())[:120] for v in beaucoup).most_common(4)
    assert len(peu) == len(beaucoup), (
        f"{len(peu)} requêtes pour 2 contrats, {len(beaucoup)} pour 10 — une lecture se "
        f"fait contrat par contrat :\n{repetees}"
    )
