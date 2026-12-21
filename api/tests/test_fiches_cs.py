"""La fiche du conseil syndical : une personne ou un lot, et la recherche qui y mène (#3780).

Ce que ce fichier tient :

1. **le droit** : conseil syndical et administrateur, personne d'autre — un résident, un
   opérateur de plateforme sans rôle dans la copropriété et un anonyme sont refusés sur
   les six routes ;
2. **ce que la fiche ne montre jamais** (`CHAMPS_EXCLUS`) : mot de passe, préférences,
   mesure d'audience, appareils — et le SENS d'un vote ;
3. **un compte technique** répond 404 au conseil, comme un compte absent ;
4. **ce qu'elle montre de neuf** (arbitré le 20/12/2026) : les coordonnées d'un locataire
   sans compte, le copropriétaire que seul le fichier des lots nomme, le commentaire du
   conseil sur un badge, la participation détaillée (ce qu'elle a voté ou publié, et le
   lien qui l'ouvre — jamais le sens d'un vote) ;
5. **« à vérifier »** : la ligne de la recherche compte ce que la fiche liste ;
6. **la recherche** : les filtres se cumulent, et son nombre de requêtes ne croît pas avec
   le nombre de lignes ;
7. **le PDF** : `test_fiches_cs_pdf.py` (ce qu'il échappe, sa langue, l'export) et
   `test_fiches_cs_catalogue.py` (ses textes fixes et leur anglais, lus sans base).

⚠️ Limite de la mesure du point 6 : elle fait varier les lots et les comptes à parc de
badges constant. Les règles d'un badge (`acces_constats._ouverture`) lisent les lots de
chaque badge — le coût du constat du parc, que la fiche réemploie sans le recopier.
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
from tests.aides_base import compte
from tests.aides_fiches_cs import dossier_d_essai
from tests.aides_http import base_http, client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_requetes import compteur, repetees

ROUTES = (
    "/admin/fiches/recherche",
    "/admin/fiches/personnes/1",
    "/admin/fiches/personnes/1/pdf",
    "/admin/fiches/lots/1",
    "/admin/fiches/lots/1/pdf",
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
    assert fiche["lots"][0]["occupant"]["nom"] == "Paul ROUSSEL"
    assert fiche["lots"][1]["occupant"] is None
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
    assert logement["lot"]["nom_du_lot"] == "Logement 214"
    assert [(p["nom"], p["lien"], p["source"]) for p in logement["personnes"]] == [
        ("Claire MERCIER", "bailleur", None),
        ("Paul ROUSSEL", "locataire", "bail"),
    ]
    assert logement["personnes"][1]["telephone"] == "06 00 00 00 02"
    #  Ce que la bailleresse possède d'autre : nommé sous elle.
    assert logement["personnes"][0]["autres_lots"] == ["Cave 412"]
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
    ligne = next(x for x in _lignes(conseil, objet="lots") if x["id"] == lot_id)
    assert ligne["liens"] == ["Paul ROUSSEL"]
    #  L'administrateur, lui, le lit.
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    fiche = admin.get(f"/admin/fiches/lots/{lot_id}").json()
    assert fiche["baux"][0]["bailleur"]["courriel"] == courriel
    assert "Hélène MARTIN" in [p["nom"] for p in fiche["personnes"]]


# ── 5 et 6. La recherche ───────────────────────────────────────────────────────


def _lignes(http, **filtres) -> list[dict]:
    reponse = http.get("/admin/fiches/recherche", params=filtres)
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["lignes"]


def test_les_filtres_se_cumulent(moteur):
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    lots = _lignes(http, objet="lots")
    assert {"Logement 214", "Place 450"} <= {ligne["titre"] for ligne in lots}
    assert [ligne["id"] for ligne in _lignes(http, objet="lots", bail="true")] == [ids["logement"]]
    assert [
        ligne["id"] for ligne in _lignes(http, objet="lots", batiment=1, etage=3, lien="bailleur")
    ] == [ids["logement"]]
    #  Le même lot, un filtre de trop : il sort.
    assert _lignes(http, objet="lots", batiment=1, etage=3, lien="locataire") == []
    assert _lignes(http, objet="lots", batiment=2, bail="true") == []
    assert [ligne["id"] for ligne in _lignes(http, objet="lots", badge="true")] == [ids["logement"]]

    #  Les personnes : un compte par son lot, et ceux qu'un lot nomme sans compte.
    au_batiment_1 = _lignes(http, objet="personnes", batiment=1)
    assert [(ligne["titre"], ligne["type"], ligne["sans_compte"]) for ligne in au_batiment_1] == [
        ("Claire MERCIER", "personne", False),
        ("Paul ROUSSEL", "lot", True),
    ]
    locataires = _lignes(http, objet="personnes", lien="locataire")
    assert [(ligne["titre"], ligne["id"]) for ligne in locataires] == [
        ("Paul ROUSSEL", ids["logement"])
    ]
    #  Un filtre qui ne se pose qu'à un compte écarte qui n'en a pas.
    avec_badge = _lignes(http, objet="personnes", badge="true")
    assert [ligne["titre"] for ligne in avec_badge] == ["Claire MERCIER"]


def test_un_lot_se_classe_par_son_coproprietaire(moteur):
    """Le choix des lots d'un nouvel arrivant se reclasse par copropriétaire (#3883) : le
    serveur sert le RANG, nom puis prénom — inscrit d'abord, sinon le fichier des lots."""
    dossier_d_essai(moteur)
    with Session(moteur) as s:
        s.add(Lot(numero="999", type=TypeLot.cave, nature=NatureLot.cave, batiment_id=1))
        s.commit()
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)

    lots = {ligne["titre"]: ligne for ligne in _lignes(http, objet="lots")}
    rangs = {titre: ligne["rang_coproprietaire"] for titre, ligne in lots.items()}
    #  LAMBERT (fichier, la place) avant MERCIER (inscrite, bailleresse ou propriétaire).
    assert rangs["Place 450"] < rangs["Logement 214"] == rangs["Cave 412"]
    assert lots["Place 450"]["coproprietaire"] == "Sophie LAMBERT"
    assert lots["Logement 214"]["coproprietaire"] == "Claire MERCIER"
    assert (rangs["Cave 999"], lots["Cave 999"]["coproprietaire"]) == (None, "")


def test_a_verifier_compte_ce_que_la_fiche_liste(moteur):
    dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    for objet, route in (("lots", "lots"), ("personnes", "personnes")):
        toutes = _lignes(http, objet=objet)
        a_verifier = _lignes(http, objet=objet, a_verifier="true")
        assert a_verifier, "le dossier d'essai ne produit rien à vérifier : mesure muette"
        assert all(ligne["nb_a_verifier"] > 0 for ligne in a_verifier)
        for ligne in toutes:
            if ligne["sans_compte"]:
                continue
            fiche = http.get(f"/admin/fiches/{route}/{ligne['id']}").json()
            assert len(fiche["a_verifier"]) == ligne["nb_a_verifier"], ligne["titre"]


def test_une_alerte_de_lot_se_dit_au_conseil_pas_au_proprietaire(moteur):
    """« Mes lots » dit « il ne vous ouvre… signalez-le au conseil » : la fiche, lue par le
    conseil, garde le constat et perd l'adresse (`alertes_lot.pour_le_conseil`)."""
    ids = dossier_d_essai(moteur)
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    for langue, debut, adresses in (
        ("fr", "Aucune circulation", (" vous ", "Signalez")),
        ("en", "No access route", (" for you", "Tell the")),
    ):
        fiche = http.get(
            f"/admin/fiches/personnes/{ids['claire']}", headers={"Accept-Language": langue}
        ).json()
        messages = [c["message"] for c in fiche["a_verifier"] if c["code"] == "sans_circulation"]
        assert messages and all(m.startswith(debut) for m in messages), fiche["a_verifier"]
        assert not [m for m in messages for mot in adresses if mot in m], messages


def test_la_fiche_et_la_liste_des_utilisateurs_disent_les_memes_manques(moteur):
    """Loti, TC, Vigik, Bail : UNE lecture (`utils/liaisons_comptes`), que la liste des
    utilisateurs sert en étiquettes et la fiche en constats « à vérifier »."""
    ids = dossier_d_essai(moteur)
    with Session(moteur) as s:
        sans_lot = compte(s, prefixe="ines", prenom="Ines", nom="DUPONT").id
    http, _ = client_http(moteur, RoleUtilisateur.admin)
    liste = {u["id"]: u for u in http.get("/admin/utilisateurs").json()}
    assert liste[ids["claire"]]["has_lots"] and liste[ids["claire"]]["has_bail"]
    assert liste[ids["claire"]]["has_vigik"] and not liste[sans_lot]["has_lots"]
    for ident in (ids["claire"], sans_lot):
        manques = {nom for nom, etat in liste[ident]["etiquettes"].items() if etat == "manque"}
        fiche = http.get(f"/admin/fiches/personnes/{ident}").json()
        constats = {c["code"] for c in fiche["a_verifier"] if c["code"].startswith("compte_sans_")}
        assert constats == {f"compte_sans_{nom}" for nom in manques}
    assert "loti" in manques, "le compte sans lot ne manque de rien : mesure muette"


def test_une_valeur_de_filtre_inconnue_est_refusee(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert http.get("/admin/fiches/recherche", params={"objet": "badges"}).status_code == 422
    assert http.get("/admin/fiches/recherche", params={"lien": "voisin"}).status_code == 422


def _requetes(objet: str, n: int) -> list[str]:
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            for i in range(n):
                lot = Lot(numero=str(100 + i), type=TypeLot.appartement, etage=i % 4)
                s.add(lot)
                s.flush()
                u = compte(s, prefixe=f"copro{i}", prenom="Alice", nom=f"MARTIN{i}")
                s.add(
                    UserLot(
                        user_id=u.id, lot_id=lot.id, type_lien=TypeLien.propriétaire, actif=True
                    )
                )
                #  Un bail par lot, son locataire sans compte : les lignes « sans compte »
                #  et le filtre du bail entrent dans la mesure.
                s.add(
                    LocationBail(
                        lot_id=lot.id,
                        bailleur_id=u.id,
                        locataire_prenom="Paul",
                        locataire_nom=f"ROUSSEL{i}",
                        date_entree=date(2026, 9, 1),
                    )
                )
            s.commit()
        with compteur(moteur) as vues:
            lignes = _lignes(http, objet=objet)
        assert len(lignes) >= n, "la recherche ne rend pas ce qu'on a peuplé : mesure muette"
        return vues


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("objet", ["personnes", "lots"])
def test_la_recherche_ne_lit_rien_par_ligne(objet):
    peu, beaucoup = _requetes(objet, 5), _requetes(objet, 40)
    assert len(peu) == len(beaucoup), (
        f"{len(peu)} requêtes pour 5 lignes, {len(beaucoup)} pour 40 — une lecture se fait "
        f"ligne par ligne. Les plus répétées, pour 40 :\n{repetees(beaucoup)}"
    )
