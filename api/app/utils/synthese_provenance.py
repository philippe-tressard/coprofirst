"""L'encart de provenance d'une synthèse de contrat : quel modèle, quand, sur quoi.

Sorti de `synthese_contrat.py` (#3500), qui passait 500 lignes quand la synthèse a
sorti ses lectures de la boucle d'événements ; sa règle a son test,
`test_encart_provenance.py`.
"""

from __future__ import annotations

import html
from datetime import datetime
from typing import TYPE_CHECKING

from app.utils.dates_fr import datetime_longue_paris
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.llm import ConfigLLM

if TYPE_CHECKING:  # annotation seule : `synthese_contrat` importe ce module
    from app.utils.synthese_contrat import Matiere


def entete_provenance(
    cfg: ConfigLLM, matiere: Matiere, *, quand: datetime, documents_joints: int
) -> str:
    """L'encart qui dit d'où vient le texte : quel modèle, quand, sur quoi.

    🔴 Demandé le 11/09/2026, et ce n'est pas une politesse. La synthèse atterrit
    dans les notes du contrat, où elle devient indiscernable de celles que le
    conseil syndical a écrites à la main — or elle n'a ni le même auteur, ni la
    même fiabilité, et elle VIEILLIT : un avenant déposé après coup la rend
    fausse sans rien changer à son texte.

    Les trois informations répondent chacune à une question qui se pose plus
    tard : *qui l'a écrite ?* (le modèle, nommé — deux modèles ne rendent pas la
    même chose), *de quand date-t-elle ?*, et *qu'a-t-elle lu ?* — c'est la
    dernière qui permet de voir qu'un document manquait.

    🔴 Et surtout : ce qu'elle n'a PAS lu. Le même jour, sur le premier vrai
    contrat, les deux PDF étaient des numérisations sans texte ; la synthèse
    rendait « non précisé » sur quatre sections et rien ne disait pourquoi. Un
    document écarté se DIT, sinon la synthèse se lit comme une lecture complète.

    ⚠️ Tout est ÉCHAPPÉ puis rendu en HTML : un nom de fichier peut porter un `&`
    ou un chevron, et il voyage jusqu'à un `{@html}` (assaini, mais on ne fait
    pas reposer la correction du rendu sur l'assainisseur).
    """
    e = html.escape
    phrases = []
    lus = list(matiere.lus_en_texte)
    #  Un fichier que le service a refusé n'a pas été lu, quoi qu'on ait envoyé :
    #  c'est le nombre REÇU qui fait foi, pas celui qu'on espérait joindre.
    if documents_joints:
        lus += list(matiere.joints)
        ecartes = list(matiere.ecartes)
    else:
        ecartes = list(matiere.ecartes) + [
            (titre, "non transmis au service") for titre in matiere.joints
        ]

    if lus:
        phrases.append(" à partir de " + " ; ".join(e(t) for t in lus))
    else:
        phrases.append(" à partir des seules données de la fiche du contrat")

    entete = (
        "<blockquote><p><em>Synthèse proposée par "
        f"{e(cfg.fournisseur.libelle)} · {e(cfg.modele)} le "
        f"{e(datetime_longue_paris(quand, langue=LANGUE_PAR_DEFAUT))}{''.join(phrases)}. "
        "À relire et à corriger avant de l'enregistrer.</em></p>"
    )
    if ecartes:
        details = " ; ".join(f"{e(titre)} ({e(motif)})" for titre, motif in ecartes)
        entete += f"<p><em>⚠️ Document non lu, la synthèse est donc partielle : {details}.</em></p>"
    return entete + "</blockquote>"
