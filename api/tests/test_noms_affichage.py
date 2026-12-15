"""« Prénom NOM » — la règle d'affichage d'une personne, servie aux deux clients.

## Pourquoi ce test (31/08/2026)

Le fil affichait « Jean-Baptiste ForT » : la casse telle qu'elle avait été
tapée. Arbitré à l'écran — *« l'affichage devrait être Prénom NOM => Nom en
majuscule »*.

La règle n'est écrite qu'**ici**, côté serveur (`app/utils/noms.py`) : le site et
l'app iOS LISENT le nom servi (`nom_affiche`, `schemas_nom_servi.NomServi`), et
une personne en cours de saisie est nommée par `POST /noms/affiche` (#2633). Le
jumeau du front (`nomAffiche`) et sa concordance exécutée sont retirés avec lui.
"""

from __future__ import annotations

from app.utils.noms import nom_affiche, nom_du_fichier_affiche, personne_du_fichier

from tests.aides_noms import CAS


def test_le_nom_passe_en_capitales_le_prenom_non():
    """Le cas signalé à l'écran, et ses voisins."""
    for prenom, nom, attendu in CAS:
        assert nom_affiche(prenom, nom) == attendu, (
            f"nom_affiche({prenom!r}, {nom!r}) rend "
            f"{nom_affiche(prenom, nom)!r} au lieu de {attendu!r}"
        )


def test_l_absence_ne_produit_JAMAIS_None_ni_espace_orphelin():
    """Une personne à demi connue s'affiche quand même, et proprement.

    C'est le cas qui se perd : `f"{prenom} {nom}"` sur un nom vide laisse un
    espace en fin de chaîne, invisible dans le code et visible dans une liste
    triée ou une comparaison.
    """
    assert nom_affiche(None, None) == ""
    assert nom_affiche(None, "Martin") == "MARTIN"
    assert nom_affiche("Anne", None) == "Anne"
    for prenom, nom, _ in CAS:
        assert nom_affiche(prenom, nom) == nom_affiche(prenom, nom).strip()


def test_la_regle_INVERSE_existe_toujours_et_reste_distincte():
    """⚠️ `_nom_presentable` fait l'inverse, et les confondre casse les courriels.

    « DUPONT » → « Dupont » sert à s'ADRESSER à quelqu'un ; `nom_affiche` sert à
    l'IDENTIFIER dans une liste. Si l'une venait à déléguer à l'autre, les
    courriels se mettraient à hurler — ce test le refuse.
    """
    from app.utils.destinataires import _nom_presentable

    assert _nom_presentable("DUPONT") == "Dupont"
    assert nom_affiche("Jean", "dupont") == "Jean DUPONT"


#  Le fichier des lots du syndic écrit « NOM Prénom » (signalé le 15/12/2026). Noms
#  inventés, de la forme des cellules réelles.
CELLULES = [
    ("DUPONT Anne", "Anne DUPONT"),
    ("DUPONT Jean ; Elise", "Jean DUPONT ; Elise DUPONT"),
    ("MERCIER Jean-Christophe & Odile", "Jean-Christophe MERCIER ; Odile MERCIER"),
    ("LAMBERT Bruno ; ROSSI Inès", "Bruno LAMBERT ; Inès ROSSI"),
    ("LE ROY Paul", "Paul LE ROY"),
    ("DE LA VERDIERE Claire", "Claire DE LA VERDIERE"),
    ("PERRIN Marc ; Renée ; Zoé", "Marc PERRIN ; Renée PERRIN ; Zoé PERRIN"),
    ("ROBIN c/o FAURE Sylvie", "ROBIN (c/o Sylvie FAURE)"),
]


def test_la_cellule_du_syndic_se_rend_prenom_puis_nom():
    for cellule, attendu in CELLULES:
        assert nom_du_fichier_affiche(cellule) == attendu, cellule


def test_une_cellule_tout_en_capitales_reste_telle_quelle():
    """Ni le NOM ni la société ne s'y devinent : c'est la donnée qui se corrige."""
    for cellule in ("DUPONT JEAN MARCEL", "SCI DES TILLEULS", "S & S IMMO", "MOREL", "", None):
        assert nom_du_fichier_affiche(cellule) == (cellule or "")


def test_une_cellule_du_syndic_se_classe_par_sa_premiere_personne():
    assert personne_du_fichier("DUPONT Jean ; Elise") == ("Jean", "DUPONT")
    assert personne_du_fichier("ROBIN c/o FAURE Sylvie") == (None, "ROBIN")
    assert personne_du_fichier("SCI DES TILLEULS") == (None, "SCI DES TILLEULS")
    assert personne_du_fichier(None) == (None, None)
