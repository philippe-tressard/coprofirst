"""La fiche du conseil syndical : une personne ou un lot, et la recherche qui y mène (#3780).

Ce que ce fichier tient :

1. **le droit** : conseil syndical et administrateur, personne d'autre — un résident, un
   opérateur de plateforme sans rôle dans la copropriété et un anonyme sont refusés sur
   les huit routes ;
2. **ce que la fiche ne montre jamais** (`CHAMPS_EXCLUS`) : mot de passe, préférences,
   mesure d'audience, appareils — et le SENS d'un vote ;
3. **un compte technique** répond 404 au conseil, comme un compte absent ;
4. **ce qu'elle montre de neuf** (arbitré le 20/12/2026) : les coordonnées d'un locataire
   sans compte, le copropriétaire que seul le fichier des lots nomme, le commentaire du
   conseil sur un badge, la participation détaillée (ce qu'elle a voté ou publié, et le
   lien qui l'ouvre — jamais le sens d'un vote) ;
5 et 6. **la recherche** — « à vérifier », les filtres, le classement des lots, le nombre
   de requêtes : `test_fiches_cs_recherche.py` ;
7. **le PDF** : `test_fiches_cs_pdf.py` (ce qu'il échappe, sa langue, l'export) et
   `test_fiches_cs_catalogue.py` (ses textes fixes et leur anglais, lus sans base).

"""

from __future__ import annotations

from datetime import date

import pytest
from sqlmodel import Session

from app.models.communaute import Idee, PetiteAnnonce, VoteSondage
from app.models.copropriete import Lot, NatureLot, TypeLot
from app.models.core import (
    LocationBail,
    RoleUtilisateur,
    StatutUtilisateur,
    TypeLien,
    UserLot,
    Utilisateur,
)
from app.models.roles import ROLE_OPERATEUR
from app.routers.admin.fiches_pdf import html_fiche_personne
from app.routers.admin.fiches_schemas import FichePersonne
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai, lignes_recherche
from tests.aides_http import (
    client_http,
    moteur_et_batiments_fixture,  # noqa: F401 — la fixture `moteur`
)

ROUTES = (
    "/admin/fiches/recherche",
    "/admin/fiches/personnes/1",
    "/admin/fiches/personnes/1/pdf",
    "/admin/fiches/lots/1",
    "/admin/fiches/lots/1/pdf",
    "/admin/fiches/sans-compte/fichier-1",
    "/admin/fiches/sans-compte/fichier-1/pdf",
)

#: Ce qu'aucune fiche ne sert, à aucune profondeur — le nom du champ suffit à refuser.
CHAMPS_EXCLUS = frozenset(
    {
        "hashed_password",
        "roles_json",
        "generation_sessions",
        "preferences_notifications",
        "restreindre_a_mes_batiments",
        "opt_out_telemetrie",
        "theme",
        "option_id",
        "reponse_libre",
        "saisie_affaire",
        "consentement_rgpd_le",
    }
)


def _cles(valeur) -> set[str]:
    """Tous les noms de champs d'une réponse JSON, à toute profondeur."""
    if isinstance(valeur, dict):
        return set(valeur) | {c for v in valeur.values() for c in _cles(v)}
    if isinstance(valeur, list):
        return {c for v in valeur for c in _cles(v)}
    return set()


# ── 1. Le droit ────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("route", ROUTES)
def test_un_resident_un_operateur_et_un_anonyme_sont_refuses(moteur, route):
    resident, _ = client_http(moteur, RoleUtilisateur.résident)
    assert resident.get(route).status_code == 403
    #  L'opérateur de la plateforme, sans rôle dans la copropriété : il n'ouvre aucune fiche.
    operateur, _ = client_http(moteur, RoleUtilisateur.résident, roles_json=ROLE_OPERATEUR)
    assert operateur.get(route).status_code == 403
    anonyme, _ = client_http(moteur, None)
    assert anonyme.get(route).status_code == 401


@pytest.mark.parametrize("role", [RoleUtilisateur.conseil_syndical, RoleUtilisateur.admin])
def test_le_conseil_et_l_administrateur_lisent_les_fiches(moteur, role):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, role)
    assert http.get(f"/admin/fiches/personnes/{ids['claire']}").status_code == 200
    assert http.get(f"/admin/fiches/lots/{ids['logement']}").status_code == 200
    assert http.get("/admin/fiches/recherche").status_code == 200


def test_un_compte_ou_un_lot_absent_repond_404(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert http.get("/admin/fiches/personnes/999999").status_code == 404
    assert http.get("/admin/fiches/lots/999999").status_code == 404


# ── 2 et 4. Ce que la fiche montre, et ce qu'elle ne montre jamais ─────────────


def test_la_fiche_d_une_personne_reunit_ses_sections(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    fiche = http.get(f"/admin/fiches/personnes/{ids['claire']}").json()

    assert fiche["compte"]["nom_affiche"] == "Claire MERCIER"
    assert fiche["compte"]["telephone"] == "06 00 00 00 01"
    assert fiche["compte"]["statut_libelle"] == "Copropriétaire bailleur"
    assert [lot["numero"] for lot in fiche["lots"]] == ["214", "412"]
    assert fiche["lots"][0]["type_lien"] == "bailleur"
    assert fiche["lots"][0]["type_lien_libelle"] == "Copropriétaire bailleur"
    #  Qui occupe : le locataire du bail en cours — personne dans la cave.
    assert fiche["lots"][0]["occupants"][0]["nom"] == "Paul ROUSSEL"
    assert fiche["lots"][1]["occupants"] == []
    #  Le locataire sans compte : ses coordonnées sont celles du bail.
    locataire = fiche["baux"][0]["locataire"]
    assert locataire["id"] is None and locataire["source"] == "bail"
    assert locataire["nom"] == "Paul ROUSSEL"
    assert locataire["courriel"] == "paul.roussel@exemple.test"
    #  Le badge du lot, que la personne porte — avec le commentaire du conseil.
    assert [(a["code"], a["type_acces"]) for a in fiche["acces"]] == [("V-0042", "vigik")]
    assert fiche["acces"][0]["commentaire"].startswith("Remis en main propre")
    assert [a["titre"] for a in fiche["affaires"]] == ["Porte du hall"]
    assert fiche["affaires"][0]["close"] is False and fiche["affaires"][0]["ferme_le"] is None
    participation = fiche["participation"]
    assert (participation["sondages_votes"], participation["idees"]) == (1, 0)
    assert [x["titre"] for x in participation["sondages"]] == ["Repeindre le hall ?"]


def test_la_participation_se_detaille_et_mene_a_chaque_objet(moteur):
    """Chaque sondage voté, idée, annonce : son titre et le lien SERVI qui l'ouvre."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        idee = Idee(titre="Un composteur", description="Au jardin", auteur_id=ids["claire"])
        annonce = PetiteAnnonce(titre="Vélo", description="Bon état", auteur_id=ids["claire"])
        s.add_all([idee, annonce])
        s.commit()
        idee_id, annonce_id = idee.id, annonce.id
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    p = http.get(f"/admin/fiches/personnes/{ids['claire']}").json()["participation"]

    (sondage,) = p["sondages"]
    assert sondage["lien"] == f"/sondages/{sondage['id']}"
    assert [(x["titre"], x["lien"]) for x in p["liste_idees"]] == [
        ("Un composteur", f"/idees#idee-{idee_id}")
    ]
    assert [(x["titre"], x["lien"]) for x in p["liste_annonces"]] == [
        ("Vélo", f"/annonces#annonce-{annonce_id}")
    ]
    assert (p["sondages_votes"], p["idees"], p["annonces"]) == (1, 1, 1)


def test_aucune_fiche_ne_sert_un_champ_exclu_ni_le_sens_d_un_vote(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    reponses = [
        http.get(f"/admin/fiches/personnes/{ids['claire']}"),
        http.get(f"/admin/fiches/lots/{ids['logement']}"),
        http.get("/admin/fiches/recherche"),
    ]
    for reponse in reponses:
        assert reponse.status_code == 200
        assert not (_cles(reponse.json()) & CHAMPS_EXCLUS), _cles(reponse.json()) & CHAMPS_EXCLUS
        #  Le vote est compté : l'option choisie ne sort nulle part, pas même en texte.
        assert "vert sapin" not in reponse.text
    #  La garde elle-même : ces noms sont bien des champs du compte ou du vote.
    champs = set(Utilisateur.model_fields) | set(VoteSondage.model_fields)
    assert {"hashed_password", "option_id", "reponse_libre"} <= champs


def test_la_fiche_se_lit_dans_la_langue_du_lecteur(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    anglais = {"Accept-Language": "en"}
    personne = http.get(f"/admin/fiches/personnes/{ids['claire']}", headers=anglais).json()
    assert personne["lots"][0]["type_lien_libelle"] == "Landlord co-owner"
    assert personne["baux"][0]["statut_libelle"] == "Active"
    assert personne["acces"][0]["statut_libelle"] == "Active"
    assert personne["acces"][0]["type_libelle"] != "Badge Vigik"
    lot = http.get(f"/admin/fiches/lots/{ids['logement']}", headers=anglais).json()
    assert [p["lien_libelle"] for p in lot["personnes"]] == ["Landlord co-owner", "Tenant"]
    lignes = http.get(
        "/admin/fiches/recherche", params={"objet": "personnes"}, headers=anglais
    ).json()["lignes"]
    assert "No account" in {ligne["sous_titre"] for ligne in lignes if ligne["sans_compte"]}


def test_la_fiche_d_un_lot_nomme_ceux_qui_n_ont_pas_de_compte(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    logement = http.get(f"/admin/fiches/lots/{ids['logement']}").json()
    assert logement["lot"]["nom_du_lot"] == "Logement (lot\u00a0214)"
    assert [(p["nom"], p["lien"], p["source"]) for p in logement["personnes"]] == [
        ("Claire MERCIER", "bailleur", None),
        ("Paul ROUSSEL", "locataire", "bail"),
    ]
    assert logement["personnes"][1]["telephone"] == "06 00 00 00 02"
    #  Ce que la bailleresse possède d'autre : nommé sous elle.
    assert logement["personnes"][0]["autres_lots"] == ["Cave (lot\u00a0412)"]
    assert logement["personnes"][1]["autres_lots"] == []
    assert [a["code"] for a in logement["acces"]] == ["V-0042"]

    #  La place : aucun compte, le fichier des lots nomme son copropriétaire.
    place = http.get(f"/admin/fiches/lots/{ids['place']}").json()
    assert [(p["nom"], p["id"], p["source"]) for p in place["personnes"]] == [
        ("Sophie LAMBERT", None, "fichier")
    ]


def test_la_fiche_d_un_locataire_dit_a_qui_est_son_lot(moteur):
    """Un locataire : la fiche nomme le copropriétaire de chaque lot qu'il occupe — son
    compte, sinon le fichier des lots. Une copropriétaire ne se le voit pas redire."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        paul = compte(s, prefixe="paul", prenom="Paul", nom="ROUSSEL")
        for lot in ("logement", "place"):
            s.add(
                UserLot(user_id=paul.id, lot_id=ids[lot], type_lien=TypeLien.locataire, actif=True)
            )
        s.commit()
        paul_id = paul.id
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    lots = http.get(f"/admin/fiches/personnes/{paul_id}").json()["lots"]
    assert [[(p["nom"], p["id"], p["source"]) for p in lot["coproprietaires"]] for lot in lots] == [
        [("Claire MERCIER", ids["claire"], None)],
        [("Sophie LAMBERT", None, "fichier")],
    ]
    claire = http.get(f"/admin/fiches/personnes/{ids['claire']}").json()["lots"]
    assert all(lot["coproprietaires"] == [] for lot in claire)


@pytest.mark.parametrize("actif", [True, False])
def test_la_fiche_d_une_coproprietaire_nomme_son_conjoint_inscrit(moteur, actif):
    """Deux comptes copropriétaires du même lot (23/12/2026) : chaque fiche nomme les deux.
    Un lien coupé ne compte pas — le lot redevient le sien seul, et la fiche se tait."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        marc = compte(s, prefixe="marc", prenom="Marc", nom="PERRIN")
        lien = TypeLien.bailleur
        s.add(UserLot(user_id=marc.id, lot_id=ids["logement"], type_lien=lien, actif=actif))
        s.commit()
        marc_id = marc.id
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    attendus = {ids["claire"], marc_id} if actif else set()
    for lecture in (ids["claire"], marc_id) if actif else (ids["claire"],):
        fiche = http.get(f"/admin/fiches/personnes/{lecture}").json()
        logement = next(lot for lot in fiche["lots"] if lot["id"] == ids["logement"])
        assert {p["id"] for p in logement["coproprietaires"]} == attendus
        #  Le badge du lot est aux deux : chacun a son lien, pas un texte pour deux.
        assert [p["id"] for p in fiche["acces"][0]["porteurs"]] == (
            [ids["claire"], marc_id] if actif else [ids["claire"]]
        )
        for affaire in fiche["affaires"]:
            assert affaire["auteur"]["id"] == ids["claire"]
            assert affaire["auteur"]["nom"] == affaire["auteur_nom"]
        html = html_fiche_personne(
            FichePersonne.model_validate(fiche), site_nom="R", logo_png=None, langue="fr"
        )
        assert ("<th>Copropriétaire</th>" in html) is actif


def test_un_bail_sans_bailleur_se_lit_sur_la_fiche_du_lot(moteur):
    """Le locataire arrivant d'un lot sans copropriétaire inscrit (#3778) : son bail n'a pas
    de bailleur. La fiche se lit, et le dit — jamais « Ancien résident »."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        s.add(
            LocationBail(
                lot_id=ids["place"],
                bailleur_id=None,
                locataire_prenom="Odile",
                locataire_nom="FAURE",
                date_entree=date(2026, 12, 1),
            )
        )
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    for langue, attendu in (
        ("fr", "Aucun copropriétaire inscrit"),
        ("en", "No co-owner registered"),
    ):
        rep = http.get(f"/admin/fiches/lots/{ids['place']}", headers={"Accept-Language": langue})
        assert rep.status_code == 200, rep.text
        (bail,) = rep.json()["baux"]
        assert bail["bailleur_id"] is None
        assert (bail["bailleur"]["nom"], bail["bailleur"]["id"]) == (attendu, None)
        assert bail["locataire"]["nom"] == "Odile FAURE"


# ── 3. Les comptes techniques ──────────────────────────────────────────────────


def test_un_compte_technique_est_absent_pour_le_conseil(moteur):
    with Session(moteur) as s:
        technique = compte(s, prefixe="technique", statut=StatutUtilisateur.admin_technique).id
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert conseil.get(f"/admin/fiches/personnes/{technique}").status_code == 404
    assert conseil.get(f"/admin/fiches/personnes/{technique}/pdf").status_code == 404
    lignes = conseil.get("/admin/fiches/recherche").json()["lignes"]
    assert technique not in [ligne["id"] for ligne in lignes if ligne["type"] == "personne"]
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    assert admin.get(f"/admin/fiches/personnes/{technique}").status_code == 200


def test_un_compte_technique_cite_par_un_lot_ne_s_ouvre_pas(moteur):
    """Lié à un lot, bailleur d'un bail : le conseil ne le voit pas parmi les personnes du
    lot, et là où le bail le NOMME, il n'a ni fiche à ouvrir ni coordonnées."""
    with Session(moteur) as s:
        technique = compte(
            s,
            prefixe="technique",
            prenom="Hélène",
            nom="MARTIN",
            telephone="06 00 00 00 09",
            statut=StatutUtilisateur.admin_technique,
        )
        lot = Lot(numero="300", type=TypeLot.appartement, nature=NatureLot.logement)
        s.add(lot)
        s.flush()
        s.add(UserLot(user_id=technique.id, lot_id=lot.id, type_lien=TypeLien.bailleur, actif=True))
        s.add(
            LocationBail(
                lot_id=lot.id,
                bailleur_id=technique.id,
                locataire_prenom="Paul",
                locataire_nom="ROUSSEL",
                date_entree=date(2026, 9, 1),
            )
        )
        s.commit()
        lot_id, courriel = lot.id, technique.email
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    reponse = conseil.get(f"/admin/fiches/lots/{lot_id}")
    fiche = reponse.json()
    assert [p["nom"] for p in fiche["personnes"]] == ["Paul ROUSSEL"]
    bailleur = fiche["baux"][0]["bailleur"]
    assert bailleur["id"] is None and bailleur["courriel"] is None and bailleur["telephone"] is None
    assert courriel not in reponse.text and "06 00 00 00 09" not in reponse.text
    ligne = next(x for x in lignes_recherche(conseil, objet="lots") if x["id"] == lot_id)
    assert ligne["liens"] == ["Paul ROUSSEL"]
    #  L'administrateur, lui, le lit.
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    fiche = admin.get(f"/admin/fiches/lots/{lot_id}").json()
    assert fiche["baux"][0]["bailleur"]["courriel"] == courriel
    assert "Hélène MARTIN" in [p["nom"] for p in fiche["personnes"]]
