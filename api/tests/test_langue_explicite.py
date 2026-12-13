"""Aucun libellé servi ne retombe sur le français sans le dire (#3389).

Une fonction « à langue » (`langue: str = LANGUE_PAR_DEFAUT`) rend le français à qui
oublie de lui passer la langue — sans un mot. C'est la CLASSE du défaut de #3389 : l'état
d'une affaire (`libelle_etat`) et son échéance étaient servis en français au lecteur
anglais, la traduction existant au catalogue. Plutôt qu'une correction champ par champ,
ce contrôle refuse tout appel qui laisse la langue à son défaut (`aides_langue_explicite`).

Ce qui reste en français À DESSEIN, ou n'est pas encore traduit, est déclaré ci-dessous :
un PLAFOND par fichier et par fonction, qui ne fait que baisser. Un appel de plus échoue ;
un appel de moins échoue aussi, pour que le plafond baisse avec lui. Passer `langue`
explicitement — `LANGUE_PAR_DEFAUT` compris, pour un texte qui reste français (le compte
rendu du conseil, un courriel du seed) — suffit à sortir de la liste : la décision se lit
alors à l'appel.
"""

from __future__ import annotations

from tests.aides_langue_explicite import appels_sans_langue, schemas_rendus_sans_langue

#: `fichier:fonction` → appels tolérés sans langue au 13/12/2026. À résorber : #3392 (les
#: libellés servis restants : catégorie des badges du fil, référentiels, lots, rôles,
#: reporting, la phrase de la correction du Suivi) ; le reste est un texte du serveur qui
#: reste en français (compte rendu du conseil, seed des courriels, journal).
TOLERES: dict[str, int] = {
    "inscription/constat.py:datetime_longue": 1,
    #  Titre de cloche traduit à la pose par `cloche.rediger` : composé en français, il se
    #  traduit entier par la section `notifications` ; lui passer `langue` le traduirait
    #  deux fois (13/12/2026, #3389 ; appels venus de #3322).
    "routers/acces/resident.py:libelle_type_acces": 1,
    "routers/admin/acces.py:libelle_type_acces": 1,
    "routers/admin/acces.py:libelle_categorie": 2,
    "routers/admin/acces.py:libelle_statut_commande": 1,
    "routers/admin/acces.py:libelle_type_lot": 1,
    "routers/admin/annuaire.py:etage_label": 1,
    "routers/admin/utilisateurs.py:libelle_role": 3,
    "routers/bailleur/acces.py:etage_label": 1,
    "routers/bailleur/acces.py:libelle_type_lot": 1,
    "routers/copropriete.py:libelle_exercice": 1,
    "routers/flux/commun.py:libelle_categorie": 1,
    "routers/flux/points_conseil.py:date_longue": 1,
    "routers/flux/tickets.py:duree_jhm": 1,
    "routers/lots.py:etage_label": 2,
    "routers/lots.py:libelle_type_lot": 2,
    "routers/lots_etat_descriptif.py:libelle_type_lot": 1,
    "routers/lots_imports.py:libelle_type_lot": 1,
    "routers/tickets/correction.py:libelle_categorie": 2,
    "routers/tickets/correction.py:libelle_role": 1,
    "routers/tickets/historique_courriel.py:datetime_longue_paris": 2,
    "routers/tickets/recherche.py:libelle_categorie": 1,
    "routers/tickets/referentiels.py:libelle_categorie": 1,
    "routers/tickets/suite_sections.py:libelle_etat": 1,
    "seed/contenus_legaux.py:duree_conservation": 2,
    "seed/contenus_legaux_conservation.py:duree_conservation": 1,
    "seed/emails/fragments.py:bonjour": 2,
    "seed/emails/fragments.py:historique_discret": 1,
    "seed/emails/fragments.py:historique_sobre": 1,
    "seed/emails/fragments.py:historique_titre": 1,
    "seed/emails/fragments.py:signature_cs": 1,
    "seed/emails/tickets.py:cadre_commentaire": 2,
    "seed/emails/vie_collective.py:cadre_commentaire": 2,
    "utils/adoption.py:libelle_role": 1,
    "utils/adoption.py:libelle_statut": 1,
    "utils/annonce_hall.py:date_longue": 1,
    "utils/annuaire.py:etage_label": 1,
    "utils/auto_match_service.py:libelle_statut": 1,
    "utils/carnet_entretien.py:libelle_categorie": 1,
    "utils/conservation_archive.py:libelle_categorie": 1,
    "utils/fusion_en_cours.py:date_longue": 1,
    "utils/fusion_en_cours_ia.py:libelle_categorie": 1,
    "utils/libelles_lot.py:libelle_type_lot": 2,
    "utils/logement.py:etage_label": 2,
    "utils/lots_explication.py:etage_label": 1,
    "utils/points_conseil_etats.py:date_longue": 1,
    "utils/points_conseil_pdf.py:date_longue": 1,
    "utils/points_conseil_pdf.py:datetime_longue": 1,
    "utils/points_conseil_pdf.py:document_html": 1,
    "utils/points_conseil_pdf.py:libelle_role": 1,
    "utils/points_conseil_pdf.py:libelle_statut": 1,
    "utils/points_conseil_pdf.py:tableau_html": 1,
    "utils/points_conseil_pdf.py:tete_html": 1,
    "utils/points_conseil_seance.py:date_longue": 1,
    "utils/points_conseil_seance.py:datetime_longue": 1,
    "utils/points_conseil_seance.py:libelle_categorie": 1,
    "utils/points_conseil_validation.py:date_longue": 1,
    "utils/question_reglement/texte.py:date_longue": 1,
    "utils/reponse_courriel.py:datetime_longue_paris": 1,
    "utils/reponses.py:libelle_role": 1,
    "utils/reponses.py:libelle_statut_court": 1,
    "utils/retour_comptes.py:libelle_statut": 1,
    "utils/sante_plateforme.py:datetime_longue": 1,
    "utils/sources_affiche.py:libelle_categorie": 1,
    "utils/suivi_affaires/releve.py:libelle_categorie": 1,
    "utils/synthese_affaire/agregats.py:libelle_categorie": 1,
    "utils/synthese_affaire/rassemblement.py:libelle_categorie": 1,
    "utils/synthese_contrat.py:datetime_longue_paris": 1,
    "utils/telemetrie_canaux.py:libelle_appareil": 1,
    "utils/telemetrie_canaux.py:libelle_canal": 2,
    "utils/visibility/socle.py:libelle_role": 1,
}


def test_aucun_appel_neuf_ne_laisse_la_langue_au_francais():
    oublis = appels_sans_langue()
    assert sum(oublis.values()) >= 50, "relevé trop maigre : la détection ne voit plus rien"
    neufs = sorted(
        f"{cle} : {n} appel(s), {TOLERES.get(cle, 0)} toléré(s)"
        for cle, n in oublis.items()
        if n > TOLERES.get(cle, 0)
    )
    assert not neufs, (
        "langue laissée à son défaut — passer `langue` (celle de la requête, "
        "`langue_de_la_requete`, ou de l'envoi, `langue_des_envois`) :\n" + "\n".join(neufs)
    )


def test_le_plafond_baisse_avec_les_corrections():
    oublis = appels_sans_langue()
    perimes = sorted(
        f"{cle} : {TOLERES[cle]} toléré(s), {oublis.get(cle, 0)} trouvé(s)"
        for cle in TOLERES
        if oublis.get(cle, 0) < TOLERES[cle]
    )
    assert not perimes, "plafonds à baisser dans `TOLERES` :\n" + "\n".join(perimes)


def test_un_schema_a_libelles_se_rend_dans_la_langue():
    """Un champ calculé (`statut_libelle`…) lit la langue que la lecture pose
    (`schemas_libelles_langue`) : un schéma rendu sans elle parle français à tous."""
    fautifs = schemas_rendus_sans_langue()
    assert not fautifs, "schéma rendu sans `.dans_la_langue(langue)` :\n" + "\n".join(fautifs)
