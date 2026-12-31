"""Le matériel et les clés de la copropriété (#4362) : qui les voit, qui les a, ce qu'il reste.

Ce que le lot promet :
- le conseil et l'administration seulement, à toute route et jusqu'à la photo ;
- un exemplaire ne sort pas deux fois, et se passe de main en main sans revenir à sa place ;
- la dernière personne à avoir eu un objet se lit encore après son retour ;
- « perdu » se compte une fois, quel que soit le geste qui l'a dit.
- un consommable est un stock : on en prend, on en remet, et rien n'attend son retour.

Les noms et les lieux sont inventés (dépôt public).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlmodel import Session, select

from app.main import app
from app.models.core import Notification, RoleUtilisateur, Utilisateur
from app.models.materiel import QUANTITE_MAX, STOCK_MAX, DetentionObjet, ObjetCommun
from app.models.prestataires import Prestataire
from app.utils import horloge
from app.utils.archivage import est_archivable
from app.utils.materiel import gestes
from tests.aides_concurrence import au_moment_de_valider
from tests.aides_horloge import il_y_a_jours
from tests.aides_http import client_http
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`
from tests.aides_photos import photo_localisee

EXTERIEUR = {
    "fonction": "Jardinier",
    "nom": "Camille Exemple",
    "telephone": "0600000000",
    "courriel": "camille@exemple.test",
}


@pytest.fixture(name="conseil")
def conseil_fixture(moteur):
    http, ident = client_http(moteur, RoleUtilisateur.conseil_syndical)
    http.ident = ident
    return http


def _creer(http, **champs) -> dict:
    corps = {"nature": "cle", "libelle": "Local vélos", "rangement": "Boîte à clés", **champs}
    r = http.post("/materiel", json=corps)
    assert r.status_code == 201, r.text
    return r.json()


def _geste(http, chemin: str, attendu: int = 200, **corps) -> dict:
    r = http.post(f"/materiel/{chemin}", json=corps)
    assert r.status_code == attendu, r.text
    return r.json()


# ── Qui ──────────────────────────────────────────────────────────────────────


def _routes_du_paquet() -> list[tuple[str, str]]:
    return [
        (methode, chemin)
        for chemin, gestes in app.openapi()["paths"].items()
        if chemin.startswith("/materiel")
        for methode in gestes
    ]


def test_personne_d_autre_que_le_conseil(moteur, conseil):
    """🔴 Toutes les routes, relevées au contrat : une route neuve entre dans le contrôle."""
    objet = _creer(conseil)
    routes = _routes_du_paquet()
    assert len(routes) >= 14
    refus = {
        RoleUtilisateur.propriétaire: 403,
        RoleUtilisateur.résident: 403,
        None: 401,
    }
    for role, attendu in refus.items():
        http, _ = client_http(moteur, role)
        for methode, chemin in routes:
            url = chemin.format(objet_id=objet["id"], detention_id=1)
            r = http.request(methode, url, json={})
            assert r.status_code == attendu, (role, methode, chemin, r.status_code)


def test_seule_l_administration_supprime_et_aux_archives(moteur, conseil):
    objet = _creer(conseil)
    admin, _ = client_http(moteur, RoleUtilisateur.admin)
    url = f"/materiel/{objet['id']}"
    assert conseil.delete(url).status_code == 403
    assert admin.delete(url).status_code == 409
    assert conseil.patch(f"{url}/archivage", json={"archivee": True}).status_code == 204
    assert admin.delete(url).status_code == 204
    assert conseil.get("/materiel/archives").json() == []


# ── La fiche ─────────────────────────────────────────────────────────────────


def test_un_nom_et_un_rangement_suffisent(conseil):
    premiere, seconde = _creer(conseil), _creer(conseil, libelle="Chaufferie")
    tondeuse = _creer(conseil, nature="materiel", libelle="Tondeuse", rangement="Local jardin")
    assert [o["repere"] for o in (premiere, seconde, tondeuse)] == ["C-01", "C-02", "M-01"]
    assert premiere["quantite"] == premiere["disponibles"] == 1
    assert premiere["etat"] == "disponible"
    assert premiere["ouvre_libelle"] == "", (
        "on ne sait pas : on ne dit pas « toute la copropriété »"
    )
    r = conseil.post("/materiel", json={"nature": "cle", "libelle": "  ", "rangement": "Ici"})
    assert r.status_code == 422, "un nom fait de blancs n'est pas un nom"


def test_un_repere_ne_sert_qu_une_fois(conseil):
    _creer(conseil, repere="12B")
    corps = {"nature": "cle", "libelle": "Toit", "rangement": "Ici", "repere": "12B"}
    r = conseil.post("/materiel", json=corps)
    assert r.status_code == 409 and "repère" in r.json()["detail"]
    autre = _creer(conseil)
    assert conseil.patch(f"/materiel/{autre['id']}", json={"repere": "12B"}).status_code == 409


def test_le_repere_suit_le_plus_grand_numero_meme_archive(conseil):
    """Deux trousseaux étiquetés pareil : un numéro libéré ne se redonne pas."""
    _creer(conseil)
    seconde = _creer(conseil)
    conseil.patch(f"/materiel/{seconde['id']}/archivage", json={"archivee": True})
    assert _creer(conseil)["repere"] == "C-03"


def test_ce_que_la_cle_ouvre_se_dit_et_se_controle(conseil):
    cle = _creer(conseil, perimetre_cible=["bat:1"])
    assert cle["ouvre_libelle"]
    r = conseil.patch(f"/materiel/{cle['id']}", json={"perimetre_cible": ["nulle-part"]})
    assert r.status_code == 422
    vide = conseil.patch(f"/materiel/{cle['id']}", json={"perimetre_cible": []}).json()
    assert vide["perimetre_cible"] == [] and vide["ouvre_libelle"] == ""


def test_une_correction_ne_touche_que_ce_qu_elle_envoie(conseil):
    cle = _creer(conseil, note="Serrure dure", quantite=3)
    url = f"/materiel/{cle['id']}"
    corrigee = conseil.patch(url, json={"rangement": "Loge"}).json()
    assert (corrigee["rangement"], corrigee["note"], corrigee["quantite"]) == (
        "Loge",
        "Serrure dure",
        3,
    )
    assert conseil.patch(url, json={"note": ""}).json()["note"] is None
    assert conseil.patch(url, json={"rangement": None}).json()["rangement"] == "Loge"


def test_la_quantite_ne_passe_pas_sous_ce_qui_est_sorti(conseil):
    cle = _creer(conseil, quantite=3)
    _geste(conseil, f"{cle['id']}/prendre")
    _geste(conseil, f"{cle['id']}/perdre")
    url = f"/materiel/{cle['id']}"
    assert conseil.patch(url, json={"quantite": 1}).status_code == 422
    assert conseil.patch(url, json={"quantite": 2}).json()["disponibles"] == 0


# ── Prendre, confier, rendre ─────────────────────────────────────────────────


def test_je_prends_je_rends(conseil):
    cle = _creer(conseil)
    prise = _geste(conseil, f"{cle['id']}/prendre")
    (sortie,) = prise["sorties"]
    assert prise["etat"] == "sorti" and prise["disponibles"] == 0
    assert sortie["moi"] is True and sortie["genre"] == "compte"
    attendu = horloge.aujourd_hui() + timedelta(days=7)
    assert sortie["retour_prevu"] == attendu.isoformat()

    _geste(conseil, f"{cle['id']}/prendre", attendu=409)
    rendue = _geste(conseil, f"prets/{sortie['id']}/rendre")
    assert rendue["etat"] == "disponible" and rendue["sorties"] == []
    assert rendue["derniere"]["nom"] == sortie["nom"], "la dernière personne à l'avoir eue"
    assert rendue["vu_par_nom"], "rendre, c'est l'avoir eue sous les yeux"
    _geste(conseil, f"prets/{sortie['id']}/rendre", attendu=409)


def test_deux_exemplaires_deux_detenteurs(moteur, conseil):
    cle = _creer(conseil, quantite=2)
    autre, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    _geste(conseil, f"{cle['id']}/prendre")
    lue = _geste(autre, f"{cle['id']}/prendre")
    assert [s["moi"] for s in lue["sorties"]] == [False, True]
    _geste(autre, f"{cle['id']}/prendre", attendu=409)


def test_de_main_en_main(moteur, conseil):
    """Celui qui la reçoit la prend à l'autre : elle ne repasse pas par sa place."""
    cle = _creer(conseil)
    (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"]
    autre, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    passee = _geste(autre, f"{cle['id']}/prendre", detention_id=sortie["id"])
    (nouvelle,) = passee["sorties"]
    assert nouvelle["moi"] is True and nouvelle["id"] != sortie["id"]
    assert passee["derniere"]["id"] == sortie["id"]


def test_confier_a_quelqu_un_sans_compte(moteur, conseil):
    """Ses coordonnées servent à le joindre : elles partent au retour, son nom reste."""
    cle = _creer(conseil)
    confiee = _geste(conseil, f"{cle['id']}/confier", personne_exterieure=EXTERIEUR)
    (sortie,) = confiee["sorties"]
    assert (sortie["genre"], sortie["nom"], sortie["fonction"]) == (
        "exterieur",
        "Camille Exemple",
        "Jardinier",
    )
    assert sortie["telephone"] and sortie["courriel"]
    derniere = _geste(conseil, f"prets/{sortie['id']}/rendre")["derniere"]
    assert derniere["nom"] == "Camille Exemple"
    assert derniere["telephone"] is None and derniere["courriel"] is None
    with Session(moteur) as s:
        assert s.get(DetentionObjet, sortie["id"]).courriel is None


def test_confier_a_une_entreprise_ou_a_un_compte(moteur, conseil):
    with Session(moteur) as s:
        active = Prestataire(nom="Ascenseurs Exemple", specialite="Ascenseur")
        archivee = Prestataire(nom="Exemple", specialite="Toiture", actif=False)
        s.add_all([active, archivee])
        s.commit()
        ids = active.id, archivee.id
    cle = _creer(conseil, quantite=3)
    url = f"{cle['id']}/confier"
    chez = _geste(conseil, url, prestataire_id=ids[0], sans_retour=True)["sorties"][0]
    assert (chez["genre"], chez["nom"], chez["retour_prevu"]) == (
        "prestataire",
        "Ascenseurs Exemple",
        None,
    )
    _geste(conseil, url, attendu=422, prestataire_id=ids[1])
    _geste(conseil, url, attendu=422)
    _geste(conseil, url, attendu=422, prestataire_id=ids[0], personne_exterieure=EXTERIEUR)
    _, resident = client_http(moteur, RoleUtilisateur.résident)
    _geste(conseil, url, utilisateur_id=resident)
    _geste(conseil, url, attendu=404, utilisateur_id=999_999)


def test_a_qui_l_on_confie_l_apprend_sans_rien_reveler(moteur, conseil):
    """🔴 La cloche d'un résident ne dit ni ce que la clé ouvre, ni où elle se range."""
    cle = _creer(conseil, libelle="Chaufferie", rangement="Tiroir de la loge")
    _, resident = client_http(moteur, RoleUtilisateur.résident)
    _geste(conseil, f"{cle['id']}/confier", utilisateur_id=resident)
    with Session(moteur) as s:
        (cloche,) = s.exec(select(Notification)).all()
    assert cloche.destinataire_id == resident and cloche.lien is None
    assert cle["repere"] in cloche.titre
    dit = f"{cloche.titre} {cloche.corps}"
    assert "Chaufferie" not in dit and "loge" not in dit


def test_je_prends_ne_me_previent_pas(moteur, conseil):
    cle = _creer(conseil)
    _geste(conseil, f"{cle['id']}/prendre")
    with Session(moteur) as s:
        assert s.exec(select(Notification)).all() == []


def test_la_date_de_retour_se_change(conseil):
    cle = _creer(conseil)
    (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"]
    url = f"/materiel/prets/{sortie['id']}"
    demain = (horloge.aujourd_hui() + timedelta(days=1)).isoformat()
    hier = (horloge.aujourd_hui() - timedelta(days=1)).isoformat()
    assert (
        conseil.patch(url, json={"retour_prevu": demain}).json()["sorties"][0]["retour_prevu"]
        == demain
    )
    assert conseil.patch(url, json={"retour_prevu": hier}).status_code == 422
    assert (
        conseil.patch(url, json={"retour_prevu": None}).json()["sorties"][0]["retour_prevu"] is None
    )
    assert conseil.patch(url, json={}).status_code == 422, "rien d'envoyé n'est pas « jamais »"


# ── La tournée ───────────────────────────────────────────────────────────────


def test_perdue_puis_retrouvee(conseil):
    cle = _creer(conseil, quantite=2)
    (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"]
    perdue = _geste(conseil, f"{cle['id']}/perdre", detention_id=sortie["id"])
    assert (perdue["perdus"], perdue["disponibles"], perdue["etat"]) == (1, 1, "disponible")
    assert perdue["derniere"]["perdu"] is True
    toutes = _geste(conseil, f"{cle['id']}/perdre")
    assert (toutes["perdus"], toutes["etat"]) == (2, "introuvable")
    _geste(conseil, f"{cle['id']}/perdre", attendu=409)
    assert _geste(conseil, f"{cle['id']}/retrouver")["disponibles"] == 1
    _geste(conseil, f"{cle['id']}/retrouver")
    _geste(conseil, f"{cle['id']}/retrouver", attendu=409)


@pytest.mark.usefixtures("heure_hostile")
def test_un_an_sans_etre_vu(moteur, conseil):
    cle = _creer(conseil)
    assert cle["a_verifier"] is False
    with Session(moteur) as s:
        s.get(ObjetCommun, cle["id"]).cree_le = il_y_a_jours(366)
        s.commit()
    (lue,) = conseil.get("/materiel").json()
    assert lue["a_verifier"] is True
    vue = _geste(conseil, f"{cle['id']}/vu")
    assert vue["a_verifier"] is False and vue["vu_le"]


def test_en_panne_se_dit_et_se_leve(conseil):
    tondeuse = _creer(conseil, nature="materiel", libelle="Tondeuse")
    url = f"/materiel/{tondeuse['id']}"
    assert conseil.patch(url, json={"en_panne": True}).json()["etat"] == "en_panne"
    assert conseil.patch(url, json={"en_panne": False}).json()["etat"] == "disponible"


# ── Archives ─────────────────────────────────────────────────────────────────


def test_on_n_archive_pas_ce_qui_est_dehors(moteur, conseil):
    cle = _creer(conseil)
    (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"]
    archivage = f"/materiel/{cle['id']}/archivage"
    assert conseil.patch(archivage, json={"archivee": True}).status_code == 409
    _geste(conseil, f"prets/{sortie['id']}/rendre")
    assert conseil.patch(archivage, json={"archivee": True}).status_code == 204
    assert conseil.get("/materiel").json() == []
    (archivee,) = conseil.get("/materiel/archives").json()
    assert archivee["archivee"] is True
    _geste(conseil, f"{cle['id']}/prendre", attendu=409)
    with Session(moteur) as s:
        assert est_archivable("objet_commun", s.get(ObjetCommun, cle["id"]))


# ── Photos ───────────────────────────────────────────────────────────────────


def test_la_photo_se_lit_comme_la_fiche(moteur, conseil, disque_jetable):
    """🔴 Le trousseau et son étiquette se voient sur la photo : le conseil seulement."""
    r = conseil.post(
        "/uploads/fichier", files={"file": ("cle.jpg", photo_localisee(), "image/jpeg")}
    )
    url = r.json()["url"]
    cle = _creer(conseil, photos=[url, "https://ailleurs.invalid/x.jpg"])
    assert cle["photos_urls"] == [url], "une adresse étrangère n'entre pas"

    def ouvre(http):
        return http.get("/auth/verifier-acces", headers={"X-Forwarded-Uri": url}).status_code

    autre, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    proprio, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    assert (ouvre(autre), ouvre(proprio)) == (204, 404)
    sans = _geste(conseil, f"{cle['id']}/photos", retirer=[url])
    assert sans["photos_urls"] == []
    assert not (disque_jetable / url.removeprefix("/uploads/")).exists()


# ── Lecture ──────────────────────────────────────────────────────────────────


def test_le_nombre_de_requetes_ne_suit_pas_le_nombre_d_objets(moteur, conseil):
    from sqlalchemy import event

    def compter() -> int:
        vues: list[str] = []

        def voir(_c, _cur, instruction, *_):
            vues.append(instruction)

        event.listen(moteur, "before_cursor_execute", voir)
        try:
            assert conseil.get("/materiel").status_code == 200
        finally:
            event.remove(moteur, "before_cursor_execute", voir)
        return len(vues)

    def ajouter(n: int) -> None:
        for _ in range(n):
            cle = _creer(conseil, quantite=2)
            _geste(conseil, f"{cle['id']}/confier", personne_exterieure=EXTERIEUR)
            (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"][1:]
            _geste(conseil, f"prets/{sortie['id']}/rendre")

    ajouter(2)
    peu = compter()
    ajouter(8)
    assert compter() == peu


def test_l_historique_se_lit_du_plus_recent(conseil):
    cle = _creer(conseil)
    ids = []
    for _ in range(3):
        (sortie,) = _geste(conseil, f"{cle['id']}/prendre")["sorties"]
        _geste(conseil, f"prets/{sortie['id']}/rendre")
        ids.append(sortie["id"])
    lu = conseil.get(f"/materiel/{cle['id']}/historique").json()
    assert [d["id"] for d in lu] == ids[::-1]


# ── Le stock d'un consommable (#4415) ────────────────────────────────────────


def _ampoules(http, **champs) -> dict:
    return _creer(http, nature="consommable", libelle="Ampoule E27", quantite=2, **champs)


def test_on_prend_dans_le_stock_jusqu_a_l_epuiser(moteur, conseil):
    ampoules = _ampoules(conseil)
    assert (ampoules["repere"], ampoules["disponibles"]) == ("S-01", 2)
    assert ampoules["etat"] == "disponible"

    reste = _geste(conseil, f"{ampoules['id']}/consommer")
    assert (reste["quantite"], reste["disponibles"], reste["etat"]) == (1, 1, "disponible")
    #  La date, jamais le nom : personne ne le rendra (#4420).
    assert reste["vu_le"] is not None and reste["vu_par_nom"] is None
    vide = _geste(conseil, f"{ampoules['id']}/consommer")
    assert (vide["quantite"], vide["etat"], vide["a_verifier"]) == (0, "epuise", False)
    _geste(conseil, f"{ampoules['id']}/consommer", attendu=409)

    #  Rien n'attend de retour : aucune détention, donc aucun rappel ni aucun nom gardé.
    assert vide["sorties"] == [] and vide["derniere"] is None
    with Session(moteur) as s:
        assert s.exec(select(DetentionObjet)).all() == []


def test_deux_prises_simultanees_en_retirent_deux(moteur, conseil, monkeypatch):
    chemin = _ampoules(conseil)["id"]
    with Session(moteur) as s, ThreadPoolExecutor(max_workers=1) as fil:
        acteur = s.get(Utilisateur, conseil.ident)
        au_moment_de_valider(monkeypatch, s, fil, lambda: _geste(conseil, f"{chemin}/consommer"))
        gestes.consommer(s, chemin, acteur)
    (relu,) = conseil.get("/materiel").json()
    assert (relu["quantite"], relu["etat"]) == (0, "epuise")


def test_un_stock_ne_tombe_pas_en_panne(moteur, conseil):
    url = f"/materiel/{_ampoules(conseil)['id']}"
    assert conseil.patch(url, json={"en_panne": True}).status_code == 422
    #  Une panne posée avant ce refus se lève encore.
    with Session(moteur) as s:
        s.exec(select(ObjetCommun)).one().en_panne = True
        s.commit()
    assert conseil.patch(url, json={"en_panne": False}).json()["etat"] == "disponible"


def test_reapprovisionner_ajoute_au_stock(conseil):
    ampoules = _ampoules(conseil)
    chemin = f"{ampoules['id']}/reapprovisionner"
    assert _geste(conseil, chemin, nombre=10)["disponibles"] == 12
    _geste(conseil, chemin, attendu=422, nombre=0)
    _geste(conseil, chemin, attendu=422, nombre=STOCK_MAX)
    (relu,) = conseil.get("/materiel").json()
    assert relu["quantite"] == 12


@pytest.mark.parametrize("geste", ["prendre", "confier", "perdre"])
def test_un_consommable_ne_se_prete_ni_ne_se_perd(conseil, geste):
    ampoules = _ampoules(conseil)
    corps = {"personne_exterieure": EXTERIEUR} if geste == "confier" else {}
    _geste(conseil, f"{ampoules['id']}/{geste}", attendu=422, **corps)
    (relu,) = conseil.get("/materiel").json()
    assert (relu["quantite"], relu["perdus"], relu["sorties"]) == (2, 0, [])


@pytest.mark.parametrize("nature", ["cle", "materiel"])
def test_ce_qui_se_rend_n_est_pas_un_stock(conseil, nature):
    objet = _creer(conseil, nature=nature, quantite=3)
    _geste(conseil, f"{objet['id']}/consommer", attendu=422)
    _geste(conseil, f"{objet['id']}/reapprovisionner", attendu=422, nombre=1)
    (relu,) = conseil.get("/materiel").json()
    assert relu["quantite"] == 3


@pytest.mark.parametrize(
    ("nature", "quantite", "attendu"),
    [
        ("consommable", 0, 201),
        ("consommable", STOCK_MAX, 201),
        ("cle", 0, 422),
        ("cle", QUANTITE_MAX, 201),
        ("materiel", QUANTITE_MAX + 1, 422),
    ],
)
def test_la_quantite_suit_la_nature(conseil, nature, quantite, attendu):
    corps = {"nature": nature, "libelle": "Pile AA", "rangement": "Loge", "quantite": quantite}
    assert conseil.post("/materiel", json=corps).status_code == attendu


def test_un_stock_aux_archives_ne_bouge_plus(conseil):
    ampoules = _ampoules(conseil)
    archivage = conseil.patch(f"/materiel/{ampoules['id']}/archivage", json={"archivee": True})
    assert archivage.status_code == 204
    _geste(conseil, f"{ampoules['id']}/consommer", attendu=409)
    _geste(conseil, f"{ampoules['id']}/reapprovisionner", attendu=409, nombre=1)
