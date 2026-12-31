"""Chercher dans le journal des courriels des dossiers (#4428).

Espace CS › Courriels dossiers n'en montrait que les derniers messages : au-delà, une
ligne n'était plus lisible nulle part, même quand elle attendait un geste du conseil.

- **Sans critère**, la liste reste celle du paramètre du site, plus tout message encore
  À CLASSER : ce qui attend un geste ne sort pas de l'écran parce que d'autres sont arrivés.
- **Avec un critère**, tout le journal conservé est lu (90 jours, `courriel_journal`).

🔴 La recherche ne lit que ce que le lecteur VOIT. Le conseil ne reçoit que le nom d'un
expéditeur : chercher dans l'adresse lui dirait, par un compte de résultats, qu'une
adresse a écrit. C'est la règle de `recherche_affaires`.
"""

from __future__ import annotations

from typing import Literal

from sqlmodel import Session, col, select

from app.models.courriel import CourrielAClasser, CourrielReleve
from app.utils import courriel_a_classer as a_classer
from app.utils.courriel_ingestion import ACCEPTE, IGNORE
from app.utils.courriel_journal import AFFICHES_MAX, derniers_releves, nom_de_l_expediteur
from app.utils.recherche_affaires import contient_tous_les_mots, termes

#: Les verdicts qui se filtrent — ceux de la relève, tels que l'écran les nomme.
VerdictCherche = Literal["a_classer", "accepte", "relance", "refuse", "ignore"]

#: Une fois classé, un message se range avec ceux qui ont eu la même issue : rattaché ou
#: devenu un dossier, il est au fil ; écarté, il n'a rien donné.
_ISSUE_DU_CLASSEMENT = {
    a_classer.RATTACHE: ACCEPTE,
    a_classer.CREE: ACCEPTE,
    a_classer.ECARTE: IGNORE,
}


def _du_plus_recent():
    return (col(CourrielReleve.releve_le).desc(), col(CourrielReleve.id).desc())


def releves_a_montrer(session: Session) -> list[CourrielReleve]:
    """Les derniers messages, et ceux qui attendent encore d'être classés."""
    derniers = derniers_releves(session)
    vus = {r.id for r in derniers}
    en_attente = session.exec(
        select(CourrielReleve)
        .join(CourrielAClasser, col(CourrielAClasser.releve_id) == col(CourrielReleve.id))
        .where(CourrielAClasser.statut == a_classer.A_CLASSER)
        .order_by(*_du_plus_recent())
    ).all()
    #  Plus anciens que la fenêtre par construction : à la suite, l'ordre reste celui des dates.
    return [*derniers, *(r for r in en_attente if r.id not in vus)]


def chercher_releves(
    session: Session, *, q: str, verdict: VerdictCherche | None, voit_l_adresse: bool
) -> list[CourrielReleve]:
    """Les messages du journal qui portent tous les mots de `q` et ce verdict, au plus
    `AFFICHES_MAX`, du plus récent au plus ancien."""
    mots = termes(q)
    #  Le statut seul : la ligne à classer porte le message entier (`brut`).
    issues = {
        releve_id: _ISSUE_DU_CLASSEMENT.get(statut)
        for releve_id, statut in session.exec(
            select(CourrielAClasser.releve_id, CourrielAClasser.statut)
        ).all()
    }

    def retenu(r: CourrielReleve) -> bool:
        if verdict and (issues.get(r.id) or r.decision) != verdict:
            return False
        expediteur = r.expediteur if voit_l_adresse else nom_de_l_expediteur(r.expediteur)
        return contient_tous_les_mots([r.objet, expediteur, r.affaire, r.motif], mots)

    lignes = session.exec(select(CourrielReleve).order_by(*_du_plus_recent())).all()
    return [r for r in lignes if retenu(r)][:AFFICHES_MAX]
