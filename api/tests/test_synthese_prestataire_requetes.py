"""La synthèse d'un prestataire ne lit pas l'auteur de chaque avis un par un (#3545).

`GET /prestataires/synthese/{p_id}` nommait l'auteur de chaque avis par
`ou_rien(session, Utilisateur, …)` : une requête par avis. Les auteurs se lisent une fois
pour la liste (`recuperer.precharger`, `api-scaffold` §4) ; ce fichier tient deux choses :

- **pas une lecture par avis** : le nombre de requêtes est le même pour 2 et pour 10 avis
  (et autant de contrats, que la route lit aussi) ;
- **chaque avis garde le nom de SON auteur**, tel que `noms.nom_auteur` le forme — un
  préchargement qui mêlerait les lignes servirait le bon nombre de requêtes et le mauvais nom.
"""

from __future__ import annotations

from collections import Counter
from datetime import date

import pytest
from sqlmodel import Session

from app.models.core import RoleUtilisateur
from app.models.copropriete import Copropriete
from app.models.prestataires import ContratEntretien, NotationPrestataire, Prestataire
from app.utils.noms import nom_auteur
from tests.aides_base import compte, requetes_emises
from tests.aides_http import base_http, client_http


def _synthese(n: int) -> tuple[list[str], dict[int, str], list[dict]]:
    """Un prestataire noté `n` fois, chaque avis par un auteur différent : les requêtes
    de la synthèse, le nom attendu de chaque avis, et les avis servis."""
    with base_http() as moteur:
        http, _ = client_http(moteur, RoleUtilisateur.conseil_syndical)
        with Session(moteur) as s:
            copro = Copropriete(nom="Témoin", adresse="1 rue Témoin")
            presta = Prestataire(nom="Ascenseurs Témoin", specialite="ascenseur")
            s.add_all([copro, presta])
            s.commit()
            #  Autant de contrats que d'avis, chacun avec sa prochaine visite : la route lit
            #  aussi ses contrats, qui ne doivent pas se lire un par un non plus.
            s.add_all(
                ContratEntretien(
                    copropriete_id=copro.id,
                    prestataire_id=presta.id,
                    libelle=f"C{i}",
                    prochaine_visite=date(2027, 1, 1 + i),
                )
                for i in range(n)
            )
            attendus: dict[int, str] = {}
            for i in range(n):
                auteur = compte(s, prefixe=f"avis{i}", prenom=f"Auteur{i}", nom=f"Témoin{i}")
                avis = NotationPrestataire(
                    prestataire_id=presta.id, note=1 + i % 5, auteur_id=auteur.id
                )
                s.add(avis)
                s.commit()
                attendus[avis.id] = nom_auteur(auteur)
            p_id = presta.id
        with requetes_emises(moteur) as vues:
            reponse = http.get(f"/prestataires/synthese/{p_id}")
        assert reponse.status_code == 200, reponse.text
        assert len(reponse.json()["prochaines_visites"]) == n, "le cas zéro : n contrats"
        return vues, attendus, reponse.json()["notations"]


@pytest.mark.usefixtures("arbre_vide")
@pytest.mark.parametrize("n", [2, 10])
def test_chaque_avis_garde_le_nom_de_son_auteur(n):
    _, attendus, servis = _synthese(n)
    assert len(attendus) == n and len(set(attendus.values())) == n, "le cas zéro : n auteurs"
    assert {a["id"]: a["auteur_nom"] for a in servis} == attendus


@pytest.mark.usefixtures("arbre_vide")
def test_le_compte_de_requetes_ne_croit_pas_avec_les_avis():
    (peu, *_), (beaucoup, *_) = _synthese(2), _synthese(10)
    repetees = Counter(" ".join(v.split())[:120] for v in beaucoup).most_common(4)
    assert len(peu) == len(beaucoup), (
        f"{len(peu)} requêtes pour 2 avis, {len(beaucoup)} pour 10 — une lecture se fait "
        f"avis par avis :\n{repetees}"
    )
