"""La TV d'un compte (#3182) — appairée depuis le profil, elle reçoit ce que reçoit le téléphone.

Ce qui se lit ici est ce qui est REÇU (`standards/04` §14) :

- **la parité** : pour un même compte, chaque route que la portée « tv » ouvre rend au jeton
  de la TV exactement le corps qu'elle rend à la session du téléphone, moins ce que la portée
  RETIENT (`PORTEES["tv"].retenues`, #3390, détaillé par `test_television_sondage.py`) — un
  résident et un membre du conseil, sur des données qui ne sont pas vides, dont un objet que
  le compte ne voit pas ;
- **les fichiers** : la règle du porteur, telle quelle — un fichier lisible s'ouvre, celui
  d'une affaire confidentielle d'un voisin non ;
- **le cycle de vie** : tout profil appaire ; seule la personne voit et retire ses TV ; la
  déconnexion du téléphone ne la retire pas ; un mot de passe posé, la suppression du compte,
  un compte désactivé et 30 jours sans lecture, si. Un appairage confirmé suit la même règle.

Le balayage de TOUTES les routes, et le refus de toute écriture, vivent dans
`test_jetons_appareil.py`.
"""

from __future__ import annotations

import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import appairage_ecran, jetons_appareil
from app.auth.jetons_appareil import PORTEES
from app.auth.jetons_rafraichissement import revoquer_sessions
from app.auth.jetons_tv import TELEVISIONS_PAR_COMPTE
from app.auth.jwt import hash_password
from app.main import app
from app.models.core import (
    CommentaireSondage,
    Idee,
    OptionSondage,
    PetiteAnnonce,
    ReponseCommunaute,
    RoleUtilisateur,
    Sondage,
    Utilisateur,
    VoteIdee,
    VoteSondage,
)
from app.models.ecrans import Television
from app.models.notifications import Notification
from app.models.tickets import Ticket
from app.utils import horloge
from app.utils.suppression_compte import supprimer_compte
from tests.aides_appareils import jeton_de_tv
from tests.aides_base import compte, poser
from tests.aides_hasard import marque_unique
from tests.aides_http import client_http, connecter
from tests.aides_http import moteur_et_batiments_fixture  # noqa: F401 — la fixture `moteur`

MOT_DE_PASSE = "Television-Essai-1"


def _tv(brut: str) -> TestClient:
    return TestClient(app, headers={"Authorization": f"Bearer {brut}"})


def _cle() -> str:
    return f"fichiers/{uuid.uuid4().hex}_photo.jpg"


def _affaire(moteur, auteur_id: int, cle: str, **champs) -> int:
    (tid,) = poser(
        moteur,
        Ticket(
            numero=f"T-{marque_unique(8)}",
            titre=champs.pop("titre", "Fuite au sous-sol"),
            description="<p>Constat</p>",
            auteur_id=auteur_id,
            photos_urls=json.dumps([f"/uploads/{cle}"]),
            **champs,
        ),
    )
    return tid


def _contenu(moteur, lecteur_id: int) -> dict:
    """Un Fil, une Communauté et une cloche qui ne sont pas vides — et un objet que le
    lecteur ne voit pas (l'affaire confidentielle d'un voisin). La Communauté porte aussi
    ce qui est propre à une personne : les votes du lecteur, et le texte des voisins
    (commentaire, réponse libre, réponses à une idée et à une annonce)."""
    with Session(moteur) as s:
        voisin = compte(s, prefixe="voisin").id
    lisible, cachee = _cle(), _cle()
    _affaire(moteur, voisin, lisible)
    _affaire(moteur, voisin, cachee, titre="Confidentielle du voisin", confidentiel=True)
    (sid,) = poser(moteur, Sondage(question="Fête des voisins ?", auteur_id=voisin))
    oui, libre = poser(
        moteur,
        OptionSondage(sondage_id=sid, libelle="Oui", ordre=0),
        OptionSondage(sondage_id=sid, libelle="Autre", ordre=1, champ_libre=True),
    )
    idee, annonce = poser(
        moteur,
        Idee(titre="Composteur partagé", description="…", auteur_id=voisin),
        PetiteAnnonce(
            auteur_id=voisin,
            titre="Lave-linge presque neuf",
            description="<p>Contactez-moi</p>",
            contact_visible=True,
            photos_json=json.dumps([f"/uploads/{_cle()}"]),
        ),
    )
    poser(
        moteur,
        Notification(destinataire_id=lecteur_id, type="system", titre="Coupure d'eau jeudi"),
        VoteSondage(sondage_id=sid, option_id=oui, user_id=lecteur_id),
        VoteSondage(sondage_id=sid, option_id=libre, user_id=voisin, reponse_libre="En juin"),
        CommentaireSondage(sondage_id=sid, auteur_id=voisin, contenu="Je m'occupe des tables"),
        VoteIdee(idee_id=idee, user_id=lecteur_id),
        ReponseCommunaute(rubrique="idee", cible_id=idee, auteur_id=voisin, contenu="Bonne idée"),
        ReponseCommunaute(
            rubrique="annonce", cible_id=annonce, auteur_id=voisin, contenu="Encore dispo ?"
        ),
    )
    return {"sondage": sid, "lisible": lisible, "cachee": cachee}


def _chemins(sondage_id: int) -> list[str]:
    """Le chemin concret de chaque route JSON de LECTURE que la portée « tv » ouvre — les
    fichiers à part (ils se jugent par l'adresse demandée, `test_les_fichiers_suivent_la_regle…`),
    et sa seule écriture aussi, la mesure d'audience (`test_telemetrie_appareil_appaire.py`)."""
    concrets = {
        "/sondages/{sondage_id}": f"/sondages/{sondage_id}",
    }
    fichiers = {"/auth/verifier-acces", "/uploads/{cle:path}"}
    return sorted(
        concrets.get(g, g) for m, g in PORTEES["tv"].routes if m == "GET" and g not in fichiers
    )


# ── Ce que la TV reçoit ─────────────────────────────────────────────────────


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_la_tv_recoit_ce_que_recoit_le_telephone_du_meme_compte(moteur, role):
    telephone, ident = client_http(moteur, role)
    contenu = _contenu(moteur, ident)
    tv = _tv(jeton_de_tv(moteur, telephone))
    chemins = _chemins(contenu["sondage"])
    assert len(chemins) == 7, chemins  # dont `/langue`, la langue du compte (#3296)
    for chemin in chemins:
        attendu, recu = telephone.get(chemin), tv.get(chemin)
        assert attendu.status_code == 200, (chemin, attendu.text)
        assert recu.status_code == 200, (chemin, recu.text)
        #  La seule différence admise est la retenue DÉCLARÉE de la portée (#3390) : comparées
        #  hors des champs retenus — qu'un schéma peut rendre à leur défaut —, que juge
        #  `test_aucune_donnee_d_une_personne_ne_sort_vers_la_tv`.
        r = jetons_appareil.retenue("tv", "GET", chemin)
        recu_hors, attendu_hors = (
            (jetons_appareil.projeter(r, recu.json()), jetons_appareil.projeter(r, attendu.json()))
            if r
            else (recu.json(), attendu.json())
        )
        assert recu_hors == attendu_hors, f"{chemin} : la TV ne reçoit pas ce que reçoit le compte"
    #  Le Fil n'est pas vide, et l'affaire confidentielle du voisin n'y est pas — pour l'un
    #  comme pour l'autre : la TV ne voit ni plus ni moins que le compte.
    titres = [i.get("titre") for i in tv.get("/flux").json()["items"]]
    assert "Fuite au sous-sol" in titres, titres
    if role is RoleUtilisateur.résident:
        assert "Confidentielle du voisin" not in titres
    assert [n["titre"] for n in tv.get("/notifications").json()] == ["Coupure d'eau jeudi"]
    for chemin in ("/sondages", "/idees", "/annonces"):
        lu = tv.get(chemin)
        assert lu.status_code == 200, (chemin, lu.text)
        assert len(lu.json()) == 1, chemin


#: Ce qui est propre à une PERSONNE et ne sort jamais vers la TV, quelle que soit la route
#: (#3390, #3417) : le vote du compte, et le texte écrit par des personnes sous un contenu.
#: Limite : le contrôle lit ces NOMS de champs — un champ neuf de même nature, sous un autre
#: nom, s'ajoute ici.
CHAMPS_D_UNE_PERSONNE = frozenset({"mon_vote", "commentaires", "reponses", "reponses_libres"})


def _valeurs(corps, nom: str) -> list:
    """Chaque valeur servie sous la clé `nom`, à toute profondeur."""
    if isinstance(corps, dict):
        return [v for k, v in corps.items() if k == nom] + [
            x for v in corps.values() for x in _valeurs(v, nom)
        ]
    if isinstance(corps, list):
        return [x for v in corps for x in _valeurs(v, nom)]
    return []


@pytest.mark.parametrize("role", [RoleUtilisateur.résident, RoleUtilisateur.conseil_syndical])
def test_aucune_donnee_d_une_personne_ne_sort_vers_la_tv(moteur, role):
    """Sous la portée « tv », chaque route JSON ouverte sert ces champs vides ou nuls — et
    le téléphone du même compte les reçoit pleins, sans quoi le contrôle ne mesurerait rien."""
    telephone, ident = client_http(moteur, role)
    contenu = _contenu(moteur, ident)
    tv = _tv(jeton_de_tv(moteur, telephone))
    pleins = set()
    for chemin in _chemins(contenu["sondage"]):
        for nom in CHAMPS_D_UNE_PERSONNE:
            servis = [v for v in _valeurs(tv.get(chemin).json(), nom) if v]
            assert not servis, f"{chemin} sert `{nom}` à la TV : {servis}"
            if any(_valeurs(telephone.get(chemin).json(), nom)):
                pleins.add(nom)
    assert pleins == CHAMPS_D_UNE_PERSONNE, (
        f"le téléphone ne reçoit pas : {pleins ^ CHAMPS_D_UNE_PERSONNE}"
    )


def test_les_fichiers_suivent_la_regle_du_porteur(moteur):
    telephone, ident = client_http(moteur, RoleUtilisateur.résident)
    contenu = _contenu(moteur, ident)
    tv = _tv(jeton_de_tv(moteur, telephone))

    def code(http, cle):
        return http.get(
            "/auth/verifier-acces", headers={"X-Forwarded-Uri": f"/uploads/{cle}"}
        ).status_code

    assert code(tv, contenu["lisible"]) == code(telephone, contenu["lisible"]) == 204
    assert code(tv, contenu["cachee"]) == code(telephone, contenu["cachee"]) == 404
    #  Hors d'une installation commune, la route des fichiers ne sert rien — à personne.
    assert tv.get(f"/uploads/{contenu['lisible']}").status_code == 404


def test_la_reponse_d_appairage_dit_la_portee(moteur):
    tv = TestClient(app)
    demande = tv.post("/ecrans/appairage").json()
    personne, _ = client_http(moteur, RoleUtilisateur.propriétaire)
    confirme = personne.post(
        "/televisions", json={"code_court": demande["code_court"], "nom": " salon "}
    )
    assert confirme.status_code == 201 and confirme.json() == {"nom": "salon"}, confirme.text
    r = tv.post("/ecrans/appairage/jeton", json={"code_appareil": demande["code_appareil"]})
    assert r.status_code == 200 and r.json()["portee"] == "tv" and r.json()["jeton"]


# ── Qui appaire, qui voit, qui retire ───────────────────────────────────────


@pytest.mark.parametrize(
    "role",
    [
        RoleUtilisateur.résident,
        RoleUtilisateur.propriétaire,
        RoleUtilisateur.externe,
        RoleUtilisateur.conseil_syndical,
        RoleUtilisateur.admin,
    ],
)
def test_tout_profil_appaire_sa_tv(moteur, role):
    personne, _ = client_http(moteur, role)
    assert _tv(jeton_de_tv(moteur, personne)).get("/notifications").status_code == 200


def test_un_anonyme_ne_confirme_rien(moteur):
    demande = TestClient(app).post("/ecrans/appairage").json()
    r = TestClient(app).post("/televisions", json={"code_court": demande["code_court"], "nom": "x"})
    assert r.status_code == 401


def test_seule_la_personne_voit_et_retire_ses_tv(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    voisin, _ = client_http(moteur, RoleUtilisateur.résident)
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    brut = jeton_de_tv(moteur, personne, nom="salon")
    tv = _tv(brut)
    assert tv.get("/flux").status_code == 200

    (lue,) = personne.get("/televisions").json()
    assert set(lue) == {"id", "nom", "cree_le", "vu_le", "expire_le"} and lue["nom"] == "salon"
    assert lue["vu_le"] is not None, "la dernière lecture n'est pas notée"
    assert brut not in json.dumps(lue)
    assert voisin.get("/televisions").json() == []
    assert conseil.get("/ecrans").json() == [], "le conseil voit la TV d'un résident"
    assert voisin.delete(f"/televisions/{lue['id']}").status_code == 404
    assert tv.get("/flux").status_code == 200

    assert personne.delete(f"/televisions/{lue['id']}").status_code == 204
    assert tv.get("/flux").status_code == 401
    assert personne.get("/televisions").json() == []


def test_le_plafond_par_compte(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    poser(
        moteur,
        *(
            Television(
                utilisateur_id=ident,
                nom=f"TV {n}",
                empreinte=uuid.uuid4().hex,
                expire_le=horloge.maintenant() + timedelta(days=1),
            )
            for n in range(TELEVISIONS_PAR_COMPTE - 1)
        ),
    )
    #  La huitième : un code confirmé qu'aucune TV n'a encore échangé compte aussi.
    attente = TestClient(app).post("/ecrans/appairage").json()
    assert (
        personne.post(
            "/televisions", json={"code_court": attente["code_court"], "nom": "salon"}
        ).status_code
        == 201
    )
    demande = TestClient(app).post("/ecrans/appairage").json()
    r = personne.post(
        "/televisions", json={"code_court": demande["code_court"], "nom": "Une de trop"}
    )
    assert r.status_code == 409, r.text


def test_un_code_faux_ne_dit_rien(moteur):
    personne, _ = client_http(moteur, RoleUtilisateur.résident)
    r = personne.post("/televisions", json={"code_court": "BCDF-GHJK", "nom": "salon"})
    assert r.status_code == 404 and "Code inconnu" in r.json()["detail"]


# ── Ce qui retire une TV, et ce qui ne la retire pas ────────────────────────


def _connecte_par_mot_de_passe(moteur) -> tuple[TestClient, int]:
    """Un compte dont la session vient de la vraie connexion, et son identifiant."""
    with Session(moteur) as s:
        u = compte(s, prefixe="tv", hashed_password=hash_password(MOT_DE_PASSE), email_verifie=True)
        email, ident = u.email, u.id
    return connecter(email, MOT_DE_PASSE), ident


def test_la_deconnexion_du_telephone_ne_retire_pas_la_tv(moteur):
    telephone, _ = _connecte_par_mot_de_passe(moteur)
    tv = _tv(jeton_de_tv(moteur, telephone))
    assert telephone.post("/auth/logout").status_code == 200
    assert tv.get("/notifications").status_code == 200, "la déconnexion a retiré la TV"


def test_un_mot_de_passe_pose_retire_la_tv(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    tv = _tv(jeton_de_tv(moteur, personne))
    with Session(moteur) as s:
        revoquer_sessions(s, ident)
        s.commit()
    assert tv.get("/notifications").status_code == 401


def _appairage_confirme(personne: TestClient) -> str:
    """Un appairage que la personne a confirmé, et que la TV n'a pas encore échangé."""
    demande = TestClient(app).post("/ecrans/appairage").json()
    r = personne.post("/televisions", json={"code_court": demande["code_court"], "nom": "Salon"})
    assert r.status_code == 201, r.text
    return demande["code_appareil"]


def _echange(code_appareil: str):
    return TestClient(app).post("/ecrans/appairage/jeton", json={"code_appareil": code_appareil})


def _televisions(moteur, ident: int) -> list[Television]:
    with Session(moteur) as s:
        return list(s.exec(select(Television).where(Television.utilisateur_id == ident)).all())


def test_un_mot_de_passe_pose_retire_les_appairages_confirmes_du_compte(moteur):
    """Par la vraie route ; l'appairage d'un autre compte et celui que personne n'a confirmé
    restent."""
    personne, ident = _connecte_par_mot_de_passe(moteur)
    voisin, id_voisin = client_http(moteur, RoleUtilisateur.résident)
    le_sien, celui_du_voisin = _appairage_confirme(personne), _appairage_confirme(voisin)
    libre = TestClient(app).post("/ecrans/appairage").json()["code_appareil"]

    r = personne.post(
        "/auth/change-password",
        json={"mot_de_passe_actuel": MOT_DE_PASSE, "nouveau_mot_de_passe": "Television-Essai-2"},
    )
    assert r.status_code == 204, r.text

    refus = _echange(le_sien)
    assert refus.status_code == 400 and refus.json()["detail"] == "inconnu", refus.text
    assert _televisions(moteur, ident) == []
    assert _echange(celui_du_voisin).status_code == 200
    assert len(_televisions(moteur, id_voisin)) == 1
    assert _echange(libre).json()["detail"] == "en_attente"


def test_un_echange_attend_la_fermeture_des_sessions_en_cours(moteur):
    """L'échange prend la ligne (`with_for_update`) : arrivé pendant la fermeture, il l'attend,
    puis ne trouve plus rien."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    code = _appairage_confirme(personne)

    def echange():
        with Session(moteur) as s:
            return appairage_ecran.echanger(s, code, horloge.maintenant())

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        revoquer_sessions(s, ident)
        attente = fil.submit(echange)
        with pytest.raises(TimeoutError):
            attente.result(timeout=0.5)
        s.commit()
        assert attente.result(timeout=10) == (None, None, appairage_ecran.INCONNU)
    assert _televisions(moteur, ident) == []


def test_la_fermeture_des_sessions_attend_un_echange_en_cours(moteur, monkeypatch):
    """L'ordre inverse : la TV qui naît pendant la fermeture tombe avec les autres."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    code = _appairage_confirme(personne)

    def ferme():
        with Session(moteur) as s:
            revoquer_sessions(s, ident)
            s.commit()

    with ThreadPoolExecutor(1) as fil, Session(moteur) as s:
        valider = s.commit

        def commit():
            s.flush()
            fermeture = fil.submit(ferme)
            with pytest.raises(TimeoutError):
                fermeture.result(timeout=0.5)
            valider()
            fermeture.result(timeout=10)

        monkeypatch.setattr(s, "commit", commit)
        monkeypatch.setattr(s, "refresh", lambda _: None)
        appairage_ecran.echanger(s, code, horloge.maintenant())
    assert _televisions(moteur, ident) == []


def test_la_tv_part_avec_le_compte(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    tv = _tv(jeton_de_tv(moteur, personne))
    with Session(moteur) as s:
        supprimer_compte(s, ident)
        s.commit()
        assert s.exec(select(Television).where(Television.utilisateur_id == ident)).all() == []
    assert tv.get("/notifications").status_code == 401


def test_un_compte_supprime_avant_l_echange_ne_fait_naitre_ni_tv_ni_ecran(moteur):
    tv = TestClient(app)
    demande = tv.post("/ecrans/appairage").json()
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    assert (
        personne.post(
            "/televisions", json={"code_court": demande["code_court"], "nom": "salon"}
        ).status_code
        == 201
    )
    with Session(moteur) as s:
        supprimer_compte(s, ident)
        s.commit()
    r = tv.post("/ecrans/appairage/jeton", json={"code_appareil": demande["code_appareil"]})
    assert r.status_code == 400 and r.json()["detail"] == "inconnu", r.text
    conseil, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
    assert conseil.get("/ecrans").json() == [], "un appairage orphelin est devenu un écran de hall"


def test_un_compte_desactive_ferme_sa_tv(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    tv = _tv(jeton_de_tv(moteur, personne))
    with Session(moteur) as s:
        u = s.get(Utilisateur, ident)
        u.actif = False
        s.add(u)
        s.commit()
    assert tv.get("/notifications").status_code == 401


def test_un_mot_de_passe_temporaire_ferme_sa_tv(moteur):
    """Tant que le compte n'a pas changé son mot de passe temporaire, sa session ne lit
    rien d'autre (#3019) : sa TV pas davantage."""
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    tv = _tv(jeton_de_tv(moteur, personne))
    with Session(moteur) as s:
        u = s.get(Utilisateur, ident)
        u.mot_de_passe_a_changer = True
        s.add(u)
        s.commit()
    assert personne.get("/notifications").status_code == 403
    assert tv.get("/notifications").status_code == 401


def test_chaque_lecture_repousse_l_echeance_et_trente_jours_sans_lecture_la_retirent(moteur):
    personne, ident = client_http(moteur, RoleUtilisateur.résident)
    tv = _tv(jeton_de_tv(moteur, personne))
    with Session(moteur) as s:
        ligne = s.exec(select(Television).where(Television.utilisateur_id == ident)).one()
        ligne.expire_le = horloge.maintenant() + timedelta(days=1)
        s.add(ligne)
        s.commit()
    assert tv.get("/idees").status_code == 200
    with Session(moteur) as s:
        ligne = s.exec(select(Television).where(Television.utilisateur_id == ident)).one()
        assert ligne.expire_le > horloge.maintenant() + timedelta(days=29), (
            "l'échéance n'a pas glissé"
        )
        ligne.expire_le = horloge.maintenant() - timedelta(seconds=1)
        s.add(ligne)
        s.commit()
    assert tv.get("/idees").status_code == 401
    with Session(moteur) as s:
        assert jetons_appareil.purger_echus(s, horloge.maintenant()) >= 1
        s.commit()
        assert s.exec(select(Television).where(Television.utilisateur_id == ident)).all() == []
    assert PORTEES["tv"].duree == timedelta(days=30) and PORTEES["tv"].glissante
