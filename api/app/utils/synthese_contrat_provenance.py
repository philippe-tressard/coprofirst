"""L'inventaire d'une synthèse de contrat, et l'encart qui dit d'où elle vient.

Sorti de `utils/synthese_contrat` (#3537) : le module atteignait les 500 lignes. Ce qui
part au modèle s'assemble là-bas (`construire_matiere`) ; ici, ce qu'on en garde pour le
dire — `Matiere`, ce qui a été lu, joint ou écarté — et l'encart de provenance rédigé à
partir d'elle, en français comme la synthèse qu'il précède.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from datetime import datetime

from app.utils.dates_fr import datetime_longue_paris
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.llm import ConfigLLM, PieceJointe


@dataclass(frozen=True)
class Matiere:
    """Ce qu'on envoie au modèle, et l'inventaire de ce qui a servi.

    🔴 L'inventaire n'est pas décoratif : l'encart de provenance doit nommer ce
    qui a été LU, et surtout ce qui ne l'a pas été. Le 11/09/2026, les deux PDF
    d'un contrat de porte de parking étaient des numérisations sans couche de
    texte : la synthèse rendait « non précisé » sur quatre sections et rien ne
    disait pourquoi — cela ressemblait à un mauvais modèle.
    """

    message: str
    #: Les fichiers joints tels quels, faute de texte extractible.
    fichiers: tuple[PieceJointe, ...]
    #: Titres des documents dont le texte a été extrait.
    lus_en_texte: tuple[str, ...]
    #: Titres des documents joints en fichier.
    joints: tuple[str, ...]
    #: Titres des documents qu'on n'a su ni lire ni joindre, avec le motif.
    ecartes: tuple[tuple[str, str], ...]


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
