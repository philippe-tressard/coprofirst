"""La politique dit l'accès d'une montre et d'une télévision, tel que le code le donne (#4073).

Ses durées, ce que chaque appareil lit et ce qui s'en garde se confrontent au code.
"""

from __future__ import annotations

import re

import pytest
from sqlmodel import Session, select

from app.auth.jetons_appareil import PORTEES
from app.auth.jetons_rafraichissement import fermer_apres_rejeu
from app.models.core import RoleUtilisateur, Utilisateur
from app.models.ecrans import Television
from app.models.jetons import JetonAvertissement, JetonMontre
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.seed.contenus_legaux_appareils import APPAREILS_RELIES
from app.utils.mots_de_passe import poser_mot_de_passe
from tests.aides_appareils import jeton_de_tv, relier_un_telephone
from tests.aides_http import base_http, client_http

CLE = "politique_confidentialite"


def _lu(texte: str) -> str:
    return re.sub(r"<[^>]+>", "", texte).replace("\xa0", " ")


LU = _lu(APPAREILS_RELIES)

#: Les textes acceptés par Philippe (#4073, et #4072 pour la fin du second) : les changer est
#: sa décision.
SOUMIS = (
    "Montre et télévision reliées à votre compte : si vous en reliez une, ce site lui donne un "
    "accès qui lui est propre, pour lire et non pour écrire à votre place. La montre lit vos "
    "notifications ; la télévision lit vos notifications, le Fil et la Communauté, avec "
    "leurs photos et documents, que toute personne devant l'écran peut voir. Pour une montre, le site garde son type, une empreinte "
    "de cet accès, une autre qui change avec votre mot de passe sans permettre de le retrouver, "
    "et les dates de sa création et de sa fin. Pour une télévision, il garde le nom que vous lui "
    "donnez, une empreinte de cet accès, et les dates de sa création, de sa fin et de sa "
    "dernière lecture, que montre votre profil. L'accès d'une montre cesse au bout de 30 jours "
    "si votre téléphone ne le renouvelle pas, celui d'une télévision après 30 jours sans "
    "lecture ; il est ensuite effacé. Il est aussi effacé quand vos sessions sont fermées par "
    "sécurité (par exemple après un "
    "changement de mot de passe ou le retrait d'une passkey) et quand votre compte est supprimé. L'application retire l'accès de la montre quand vous vous "
    "déconnectez du téléphone ; la télévision, elle, reste reliée : vous la retirez depuis votre "
    "profil.",
    "au moyen d'un accès propre à votre téléphone qui n'ouvre que la dernière alerte. Le site "
    "garde une empreinte de cet accès, une autre qui change avec votre mot de passe sans "
    "permettre de le retrouver, et les dates de sa création et de sa fin. Selon les réglages "
    "d'aperçu de votre téléphone, ce détail peut apparaître sur l'écran verrouillé.",
    "L'enregistrement d'un téléphone pour les notifications est retiré à la déconnexion, quand "
    "vos sessions sont fermées par sécurité (par exemple après un "
    "changement de mot de passe ou le retrait d'une passkey), quand votre compte est désactivé ou supprimé, et après 60 jours sans que "
    "l'application l'ait renouvelé. L'accès qui permet au téléphone de lire la dernière alerte "
    "est effacé avec cet enregistrement ; il cesse de servir au plus tard 60 jours après sa "
    "création, puis est effacé.",
)

#: Ce que chaque appareil lit, dit par la puce ; le reste est déclaré, avec sa raison.
LECTURES_DITES = {
    "montre": {"/notifications": "La montre lit vos notifications"},
    "tv": {
        "/notifications": "la télévision lit vos notifications",
        "/flux": "le Fil",
        "/sondages": "la Communauté",
        "/sondages/{sondage_id}": "la Communauté",
        "/idees": "la Communauté",
        "/annonces": "la Communauté",
    },
}
TUES = {
    "/langue": "le choix d'interface, rien d'autre du compte",
    "/telemetry/collect": "la mesure d'audience, que sa propre puce décrit",
    "/auth/verifier-acces": "les photos et documents, que la puce dit",
    "/uploads/{cle:path}": "les photos et documents, que la puce dit",
}


def test_les_passages_sont_ceux_soumis_et_se_servent_une_fois():
    assert LU == SOUMIS[0]
    lu = _lu(DEFAULT_LEGAL[CLE])
    for passage in SOUMIS:
        assert lu.count(passage) == 1


def test_les_durees_annoncees_sont_celles_du_code():
    montre, tv = PORTEES["montre"], PORTEES["tv"]
    assert f"L'accès d'une montre cesse au bout de {montre.duree.days} jours" in LU
    assert not montre.glissante, "« si votre téléphone ne le renouvelle pas » serait faux"
    assert f"celui d'une télévision après {tv.duree.days} jours sans lecture" in LU
    assert tv.glissante, "« sans lecture » serait faux"
    alerte = PORTEES["avertissement"]
    assert f"au plus tard {alerte.duree.days} jours après sa création" in SOUMIS[2]
    assert not alerte.glissante


@pytest.mark.parametrize("portee", LECTURES_DITES)
def test_chaque_lecture_ouverte_est_dite(portee):
    ouvertes = {chemin for _, chemin in PORTEES[portee].routes}
    dites = LECTURES_DITES[portee]
    assert ouvertes - set(TUES) == set(dites), "relire la puce : un appareil lit autre chose"
    for phrase in dites.values():
        assert phrase in LU


def test_ce_qui_se_garde_est_ce_que_dit_la_puce():
    """Une colonne de plus se dit, ou ne se garde pas."""
    commun = {"id", "utilisateur_id", "empreinte", "cree_le", "expire_le"}
    assert set(JetonMontre.model_fields) == commun | {"plateforme", "empreinte_compte"}
    assert set(Television.model_fields) == commun | {"nom", "vu_le"}
    assert set(JetonAvertissement.model_fields) == commun - {"utilisateur_id"} | {
        "appareil_id",
        "empreinte_compte",
    }


FERMETURES = {
    "mot de passe": lambda s, u: poser_mot_de_passe(s, u, "Nouveau-secret-2026!"),
    "session suspecte": lambda s, u: fermer_apres_rejeu(s, u.id),
}


@pytest.mark.parametrize("fermeture", FERMETURES)
def test_des_sessions_fermees_par_securite_effacent_les_trois_acces(fermeture):
    """La ligne part, elle ne se tait pas seulement. Une passkey retirée passe par la même
    porte, `revoquer_sessions` (`test_passkeys.py`). La déconnexion, elle, laisse la TV (`test_televisions.py`)."""
    with base_http(cles_etrangeres=True) as moteur:
        telephone, ident = client_http(moteur, RoleUtilisateur.résident)
        relier_un_telephone(telephone)
        assert telephone.post("/montres", json={"plateforme": "watchos"}).status_code == 201
        jeton_de_tv(moteur, telephone)
        with Session(moteur) as s:
            tables = (JetonMontre, Television, JetonAvertissement)
            assert [len(s.exec(select(t)).all()) for t in tables] == [1, 1, 1]
            FERMETURES[fermeture](s, s.get(Utilisateur, ident))
            s.commit()
            assert [len(s.exec(select(t)).all()) for t in tables] == [0, 0, 0]
