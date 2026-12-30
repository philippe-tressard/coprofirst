"""La purge de chaque jour, sur toute installation (#4107).

Une purge ne se rattrape pas : chaque borne se joue ici par l'ENTRÉE de la tâche, jamais par
la règle qu'elle appelle — la ligne d'un jour trop jeune reste, celle d'un jour trop vieille
part. Les lignes que la politique servie n'annonce pas restent, même échues.
"""

from __future__ import annotations

import re
import threading
from collections import Counter
from datetime import datetime, time, timedelta

import pytest
from sqlmodel import Session, select

from app.models.acces import VigikImport
from app.models.appareils import Appareil
from app.auth.remise_app import DUREE, GARDE
from app.models.connexion_app import CodeConnexionApp
from app.models.core import HistoriqueEmail, HistoriqueMaintenance, WhatsAppLog
from app.models.courriel import (
    CourrielAClasser,
    CourrielReleve,
    RelanceCourriel,
    VersementCourriel,
)
from app.models.delegations import Delegation, StatutDelegation
from app.models.ia import AppelIA
from app.models.jetons import EmailVerificationToken, PasswordResetToken, RefreshToken
from app.models.identites import TentativeExterne
from app.models.passkeys import DefiPasskey
from app.models.whatsapp import WhatsAppScheduled
from app.seed.contenus_legaux import DEFAULT_LEGAL
from app.utils import conservation_donnees as conservation
from app.utils import horloge, maintenance, purges_quotidiennes, rattrapage, taches
from app.utils.courriel_journal import CONSERVATION_RELEVES_JOURS
from app.utils.llm_journal import limite_conservation
from app.utils.maintenance import CONSERVATION_COURRIELS_JOURS, FAMILLES
from app.utils.purges_quotidiennes import (
    DE_COTE,
    ECHUES_SANS_USAGE,
    FAMILLES_DU_JOUR,
    ID_TACHE,
    SILENCE,
    dernier_passage_reussi,
    pendant_la_bascule,
    problemes_purges,
    purger_chaque_jour,
)
from app.utils.push.appareils import ABANDON_JOURS
from tests.aides_base import moteur_de_test
from tests.aides_compose import RACINE

pytestmark = pytest.mark.avec_base  # lit le dépôt ET exige la base (#3172)

#: 10:00 à Paris, hors de toute fenêtre : l'instant que lisent la tâche et ses règles.
MAINTENANT = datetime(2026, 12, 21, 9, 0)
UN_JOUR = timedelta(days=1)


@pytest.fixture(name="moteur")
def moteur_fixture(monkeypatch):
    moteur = moteur_de_test()
    monkeypatch.setattr("app.database.engine", moteur)
    monkeypatch.setattr(horloge, "maintenant", lambda: MAINTENANT)
    monkeypatch.setattr(horloge, "aujourd_hui", lambda: MAINTENANT.date())
    return moteur


def _ecrire(moteur, *lignes) -> None:
    with Session(moteur) as s:
        s.add_all(lignes)
        s.commit()


# ── Les bornes ──────────────────────────────────────────────────────────────


def _delegation(jour):
    return Delegation(
        mandant_id=1,
        aidant_id=2,
        motif="",
        statut=StatutDelegation.revoquee,
        revoque_le=jour,
    )


#: (clé du rapport, durée en jours, la ligne à un instant donné, le modèle).
SUPPRIMEES = [
    ("tokens", 0, lambda d: RefreshToken(user_id=1, token=str(d), expires_at=d), RefreshToken),
    (
        "appareils",
        ABANDON_JOURS,
        lambda d: Appareil(utilisateur_id=1, jeton=str(d), abonnement=str(d), vu_le=d),
        Appareil,
    ),
    (
        "emails",
        CONSERVATION_COURRIELS_JOURS,
        lambda d: HistoriqueEmail(code="essai", destinataire="a@exemple.test", cree_le=d),
        HistoriqueEmail,
    ),
    (
        "releves",
        CONSERVATION_RELEVES_JOURS,
        lambda d: CourrielReleve(
            releve_le=d, expediteur="a@exemple.test", decision="ignore", motif="x"
        ),
        CourrielReleve,
    ),
    (
        "a_classer",
        CONSERVATION_RELEVES_JOURS,
        lambda d: CourrielAClasser(releve_id=1, cree_le=d),
        CourrielAClasser,
    ),
    (
        "relances",
        conservation.CONSERVATION_RELANCES_JOURS,
        lambda d: RelanceCourriel(jeton=str(d), cree_le=d),
        RelanceCourriel,
    ),
    (
        "tentatives",
        0,
        lambda d: TentativeExterne(
            demande=str(d), navigateur="n", expire_le=d, fournisseur="google", usage="connexion"
        ),
        TentativeExterne,
    ),
    (
        "codes_app",
        0,
        lambda d: CodeConnexionApp(
            empreinte=str(d),
            utilisateur_id=1,
            condense_app="c",
            empreinte_compte="e",
            session_id="s",
            expire_le=d,
        ),
        CodeConnexionApp,
    ),
    ("defis", 0, lambda d: DefiPasskey(defi=str(d), usage="connexion", expire_le=d), DefiPasskey),
    ("delegations", conservation.CONSERVATION_DELEGATIONS_JOURS, _delegation, Delegation),
]


@pytest.mark.parametrize("cle, jours, ligne, modele", SUPPRIMEES, ids=[s[0] for s in SUPPRIMEES])
def test_un_jour_trop_jeune_reste_un_jour_trop_vieux_part(moteur, cle, jours, ligne, modele):
    limite = MAINTENANT - timedelta(days=jours)
    with Session(moteur) as s:
        jeune, vieille = ligne(limite + UN_JOUR), ligne(limite - UN_JOUR)
        s.add_all([jeune, vieille])
        s.commit()
        attendue = jeune.id

    comptes = purger_chaque_jour()

    assert comptes is not None and comptes[cle] == 1
    with Session(moteur) as s:
        assert [x.id for x in s.exec(select(modele))] == [attendue]


def test_un_code_d_app_echu_reste_le_temps_de_reconnaitre_un_rejeu(moteur):
    """Gardé `GARDE` à compter de sa remise, soit neuf minutes après son échéance : effacé
    plus tôt, un code volé présenté une seconde fois ne fermerait plus la session."""
    ligne = next(s[2] for s in SUPPRIMEES if s[0] == "codes_app")
    borne = MAINTENANT + DUREE - GARDE
    with Session(moteur) as s:
        s.add(ligne(borne + timedelta(minutes=1)))
        s.add(ligne(borne - timedelta(minutes=1)))
        s.commit()
    purger_chaque_jour()
    with Session(moteur) as s:
        assert [c.expire_le for c in s.exec(select(CodeConnexionApp))] == [
            borne + timedelta(minutes=1)
        ]


def test_les_noms_s_effacent_a_leur_jour_et_la_ligne_reste(moteur):
    versement = MAINTENANT - timedelta(days=conservation.CONSERVATION_VERSEMENTS_JOURS)
    importe = MAINTENANT - timedelta(days=conservation.CONSERVATION_NOMS_IMPORT_JOURS)
    for nom, ecart in (("Jeune", UN_JOUR), ("Vieux", -UN_JOUR)):
        _ecrire(
            moteur,
            VersementCourriel(
                ticket_id=1,
                transfere_par_id=1,
                premier_nom=f"{nom} Exemple",
                cree_le=versement + ecart,
            ),
            VigikImport(nom_proprietaire=f"{nom} Exemple", code=nom, importe_le=importe + ecart),
        )

    comptes = purger_chaque_jour()

    assert comptes is not None and (comptes["versements"], comptes["imports"]) == (1, 1)
    with Session(moteur) as s:
        assert Counter(v.premier_nom for v in s.exec(select(VersementCourriel))) == {
            "Jeune Exemple": 1,
            None: 1,
        }
        assert {v.code: v.nom_proprietaire for v in s.exec(select(VigikImport))} == {
            "Jeune": "Jeune Exemple",
            "Vieux": conservation.NOM_EFFACE,
        }


#: Les familles de la maintenance entière, réécrites par paquets avec ce lot : la borne de
#: chacune, l'instant exact où une ligne devient trop vieille.
DU_DIMANCHE = [
    (
        "historique",
        MAINTENANT - timedelta(days=365),
        lambda d: HistoriqueMaintenance(tache="maintenance", cree_le=d),
        HistoriqueMaintenance,
    ),
    (
        "ia",
        limite_conservation(MAINTENANT),
        lambda d: AppelIA(cree_le=d, usage="description", fournisseur="essai", modele="essai"),
        AppelIA,
    ),
    (
        "prt",
        MAINTENANT,
        lambda d: PasswordResetToken(user_id=1, token=str(d), expires_at=d),
        PasswordResetToken,
    ),
    (
        "verifications",
        MAINTENANT,
        lambda d: EmailVerificationToken(user_id=1, token=str(d), expires_at=d),
        EmailVerificationToken,
    ),
]


@pytest.mark.parametrize("cle, limite, ligne, modele", DU_DIMANCHE, ids=[s[0] for s in DU_DIMANCHE])
def test_la_maintenance_entiere_garde_les_memes_bornes(moteur, cle, limite, ligne, modele):
    with Session(moteur) as s:
        jeune, a_la_borne, vieille = ligne(limite + UN_JOUR), ligne(limite), ligne(limite - UN_JOUR)
        s.add_all([jeune, a_la_borne, vieille])
        s.commit()
        attendues = {jeune.id, a_la_borne.id}
    comptes, erreurs = maintenance.purger()
    assert erreurs == [] and comptes[cle] == 1
    with Session(moteur) as s:
        assert {x.id for x in s.exec(select(modele))} == attendues


@pytest.mark.parametrize("modele", [PasswordResetToken, EmailVerificationToken])
def test_un_lien_utilise_part_avant_son_echeance(moteur, modele):
    demain = MAINTENANT + UN_JOUR
    _ecrire(
        moteur,
        modele(user_id=1, token="utilise", expires_at=demain, used=True),
        modele(user_id=1, token="valide", expires_at=demain),
    )
    maintenance.purger()
    with Session(moteur) as s:
        assert [j.token for j in s.exec(select(modele))] == ["valide"]


def test_la_maintenance_garde_les_six_derniers_envois_whatsapp(moteur):
    _ecrire(
        moteur,
        *(WhatsAppLog(message=str(i), envoye_le=MAINTENANT - i * UN_JOUR) for i in range(8)),
    )
    assert maintenance.purger()[0]["whatsapp"] == 2
    with Session(moteur) as s:
        assert {w.message for w in s.exec(select(WhatsAppLog))} == set("012345")


def test_la_maintenance_garde_le_message_programme_de_moins_de_24_heures(moteur):
    """La maintenance recopiait la règle sans le verrou du jour : après son passage, un
    message programmé pouvait repartir dans le groupe."""
    _ecrire(moteur, WhatsAppScheduled(id=1, label="Essai", message="m", cron_rule="3eme_samedi"))
    _ecrire(
        moteur,
        *(WhatsAppLog(message=f"récent {i}", envoye_le=MAINTENANT) for i in range(6)),
        *(
            WhatsAppLog(message=nom, scheduled_id=prevu, envoye_le=MAINTENANT - timedelta(hours=h))
            for nom, prevu, h in (("23 h", 1, 23), ("25 h", 1, 25), ("non programmé", None, 23))
        ),
    )
    assert maintenance.purger()[0]["whatsapp"] == 2
    with Session(moteur) as s:
        restants = {w.message for w in s.exec(select(WhatsAppLog))}
    assert restants == {*(f"récent {i}" for i in range(6)), "23 h"}


# ── Un premier passage en retard : des paquets bornés, un compte juste ───────


def test_un_retard_part_par_paquets_et_se_compte_en_entier(moteur, monkeypatch):
    monkeypatch.setattr(maintenance, "PAQUET", 3)
    vieux = MAINTENANT - timedelta(days=400)
    _ecrire(
        moteur,
        *(
            HistoriqueEmail(code="x", destinataire="a@exemple.test", cree_le=vieux)
            for _ in "1234567"
        ),
        HistoriqueEmail(code="garde", destinataire="a@exemple.test", cree_le=MAINTENANT),
    )
    from sqlalchemy import event

    paquets = []

    @event.listens_for(moteur, "after_cursor_execute")
    def _relever(_c, curseur, requete, *_):
        if requete.startswith("DELETE FROM historique_email"):
            paquets.append(curseur.rowcount)

    comptes = purger_chaque_jour()
    assert paquets == [3, 3, 1]
    assert comptes is not None and comptes["emails"] == 7
    with Session(moteur) as s:
        assert [e.code for e in s.exec(select(HistoriqueEmail))] == ["garde"]


# ── Jamais deux passages, jamais une réplique, jamais pendant la bascule ─────


def test_deux_passages_ne_se_croisent_pas(moteur, monkeypatch):
    monkeypatch.setattr(maintenance, "ATTENTE_PURGE_S", 0.05)
    vieux = MAINTENANT - timedelta(days=400)
    _ecrire(moteur, HistoriqueEmail(code="x", destinataire="a@exemple.test", cree_le=vieux))
    verrou = maintenance._verrou()
    assert isinstance(verrou, type(threading.Lock()))
    with verrou:
        comptes, erreurs = maintenance.purger()
    assert set(comptes.values()) == {0} and "déjà en cours" in erreurs[0]
    comptes, erreurs = maintenance.purger()  # le verrou est rendu
    assert comptes["emails"] == 1 and erreurs == []


def test_le_verrou_de_processus_suffit_car_l_api_n_a_qu_un_processus():
    lancement = re.search(r"^exec uvicorn .*$", (RACINE / "api" / "start.sh").read_text(), re.M)
    assert lancement and "--workers" not in lancement[0]


@pytest.mark.parametrize("motif", ["la base est une réplique", "rôle de la base illisible"])
def test_une_base_interdite_ne_se_purge_pas_et_le_dit(moteur, monkeypatch, motif):
    monkeypatch.setattr(maintenance, "_base_interdite", lambda: motif)
    vieux = MAINTENANT - timedelta(days=400)
    _ecrire(moteur, HistoriqueEmail(code="x", destinataire="a@exemple.test", cree_le=vieux))
    comptes, erreurs = maintenance.purger()
    assert comptes["emails"] == 0 and erreurs == [motif]


def test_le_role_de_la_base_se_lit_vraiment(moteur, monkeypatch):
    assert maintenance._base_interdite() is None

    def _en_panne():
        raise OSError("base muette")

    monkeypatch.setattr(maintenance.contexte, "nouvelle_session", _en_panne)
    assert "illisible" in (maintenance._base_interdite() or "")


@pytest.mark.parametrize(
    "heure, dedans",
    [("00:44", False), ("00:45", True), ("03:00", True), ("04:29", True), ("04:30", False)],
)
@pytest.mark.parametrize("ete", [False, True], ids=["hiver", "ete"])
def test_la_fenetre_de_bascule_a_l_heure_de_paris(heure, dedans, ete):
    h, m = map(int, heure.split(":"))
    decalage = timedelta(hours=2 if ete else 1)
    jour = datetime(2026, 7 if ete else 12, 15)
    assert pendant_la_bascule(jour + timedelta(hours=h, minutes=m) - decalage) is dedans


def test_un_rattrapage_pendant_la_bascule_ne_touche_a_rien(moteur, monkeypatch):
    monkeypatch.setattr(horloge, "maintenant", lambda: datetime(2026, 12, 21, 1, 5))  # 02:05
    vieux = MAINTENANT - timedelta(days=400)
    _ecrire(moteur, HistoriqueEmail(code="x", destinataire="a@exemple.test", cree_le=vieux))
    assert purger_chaque_jour() is None
    with Session(moteur) as s:
        assert len(s.exec(select(HistoriqueEmail)).all()) == 1
        assert dernier_passage_reussi(s) is None, "le passage de 04:52 reste dû"


def test_la_fenetre_est_celle_des_scripts():
    script = (RACINE / "scripts/lib/lib-mep-nuit.sh").read_text(encoding="utf-8")

    def _lue(nom):
        trouve = re.search(rf'^{nom}="(\d\d):(\d\d)"', script, re.M)
        assert trouve, f"{nom} illisible : INCONNU"
        return time(int(trouve[1]), int(trouve[2]))

    assert purges_quotidiennes.FENETRE_BASCULE == (
        _lue("DERNIERE_FUSION"),
        _lue("FENETRE_BASCULE_FIN"),
    )


# ── La trace, le rattrapage et l'alerte ──────────────────────────────────────


def test_un_passage_laisse_sa_trace_et_l_alerte_se_tait(moteur, caplog):
    with Session(moteur) as s:
        assert len(problemes_purges(s)) == 1, "sans aucune trace, INCONNU se dit"
    with caplog.at_level("INFO", logger="hostachy.purges_quotidiennes"):
        purger_chaque_jour()
    ligne = next(m for m in caplog.messages if m.startswith("Purge quotidienne : "))
    assert all(f"{cle} 0" in ligne for cle in FAMILLES_DU_JOUR)
    with Session(moteur) as s:
        assert dernier_passage_reussi(s) == MAINTENANT
        assert problemes_purges(s) == []


def test_une_purge_qui_se_tait_ou_echoue_alerte(moteur, monkeypatch):
    purger_chaque_jour()
    monkeypatch.setattr(horloge, "maintenant", lambda: MAINTENANT + SILENCE + timedelta(minutes=1))
    with Session(moteur) as s:
        assert "aucun passage réussi depuis le 21/12/2026 à 10:00" in problemes_purges(s)[0]
    monkeypatch.setattr(purges_quotidiennes, "purger", lambda _c: ({"tokens": 0}, ["étape X"]))
    purger_chaque_jour()
    with Session(moteur) as s:
        assert "étape X" in problemes_purges(s)[0], "un échec n'est pas un passage"


def test_un_passage_manque_se_rattrape_au_demarrage():
    tache = next(t for t in rattrapage.taches_rattrapables() if t.job_id.startswith(ID_TACHE))
    assert tache.relancer is purger_chaque_jour
    assert ID_TACHE in taches.TACHES_PERMANENTES and ID_TACHE in taches.TACHES_HORS_DEMO


# ── Rien ne s'efface chaque jour que la politique n'annonce ──────────────────

#: Chaque clé jouée chaque jour, et le passage du gabarit servi qui en annonce la durée.
ANNONCES = {
    "codes_app": "Code qui connecte l'application depuis le navigateur",
    "tokens": "Tokens de rafraîchissement",
    "appareils": "après 60 jours sans que l'application l'ait renouvelé",
    "relances": "Réponses du syndic aux relances",
    "versements": "premier auteur",
    "delegations": "Délégations à un aidant",
    "imports": "Noms des tableaux importés",
    "presents": "effacés dès sa validation",
    "comptes_rendus": "effacés dès sa validation",
    "emails": "Historique des envois",
    "prt": "Liens envoyés par courriel",
    "verifications": "Liens envoyés par courriel",
    "whatsapp": "Messages diffusés au groupe de la résidence",
    "ia": "appels à l'assistant de rédaction",
    "historique": "compte rendu des tâches automatiques",
    "detentions": "le nom de la personne qui a eu un objet en main",
    "demandes_acces": "les commentaires, le motif d'un refus",
    "releves": "Journal des réponses reçues par courriel",
    "a_classer": "jusqu'à ce que le conseil syndical le classe",
    "demandes_acces": "sont effacés de la demande",
}


def test_chaque_famille_est_jouee_chaque_jour_ou_dit_pourquoi_non():
    cles = {cle for famille in FAMILLES for cle in famille.cles}
    assert cles == FAMILLES_DU_JOUR | set(DE_COTE)
    assert not FAMILLES_DU_JOUR & set(DE_COTE)
    for famille in FAMILLES:
        assert set(famille.cles) <= FAMILLES_DU_JOUR or not set(famille.cles) & FAMILLES_DU_JOUR, (
            f"{famille.libelle} : une étape se joue en entier"
        )


def test_chaque_famille_du_jour_est_annoncee_par_la_politique():
    texte = re.sub(r"<[^>]+>", " ", DEFAULT_LEGAL["politique_confidentialite"])
    texte = re.sub(r"\s+", " ", texte).replace("’", "'")
    assert set(ANNONCES) == FAMILLES_DU_JOUR - ECHUES_SANS_USAGE
    assert [c for c, passage in ANNONCES.items() if passage not in texte] == []
