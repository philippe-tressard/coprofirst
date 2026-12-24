"""Ce qu'un objet PORTE, sa lecture le REND — les huit lectures de #1563.

## Le défaut (audit du 02/10/2026)

#1092 avait corrigé `ticket_read`, qui construisait `TicketRead` colonne par
colonne : un champ déclaré au schéma et oublié dans l'appel part à sa valeur par
défaut, sans un mot. Le garde-fou de #1092 ne regardait que `TicketRead`, et
huit autres lectures recopiaient encore leurs colonnes une à une — dont deux
écrites deux fois (`patrimoine`, `diagnostics`).

L'une perdait déjà quelque chose : `evol_read` ne rendait ni `assiste_ia` ni
`contenu_origine`. Le fil d'une affaire n'a donc jamais montré la marque
« rédigé avec l'assistant » ni le « Message d'origine » d'une réponse reçue
par courriel, alors que l'écran (`RubriqueHistorique`) les affiche tous deux.

## Ce que ce fichier vérifie

Pour chaque lecture convertie, sur un objet représentatif — chaque colonne
posée à une valeur qui n'est pas son défaut —, la sortie JSON ENTIÈRE, champ par
champ. Les valeurs attendues sont celles de l'ancienne écriture, relevées avant
la conversion ; seuls `assiste_ia` et `contenu_origine` de l'historique
diffèrent, et c'est le correctif.

La lecture de l'arbre des périmètres (`PerimetreRead`) vit à côté, dans
`test_lectures_perimetres.py` — sortie le 01/11/2026 (#2450), quand les champs
`copiable` et `deplacements` ont fait passer ce fichier au-delà de 500 lignes.

La règle qui empêche la recopie de revenir est un contrôle de forme :
`test_lecture_colonne_par_colonne.py`.
"""

from __future__ import annotations

from datetime import date, datetime

from app.models.core import (
    Batiment,
    ContratEntretien,
    Copropriete,
    DiagnosticRapport,
    DiagnosticType,
    LocationBail,
    Lot,
    Prestataire,
    StatutBail,
    TicketEvolution,
    TypeLot,
    Vigik,
)
from tests.aides_base import compte

QUAND = datetime(2026, 10, 1, 9, 30)


def _json(lu) -> object:
    if isinstance(lu, list):
        return [_json(x) for x in lu]
    return lu.model_dump(mode="json")


def _poser(session, *objets):
    for o in objets:
        session.add(o)
    session.commit()
    for o in objets:
        session.refresh(o)
    return objets


# ── diagnostics : DiagnosticTypeRead (liste et bascule) ───────────────────────


def _type_diagnostic(session):
    admin = compte(session, prefixe="admin")
    t = DiagnosticType(
        code="dpe",
        nom="Essai",
        texte_legislatif="Art. L126-26",
        frequence="10 ans",
        ordre=4,
        non_applicable=False,
    )
    _poser(session, t)
    r = DiagnosticRapport(
        diagnostic_type_id=t.id,
        titre="Rapport 2025",
        date_rapport=date(2025, 6, 1),
        fichier_nom="dpe.pdf",
        taille_octets=1234,
        mime_type="application/pdf",
        synthese="Classe C",
        publie_par_id=admin.id,
        publie_le=QUAND,
    )
    _poser(session, r)
    return admin, t


def test_diagnostic_type_read_liste_et_bascule(session):
    from app.routers.diagnostics import (
        DiagnosticTypeNonApplicableUpdate,
        list_types,
        toggle_non_applicable,
    )

    admin, t = _type_diagnostic(session)
    liste = _json(list_types(session=session, _=admin))
    bascule = _json(
        toggle_non_applicable(
            t.id, DiagnosticTypeNonApplicableUpdate(non_applicable=True), session=session, _=admin
        )
    )
    assert liste == [ATTENDU_DIAGNOSTIC], liste
    assert bascule == {**ATTENDU_DIAGNOSTIC, "non_applicable": True}, bascule


# ── tickets : TicketEvolutionRead ─────────────────────────────────────────────


def test_evolution_read_rend_toutes_ses_colonnes(session):
    from app.routers.tickets.commun import evol_read

    auteur = compte(session, prefixe="auteur", prenom="Jeanne", nom="DURAND")
    (e,) = _poser(
        session,
        TicketEvolution(
            ticket_id=41,
            type="commentaire",
            contenu="Voici",
            ancien_statut="ouvert",
            nouveau_statut="en_cours",
            auteur_id=auteur.id,
            cree_le=QUAND,
            fichiers_urls='["/uploads/a.pdf"]',
            perimetre_cible='["bat-a"]',
            contenu_origine="Bonjour, voici le devis.",
            assiste_ia=True,
        ),
    )
    lu = _json(evol_read(e, session, statut_avant="ouvert"))
    assert lu == {**ATTENDU_EVOLUTION, "id": e.id, "auteur_id": auteur.id}, lu


def test_evolution_read_sans_perimetre_rend_none_et_non_liste_vide(session):
    """#497 : « n'en parle pas » (`None`) n'est pas « plus aucun périmètre »."""
    from app.routers.tickets.commun import evol_read

    auteur = compte(session, prefixe="auteur")
    (e,) = _poser(session, TicketEvolution(ticket_id=1, type="etat", auteur_id=auteur.id))
    lu = evol_read(e, session)
    assert lu.perimetre_cible is None and lu.fichiers_urls == []


# ── L'aide elle-même : `utils/lecture.lire_objet` ─────────────────────────────


def test_lire_objet_refuse_un_derive_que_le_schema_ne_declare_pas():
    """Pydantic ignorerait la clé : le champ n'atteindrait jamais l'API."""
    import pytest

    from app.routers.lots import LotRead
    from app.utils.lecture import lire_objet

    lot = Lot(id=1, numero="12", type=TypeLot.cave)
    with pytest.raises(TypeError, match="batiment_libelle"):
        lire_objet(LotRead, lot, type="cave", batiment_libelle="Bât. B")


def test_lire_objet_le_derive_prime_sur_l_attribut_et_se_valide():
    from app.routers.lots import LotRead
    from app.utils.lecture import lire_objet

    lot = Lot(id=1, numero="12", type=TypeLot.cave, etage=3)
    lu = lire_objet(LotRead, lot, type="parking", etage="4", box=False)
    assert (lu.type, lu.etage, lu.numero) == ("parking", 4, "12")


# ── lots et bailleur : LotRead, AccesOut, BailLocataireOut, LocataireInfo ─────


def _lot_et_batiment(session):
    (bat,) = _poser(session, Batiment(copropriete_id=1, numero="B"))
    (lot,) = _poser(
        session,
        Lot(
            batiment_id=bat.id,
            numero="12",
            type=TypeLot.appartement,
            type_appartement="T3",
            etage=2,
            superficie=61.5,
        ),
    )
    return bat, lot


def test_lot_read(session):
    from app.routers.lots import _situe, lot_read

    _, lot = _lot_et_batiment(session)
    assert _json(lot_read(lot, _situe(session, lot, "fr"), langue="fr")) == {
        **ATTENDU_LOT,
        "id": lot.id,
        "batiment_id": lot.batiment_id,
    }


def _bail(session):
    bailleur = compte(session, prefixe="bailleur", prenom="Paul", nom="BAILLEUR", telephone="0102")
    locataire = compte(session, prefixe="locataire", prenom="Alice", nom="LOCATAIRE")
    bat, lot = _lot_et_batiment(session)
    (bail,) = _poser(
        session,
        LocationBail(
            lot_id=lot.id,
            bailleur_id=bailleur.id,
            locataire_id=locataire.id,
            date_entree=date(2026, 1, 1),
            date_sortie_prevue=date(2027, 1, 1),
            statut=StatutBail.actif,
        ),
    )
    (badge,) = _poser(
        session,
        Vigik(code="V-9", lot_id=lot.id, chez_locataire=True, bail_id=bail.id, cree_le=QUAND),
    )
    return bailleur, locataire, lot, bail, badge


def test_acces_out(session):
    from app.routers.bailleur.acces import _sortie

    _, _, lot, bail, badge = _bail(session)
    lu = _json(_sortie(session, {lot.id: lot}, "vigik", badge, langue="fr", recommande=True))
    attendu = {**ATTENDU_ACCES, "id": badge.id, "lot_id": lot.id, "bail_id": bail.id}
    assert lu == {**attendu, "recommande": True}, lu


def test_bail_locataire_out(session):
    from app.routers.bailleur.vue_locataire import mon_bail

    bailleur, locataire, lot, bail, badge = _bail(session)
    lu = _json(mon_bail(user=locataire, session=session))
    acces = {**ATTENDU_ACCES, "id": badge.id, "lot_id": lot.id, "bail_id": bail.id}
    #  `mon-bail` passe une carte de lots VIDE : le badge y sort sans type ni
    #  libellé de lot. C'est l'existant, relevé tel quel — pas l'objet de #1563.
    acces |= {"lot_type": None, "lot_libelle_type": None, "lot_label": None}
    attendu = {
        **ATTENDU_BAIL,
        "id": bail.id,
        "lot_id": lot.id,
        "bailleur_email": bailleur.email,
        "acces": [acces],
    }
    assert lu == attendu, lu


def test_locataire_info(session):
    from app.auth.adresse_compte import adresse_masquee
    from app.models.core import StatutUtilisateur
    from app.routers.bailleur.baux import search_locataire
    from tests.conftest import requete_de_test

    bailleur = compte(session, prefixe="bailleur")
    locataire = compte(
        session,
        prefixe="loc",
        prenom="Alice",
        nom="LOCATAIRE",
        actif=False,
        statut=StatutUtilisateur.locataire,
    )
    requete = requete_de_test("/bailleur/search-locataire", "GET")
    lus = _json(search_locataire(requete, q=locataire.email, user=bailleur, session=session))
    attendu = {
        "id": locataire.id,
        "nom": "LOCATAIRE",
        "prenom": "Alice",
        "nom_affiche": "Alice LOCATAIRE",
        "email_masque": adresse_masquee(locataire.email),
    }
    assert lus == [{**attendu, "actif": False}], lus


# ── copropriété : ContratCandidat ─────────────────────────────────────────────


def test_contrat_candidat(session):
    from app.routers.copropriete import contrats_candidats

    admin = compte(session, prefixe="admin")
    (copro,) = _poser(session, Copropriete(nom="Copro", adresse="1 rue"))
    (presta,) = _poser(session, Prestataire(nom="Assureur", specialite="assurance"))
    (contrat,) = _poser(
        session,
        ContratEntretien(
            copropriete_id=copro.id,
            prestataire_id=presta.id,
            type_equipement="assurance",
            libelle="Multirisque",
            numero_contrat="MR-42",
            date_debut=date(2025, 3, 1),
            actif=False,
        ),
    )
    lus = _json(contrats_candidats("assurance", session=session, _=admin))
    assert lus == [{**ATTENDU_CONTRAT, "id": contrat.id}], lus


# ── Les sorties attendues — relevées sur l'ancienne écriture ──────────────────

#: Un nœud tel que l'ancienne écriture le rendait, puis ce qui change par nœud.
ATTENDU_DIAGNOSTIC = {
    "id": 1,
    "code": "dpe",
    "nom": "Essai",
    "texte_legislatif": "Art. L126-26",
    "frequence": "10 ans",
    "ordre": 4,
    "non_applicable": False,
    "rapports": [
        {
            "id": 1,
            "diagnostic_type_id": 1,
            "titre": "Rapport 2025",
            "date_rapport": "2025-06-01",
            "fichier_nom": "dpe.pdf",
            "taille_octets": 1234,
            "mime_type": "application/pdf",
            "synthese": "Classe C",
            "publie_le": "2026-10-01T09:30:00",
        }
    ],
}
ATTENDU_EVOLUTION = {
    "type": "commentaire",
    "contenu": "Voici",
    "ancien_statut": "ouvert",
    "nouveau_statut": "en_cours",
    "nouveau_statut_libelle": "Chez le syndic",
    "auteur_nom": "Jeanne DURAND",
    "cree_le": "2026-10-01T09:30:00",
    "fichiers_urls": ["/uploads/a.pdf"],
    #  🔴 Les deux champs que l'ancienne écriture perdait (`None` et `False`).
    "contenu_origine": "Bonjour, voici le devis.",
    "assiste_ia": True,
    "ticket_id": 41,
    "perimetre_cible": ["bat-a"],
    #  Le lieu précisé, nommé par le serveur (#2633) — un code hors de l'arbre se
    #  rend tel quel (`perimetre_label_un`).
    "perimetre_precise_libelle": "bat-a",
    "statut_avant": "ouvert",
    #  Sans lecteur ni affaire, aucun geste n'est offert (#2646).
    "peut_modifier": False,
    "peut_supprimer": False,
    #  Hors de la correction du Suivi, l'entrée ne dit rien de l'affaire (#2715).
    "affaire_suivie": None,
    "affaire_suivie_libelle": "",
    "etat_propose": None,
    "etat_propose_libelle": "",
}
ATTENDU_LOT = {
    "numero": "12",
    "box": False,
    "type": "appartement",
    "type_appartement": "T3",
    "etage": 2,
    "superficie": 61.5,
    "batiment_nom": "Bât. B",
    "batiment_situation": "Bât. B",
    "est_logement_de_reference": False,
    "type_lien": None,
    #  La désignation du règlement (#2212) : la nature se déduit du type tant que
    #  l'état descriptif ne l'a pas posée ; les tantièmes ne se montrent qu'à qui
    #  les lit (`None`, jamais une liste vide trompeuse).
    "nature": "logement",
    "numero_usage": None,
    "designation_reglement": None,
    "nom_courant": None,
    "circulation": None,
    "perimetres": [],
    "quotes_parts": None,
    "explication": None,
    "alertes": [],
    #  Les libellés servis au site et à l'app iOS (#2507, `utils/libelles_lot`).
    "libelle_type": "Appartement",
    "libelle_type_complet": "Appartement – T3",
    "libelle_nature": "Logement",
    "nom_du_lot": "Logement (lot\u00a012)",
    "etage_libelle": "2ème",
    "etage_libelle_complet": "2ème étage",
}
ATTENDU_ACCES = {
    "code": "V-9",
    "type": "vigik",
    "lot_type": "appartement",
    "lot_libelle_type": "Appartement",
    "lot_label": "Bât. B — Appartement (lot\u00a012)",
    "statut": "actif",
    "chez_locataire": True,
    "eligible_transfert": False,
    "recommande": False,
    "motif_non_eligible": None,
    "cree_le": "2026-10-01T09:30:00",
}
ATTENDU_BAIL = {
    "lot_numero": "12",
    "lot_nom": "Appartement (lot\u00a012)",
    "lot_type": "appartement",
    "lot_type_appartement": "T3",
    "lot_libelle_type_complet": "Appartement – T3",
    "lot_etage": 2,
    "lot_etage_libelle": "2ème",
    "lot_etage_libelle_complet": "2ème étage",
    "lot_superficie": 61.5,
    #  🔴 L'ancienne écriture lisait `Batiment.nom`, qui n'existe pas : la route
    #  levait (500) dès que le lot du bail avait un bâtiment.
    "lot_batiment_nom": "Bât. B",
    "lot_batiment_situation": "Bât. B",
    "bailleur_nom": "BAILLEUR",
    "bailleur_prenom": "Paul",
    #  « Prénom NOM » servi (#2633).
    "bailleur_nom_affiche": "Paul BAILLEUR",
    "bailleur_telephone": "0102",
    "date_entree": "2026-01-01",
    "date_entree_connue": True,
    "date_sortie_prevue": "2027-01-01",
    "statut": "actif",
}
ATTENDU_CONTRAT = {
    "libelle": "Multirisque",
    "prestataire": "Assureur",
    "numero_contrat": "MR-42",
    "date_debut": "2025-03-01",
    "actif": False,
}
