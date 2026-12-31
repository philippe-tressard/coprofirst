"""Une fiche du conseil ou du syndic désigne le compte de ce nom ET de ce prénom (#4368).

Le nom de famille suffisait : dans une famille, la fiche de l'un prenait le compte de l'autre —
sa photo, et les envois faits au membre du conseil.
"""

import pytest
from sqlmodel import Session

from app.models.core import (
    GenreCivilite,
    LotImport,
    MembreCS,
    MembreSyndic,
    RoleUtilisateur,
    StatutUtilisateur,
    Utilisateur,
)
from app.utils.liaison_annuaire import compte_de_la_fiche, lier_a_l_annuaire
from app.utils.nom_valide import changer_son_nom
from tests.aides_base import compte
from tests.aides_http import client_http, moteur_fixture  # noqa: F401 — la fixture `moteur`

FICHES = {"cs": MembreCS, "syndic": MembreSyndic}


def _fiche(session, modele, prenom, nom="Durand", **champs):
    fiche = modele(genre=GenreCivilite.mme, prenom=prenom, nom=nom, **champs)
    session.add(fiche)
    session.commit()
    return fiche


@pytest.mark.parametrize("cote", FICHES)
def test_le_compte_qui_s_ouvre_prend_sa_fiche_et_pas_celle_d_un_parent(session, cote):
    sienne, parente = (_fiche(session, FICHES[cote], p) for p in ("Alice", "Reine"))
    alice = compte(session, nom="DURAND", prenom="alice")
    assert lier_a_l_annuaire(alice, session) == {"cs": 0, "syndic": 0} | {cote: 1}
    assert (sienne.user_id, parente.user_id) == (alice.id, None)


def test_deux_comptes_du_meme_nom_et_prenom_n_en_designent_aucun(session):
    fiche = _fiche(session, MembreCS, "Paul")
    pere, fils = (compte(session, nom="Durand", prenom="Paul") for _ in range(2))
    assert compte_de_la_fiche(session, "Durand", "Paul") is None
    assert lier_a_l_annuaire(pere, session) == lier_a_l_annuaire(fils, session)
    assert fiche.user_id is None
    #  L'un des deux part : l'autre est désigné.
    pere.actif = False
    session.add(pere)
    session.commit()
    assert compte_de_la_fiche(session, "Durand", "Paul").id == fils.id


def test_un_lien_deja_pose_ne_bouge_pas(session):
    """Le conseil l'a voulu ainsi : seul « Délier » l'ôte."""
    autre = compte(session, nom="Martin", prenom="Luc")
    fiche = _fiche(session, MembreCS, "Alice", user_id=autre.id)
    lier_a_l_annuaire(compte(session, nom="Durand", prenom="Alice"), session)
    assert fiche.user_id == autre.id


@pytest.mark.parametrize("prenom", [None, "", " "])
def test_sans_prenom_personne_n_est_designe(session, prenom):
    compte(session, nom="Durand", prenom="Alice")
    assert compte_de_la_fiche(session, "Durand", prenom) is None


def test_un_prenom_corrige_cherche_l_inscrit_sans_toucher_au_logement(moteur):
    """La fiche ne portait pas le bon prénom : le corriger la relie, et l'étage saisi à la main
    reste. Un prénom qui ne désigne plus personne ne défait pas un lien enregistré."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        ident = _fiche(s, MembreCS, "Reine", etage=5).id
        alice_id = compte(s, nom="Durand", prenom="Alice").id

    def enregistrer(**champs) -> dict:
        membre = {"id": ident, "genre": "Mme", "nom": "Durand", "etage": 5} | champs
        r = http.put("/admin/annuaire/cs", json={"membres": [membre]})
        assert r.status_code == 200, r.text
        return r.json()["membres"][0]

    assert enregistrer(prenom="Reine")["user_id"] is None
    corrige = enregistrer(prenom="Alice")
    assert (corrige["user_id"], corrige["etage"], corrige["batiment_id"]) == (alice_id, 5, None)
    assert enregistrer(prenom="Alix", user_id=alice_id)["user_id"] == alice_id


def test_valider_un_compte_relie_sa_fiche(moteur):
    """Par la route : le compte s'ouvre et se relie dans la même transaction. La règle demande
    un compte OUVERT — jugé trop tôt, plus aucune fiche ne se relierait, sans un mot."""
    http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    with Session(moteur) as s:
        ident = _fiche(s, MembreCS, "Alice").id
        alice_id = compte(s, nom="Durand", prenom="Alice", actif=False).id
    r = http.post(f"/admin/comptes/{alice_id}/traiter", json={"action": "valider"})
    assert r.status_code == 200, r.text
    assert r.json()["auto_match"]["annuaire_cs"] == 1
    with Session(moteur) as s:
        assert s.get(MembreCS, ident).user_id == alice_id


# ── Les deux gestes du conseil sur un lien (#4386) ────────────────────────────

ADRESSES = {"cs": "/admin/annuaire/cs", "syndic": "/admin/annuaire/syndic"}
CONSEIL = RoleUtilisateur.conseil_syndical


def _enregistrer(http, cote, **champs) -> dict:
    """Enregistre UNE fiche par la route de son annuaire, et rend ce que le serveur en garde."""
    membre = {"genre": "Mme", "nom": "Durand", "telephone": "0102030405"} | champs
    r = http.put(ADRESSES[cote], json={"membres": [membre]})
    assert r.status_code == 200, r.text
    return r.json()["membres"][0]


@pytest.mark.parametrize("cote", FICHES)
def test_un_lien_retire_expres_tient_a_l_enregistrement(moteur, cote):
    """« Délier » puis « Enregistrer » sur une fiche neuve, ou dont le prénom vient de changer :
    le serveur refaisait le rapprochement et reliait."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id

    assert _enregistrer(http, cote, prenom="Alice", lien_retire=True)["user_id"] is None
    with Session(moteur) as s:
        ident = _fiche(s, FICHES[cote], "Reine").id
    corrigee = _enregistrer(http, cote, id=ident, prenom="Alice", lien_retire=True)
    assert (corrigee["id"], corrigee["prenom"], corrigee["user_id"]) == (ident, "Alice", None)
    #  Et il tient encore quand la liste repart sans le drapeau : page rechargée, autre membre
    #  du conseil, app publiée. Un nom inchangé ne se rapproche pas.
    assert _enregistrer(http, cote, id=ident, prenom="Alice")["user_id"] is None
    #  Une app publiée ne dit rien du lien : sa fiche neuve se relie toujours.
    assert _enregistrer(http, cote, prenom="Alice")["user_id"] == alice_id


def test_un_lien_retire_expres_n_empeche_pas_de_loger_le_membre(moteur):
    """Le drapeau parle du lien, pas du logement, qui se lit au nom dans le registre."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        compte(s, nom="Durand", prenom="Alice")
        s.add(LotImport(numero="41", type_raw="AP", etage_raw="1ER", nom_coproprietaire="DURAND"))
        s.commit()
    rendu = _enregistrer(http, "cs", prenom="Alice", lien_retire=True)
    assert (rendu["user_id"], rendu["etage"]) == (None, 1)


@pytest.mark.parametrize("cote", FICHES)
def test_la_fiche_dit_au_conseil_a_quel_inscrit_elle_est_liee(moteur, cote):
    """Réutilisée pour une autre personne, la fiche garde le lien posé : elle dit donc à qui."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
        ident = _fiche(s, FICHES[cote], "Alice", user_id=alice_id).id
    rendu = _enregistrer(http, cote, id=ident, prenom="Paul", nom="Martin", user_id=alice_id)
    assert (rendu["nom_affiche"], rendu["user_id"]) == ("Paul MARTIN", alice_id)
    assert rendu["inscrit_nom_affiche"] == "Alice DURAND"
    assert http.get(ADRESSES[cote]).json()["membres"][0]["inscrit_nom_affiche"] == "Alice DURAND"
    #  Sans lien, personne n'est nommé.
    seule = _enregistrer(http, cote, id=ident, prenom="Paul", nom="Martin")
    assert (seule["user_id"], seule["inscrit_nom_affiche"]) == (None, None)


def test_l_annuaire_des_residents_ne_dit_pas_quel_compte_est_lie(moteur):
    http, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
        for modele in FICHES.values():
            _fiche(s, modele, "Paul", nom="Martin", user_id=alice_id)
    r = http.get("/admin/annuaire")
    assert r.status_code == 200, r.text
    lus = r.json()["cs"]["membres"] + r.json()["syndic"]["membres"]
    assert len(lus) == 2
    assert not [m for m in lus if {"user_id", "inscrit_nom_affiche"} & set(m)]
    assert "DURAND" not in r.text.upper()


@pytest.mark.parametrize(
    "prenom, nom, attendu",
    [
        ("Paul", "Martin", True),
        #  Un seul des deux change : une correction, un nom d'usage — la même personne.
        ("Alice", "Martin", False),
        ("Paul", "Durand", False),
        ("ALICE", "durand", False),
    ],
)
def test_le_serveur_dit_quand_la_fiche_liee_est_devenue_celle_d_un_autre(
    moteur, prenom, nom, attendu
):
    """Ni le prénom ni le nom du compte lié : le client avertit avant d'enregistrer."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
    adresse, saisie = "/admin/annuaire/rapprochement", {"prenom": prenom, "nom": nom}
    r = http.get(adresse, params=saisie | {"user_id": alice_id})
    assert r.status_code == 200, r.text
    assert r.json()["lien_a_revoir"] is attendu
    #  Sans lien, il n'y a rien à revoir ; et l'inscrit trouvé dit son nom.
    sans = http.get(adresse, params=saisie).json()
    assert sans["lien_a_revoir"] is False
    trouve = sans["user_id"] == alice_id
    assert sans["inscrit_nom_affiche"] == ("Alice DURAND" if trouve else None)


@pytest.mark.parametrize("cote", FICHES)
def test_l_enregistrement_dit_aussi_que_la_fiche_a_change_de_personne(moteur, cote):
    """La question posée à la frappe peut n'avoir eu aucune réponse (réseau, autre saisie) :
    le `PUT` porte la même, et la composition relue aussi."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id

    liee = _enregistrer(http, cote, prenom="Alice", user_id=alice_id)
    assert liee["lien_a_revoir"] is False
    autre = _enregistrer(
        http, cote, id=liee["id"], prenom="Paul", nom="Martin", user_id=liee["user_id"]
    )
    assert (autre["user_id"], autre["lien_a_revoir"]) == (alice_id, True)
    assert http.get(ADRESSES[cote]).json()["membres"][0]["lien_a_revoir"] is True


def test_un_compte_qui_s_est_renomme_reste_la_meme_personne(moteur):
    """Le conseil a validé un nom, la personne en affiche un autre : une fiche qui porte l'un OU
    l'autre est la sienne. Sinon l'écran demanderait si « Anne Martin » est bien « Anne Martin »."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        anne = compte(s, nom="Durand", prenom="Alice")
        changer_son_nom(anne, "Martin", "Anne")
        s.add(anne)
        s.commit()
        ident = anne.id
    for prenom, nom in (("Alice", "Durand"), ("Anne", "Martin")):
        rendu = _enregistrer(http, "cs", prenom=prenom, nom=nom, user_id=ident)
        assert rendu["lien_a_revoir"] is False, (prenom, nom)


@pytest.mark.parametrize("cote", FICHES)
def test_une_fiche_deliee_se_relie_quand_le_compte_est_valide(moteur, cote):
    """Limite CONNUE, écrite dans #4386 : « Délier » tient à l'enregistrement, il n'est pas gardé.
    Un compte validé ensuite reprend la fiche qui porte son nom. L'empêcher demande une colonne :
    qui l'ajoute change cet essai."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice", actif=False).id
    assert _enregistrer(http, cote, prenom="Alice", lien_retire=True)["user_id"] is None
    r = http.post(f"/admin/comptes/{alice_id}/traiter", json={"action": "valider"})
    assert r.status_code == 200, r.text
    assert http.get(ADRESSES[cote]).json()["membres"][0]["user_id"] == alice_id


@pytest.mark.parametrize("cote", FICHES)
@pytest.mark.parametrize("role", [RoleUtilisateur.propriétaire, RoleUtilisateur.résident])
def test_l_annuaire_de_gestion_reste_au_conseil(moteur, cote, role):
    """Il nomme les comptes liés : un résident ne le lit pas et ne l'écrit pas."""
    http, _ = client_http(moteur, role)
    assert http.get(ADRESSES[cote]).status_code == 403
    assert http.put(ADRESSES[cote], json={"membres": []}).status_code == 403


@pytest.mark.parametrize("cote", FICHES)
@pytest.mark.parametrize(
    "champs", [{"actif": False}, {"statut": StatutUtilisateur.admin_technique}, None]
)
def test_un_lien_neuf_ne_designe_qu_un_compte_ouvert(moteur, cote, champs):
    """La fiche rend le nom et la photo du compte lié : fermé, technique ou inexistant, il est
    refusé, et rien ne s'enregistre."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        ident = compte(s, nom="Martin", prenom="Paul", **champs).id if champs else 999_999
    membre = {"genre": "Mr", "prenom": "Paul", "nom": "Martin", "telephone": "0102030405"}
    r = http.put(ADRESSES[cote], json={"membres": [membre | {"user_id": ident}]})
    assert r.status_code == 422, r.text
    assert "Déliez-la" in r.json()["detail"]
    assert http.get(ADRESSES[cote]).json()["membres"] == []


@pytest.mark.parametrize("cote", FICHES)
@pytest.mark.parametrize(
    "nom, prenom, dite", [("Martin", "Paul", "Mr Paul MARTIN"), ("", "", "Mr")]
)
def test_le_refus_nomme_la_fiche_a_delier(moteur, cote, nom, prenom, dite):
    """La liste entière part à chaque enregistrement (#4408) : sans le nom, le conseil cherche
    laquelle délier. C'est le titre de sa carte, civilité comprise, jamais le nom du compte."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        ferme = compte(s, nom="Durand", prenom="Alice", actif=False).id
    commun = {"genre": "Mr", "telephone": "0102030405"}
    saine = commun | {"prenom": "Luc", "nom": "Bernard"}
    fautive = commun | {"prenom": prenom, "nom": nom, "user_id": ferme}
    r = http.put(ADRESSES[cote], json={"membres": [saine, fautive]})
    assert r.status_code == 422, r.text
    assert r.json()["detail"] == (
        f"Le compte lié à la fiche « {dite} » n'est pas ouvert. Déliez-la, puis enregistrez."
    )


@pytest.mark.parametrize("cote", FICHES)
def test_un_lien_enregistre_ne_se_rejuge_pas(moteur, cote):
    """Le compte s'est fermé depuis : la liste entière repart à chaque enregistrement, et ce lien
    ne doit pas le bloquer — même quand le client ne renvoie pas l'identifiant de la fiche."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
    liee = _enregistrer(http, cote, prenom="Alice")
    assert liee["user_id"] == alice_id
    with Session(moteur) as s:
        s.get(Utilisateur, alice_id).actif = False
        s.commit()
    for identifiant in ({"id": liee["id"]}, {}):
        rendu = _enregistrer(http, cote, prenom="Alice", user_id=alice_id, **identifiant)
        assert rendu["user_id"] == alice_id


def _fermer(moteur, ident: int, **champs) -> None:
    with Session(moteur) as s:
        for champ, valeur in (champs or {"actif": False}).items():
            setattr(s.get(Utilisateur, ident), champ, valeur)
        s.commit()


@pytest.mark.parametrize("cote", FICHES)
@pytest.mark.parametrize("deja_la", [True, False], ids=["fiche existante", "fiche neuve"])
@pytest.mark.parametrize("nommee", [True, False], ids=["la liée avec son id", "la liée sans id"])
def test_un_lien_enregistre_ne_vaut_que_pour_sa_fiche(moteur, cote, deja_la, nommee):
    """Le contrôle se fait fiche par fiche : le lien de l'une n'ouvre rien à une autre."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
        liee = _fiche(s, FICHES[cote], "Alice", user_id=alice_id).id
        autre = _fiche(s, FICHES[cote], "Paul", nom="Martin").id
    _fermer(moteur, alice_id)
    commun = {"genre": "Mme", "telephone": "0102030405", "user_id": alice_id}
    sienne = commun | {"prenom": "Alice", "nom": "Durand"} | ({"id": liee} if nommee else {})
    seconde = commun | {"prenom": "Paul", "nom": "Martin"} | ({"id": autre} if deja_la else {})
    r = http.put(ADRESSES[cote], json={"membres": [sienne, seconde]})
    assert r.status_code == 422, r.text
    assert "Mme Paul MARTIN" in r.json()["detail"]
    #  Déliée, la seconde ne retient plus rien, et la première garde son lien.
    r = http.put(ADRESSES[cote], json={"membres": [sienne, seconde | {"user_id": None}]})
    assert r.status_code == 200, r.text
    assert [m["user_id"] for m in r.json()["membres"]] == [alice_id, None]


@pytest.mark.parametrize("cote", FICHES)
def test_un_lien_ne_passe_pas_a_une_autre_fiche_en_quittant_la_sienne(moteur, cote):
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
        liee = _fiche(s, FICHES[cote], "Alice", user_id=alice_id).id
    _fermer(moteur, alice_id)
    commun = {"genre": "Mme", "telephone": "0102030405"}
    membres = [
        commun | {"id": liee, "prenom": "Alice", "nom": "Durand", "lien_retire": True},
        commun | {"prenom": "Paul", "nom": "Martin", "user_id": alice_id},
    ]
    assert http.put(ADRESSES[cote], json={"membres": membres}).status_code == 422


@pytest.mark.parametrize("cote", FICHES)
def test_deux_fiches_deja_liees_au_meme_compte_s_enregistrent_encore(moteur, cote):
    """Rien ne l'interdisait : la liste ne doit pas se bloquer, avec ou sans identifiants."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id
        ids = [_fiche(s, FICHES[cote], p, user_id=alice_id).id for p in ("Alice", "Reine")]
    _fermer(moteur, alice_id)
    commun = {"genre": "Mme", "nom": "Durand", "telephone": "0102030405", "user_id": alice_id}
    for lus in (ids, [None, None]):
        membres = [commun | {"id": i, "prenom": p} for i, p in zip(lus, ("Alice", "Reine"))]
        r = http.put(ADRESSES[cote], json={"membres": membres})
        assert r.status_code == 200, r.text


@pytest.mark.parametrize(
    "champs", [{"actif": False}, {"statut": StatutUtilisateur.admin_technique}]
)
def test_le_rapprochement_ne_juge_qu_un_compte_que_l_annuaire_peut_porter(moteur, champs):
    """Ouvert, ou déjà lié à une fiche ; tout autre se lit comme un compte absent."""
    http, _ = client_http(moteur, CONSEIL)
    with Session(moteur) as s:
        alice_id = compte(s, nom="Durand", prenom="Alice").id

    def lu(ident: int) -> dict:
        saisie = {"prenom": "Paul", "nom": "Martin", "user_id": ident}
        r = http.get("/admin/annuaire/rapprochement", params=saisie)
        assert r.status_code == 200, r.text
        return r.json()

    assert lu(alice_id)["lien_a_revoir"] is True
    _fermer(moteur, alice_id, **champs)
    assert lu(alice_id) == lu(999_999)
    #  Liée avant la fermeture, d'un côté ou de l'autre, la fiche se juge toujours.
    for modele in FICHES.values():
        with Session(moteur) as s:
            fiche = _fiche(s, modele, "Alice", user_id=alice_id)
            assert lu(alice_id)["lien_a_revoir"] is True
            s.delete(fiche)
            s.commit()
