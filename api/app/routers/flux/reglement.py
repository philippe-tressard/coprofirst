"""Flux — rubrique Règlement : les questions posées au règlement de copropriété.

Ajouté le 11/10/2026 : *« la réponse à une question posée doit aussi figurer dans
le fil d'actualité avec les mêmes droits de visibilité (si elle est supprimée, elle
disparaît) »*.

- **Les mêmes droits** : le fil appelle `question_reglement_visible`, le prédicat
  qui filtre l'historique de l'onglet — l'auteur, le conseil, l'administration,
  et rien quand l'usage est refermé aux copropriétaires. Jamais sa copie.
- **Supprimée, elle disparaît** : le fil lit la table, et une question effacée
  n'y est plus. Aucun marqueur à tenir.
- **Un nom protégé** ne se montre qu'à l'administrateur, dans l'extrait comme dans
  l'onglet : le même geste, `utils/question_reglement/redige`.
- La carte paraît à la RÉPONSE (`cree_le` : la ligne naît avec elle) et mène à la
  question, dépliée, dans Ma résidence › Règlement.
"""

from sqlmodel import col, select

from app.auth.deps import question_reglement_visible
from app.auth.retenues import CLE_QUESTION_DU_LECTEUR
from app.models.reglement import QuestionReglement
from app.utils.liens import lien_element
from app.utils.messages_api import formuler
from app.utils.question_reglement.extraits import sans_renvois
from app.utils.question_reglement.format import VERDICTS, ton_verdict
from app.utils.question_reglement.redige import masque_des_noms, redige_lu_par
from app.utils.visibility import MasqueNoms

from .commun import ContexteFlux, auteur_nom, strip_html
from .schemas import FluxItem


def collecter(ctx: ContexteFlux) -> list[FluxItem]:
    questions = ctx.session.exec(
        select(QuestionReglement)
        .where(QuestionReglement.cree_le >= ctx.since)
        .order_by(col(QuestionReglement.cree_le).desc())
    ).all()
    masque = masque_des_noms(ctx.session, ctx.langue)
    return [
        _item(ctx, q, masque)
        for q in questions
        if question_reglement_visible(q, ctx.user, ctx.session)
    ]


def _item(ctx: ContexteFlux, q: QuestionReglement, masque: MasqueNoms) -> FluxItem:
    #  Masquée AVANT d'être coupée : une coupe au milieu d'un nom en laisserait une part.
    reponse = redige_lu_par(ctx.user, q, {"reponse": q.reponse}, masque)["reponse"]
    return FluxItem(
        id=f"qr_{q.id}",
        type="question_reglement",
        date=q.cree_le,
        cree_le=q.cree_le,
        titre=q.question,
        #  La réponse est un texte rédigé : seul l'habillage se traduit.
        detail=formuler(
            "Question au règlement — {extrait}",
            ctx.langue,
            extrait=strip_html(sans_renvois(reponse), 200) or "",
        ),
        icon="⚖️",
        badges=[VERDICTS.get(q.verdict, q.verdict)],
        lien=lien_element("question-reglement", q.id),
        meta={
            "question_reglement_id": q.id,
            #  Le CODE du verdict : la capsule prend sa teinte, comme dans
            #  l'onglet (`#lib/reglement`, `CLASSE_VERDICT`).
            "verdict": q.verdict,
            #  …et son TON, que la capsule lit (#2505) : l'app iOS aussi.
            "verdict_ton": ton_verdict(q.verdict),
            "auteur": auteur_nom(ctx.session, q.auteur_id),
            #  La TV du salon ne montre que les siennes (`jetons_appareil.PORTEES`).
            CLE_QUESTION_DU_LECTEUR: q.auteur_id is not None and q.auteur_id == ctx.user.id,
        },
    )
