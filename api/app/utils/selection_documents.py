"""Quels documents une liste rend — la sélection de `GET /documents`, écrite une fois (#3483).

`GET /documents` choisit ses lignes en deux temps : une SÉLECTION en base (les filtres de
la requête, et ce qui n'est pas un document de la bibliothèque : une pièce jointe
d'affaire ou d'événement, une annexe de fiche), puis la porte de lecture,
`visibility.document_visible`, ligne à ligne. La sélection vit ici, et la route l'appelle.

Le nombre de documents d'un contrat (`ContratRead.nb_documents`), qui sert la capsule
« 📄 N » d'une carte repliée, se compte par les DEUX mêmes temps
(`nb_documents_par_contrat`) : la même sélection, la même porte. Il ne peut pas dire un
document de plus que la liste dépliée — ni un de moins.

🔴 Une seule requête pour toute une liste de contrats : les documents de tous les
contrats sont lus ensemble, puis jugés et comptés en mémoire par la porte — la
visibilité ne se traduit pas en SQL, et la recopier pour le faire serait une seconde
règle de sécurité (`security-audit` §3 bis).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from typing import Optional

from sqlmodel import Session, col, select

from app.models.core import CategorieDocument, Document, Utilisateur
from app.utils.annexes import PORTEURS
from app.utils.visibility import document_visible


def selection_documents(
    *,
    fiches: Optional[dict[str, int]] = None,
    colonne_des_annexes: Optional[str] = None,
    categorie_id: Optional[int] = None,
    categorie: Optional[str] = None,
    contrats: Optional[Iterable[int]] = None,
    ticket_id: Optional[int] = None,
    evenement_id: Optional[int] = None,
):
    """La requête des documents d'une liste, du plus récent au plus ancien — AVANT la
    porte de lecture, que l'appelant passe ligne à ligne (`document_visible`).

    `fiches` : `{porteur: id}` des fiches dont on veut les annexes ; `colonne_des_annexes` :
    toutes les annexes d'une rubrique ; `contrats` : les documents de ces contrats."""
    fiches = fiches or {}
    stmt = select(Document)
    if colonne_des_annexes:
        stmt = stmt.where(getattr(Document, colonne_des_annexes).is_not(None))
    for porteur, porteur_id in fiches.items():
        stmt = stmt.where(getattr(Document, PORTEURS[porteur]) == porteur_id)
    #  Une annexe n'est pas un document de la bibliothèque non plus : sans
    #  filtre sur sa fiche, elle n'apparaît pas — la même raison que ci-dessous.
    if not fiches and not colonne_des_annexes:
        stmt = stmt.where(*(getattr(Document, c).is_(None) for c in PORTEURS.values()))
    if categorie_id:
        stmt = stmt.where(Document.categorie_id == categorie_id)
    if categorie:
        stmt = stmt.join(CategorieDocument, CategorieDocument.id == Document.categorie_id)
        stmt = stmt.where(CategorieDocument.code == categorie)
    if contrats is not None:
        stmt = stmt.where(col(Document.contrat_id).in_(list(contrats)))
    if ticket_id:
        stmt = stmt.where(Document.ticket_id == ticket_id)
    if evenement_id:
        stmt = stmt.where(Document.evenement_id == evenement_id)

    #  🔴 UNE PIÈCE JOINTE N'EST PAS UN DOCUMENT DE LA BIBLIOTHÈQUE (#390).
    #
    #  `GET /documents` SANS filtre rend toutes les lignes, et c'est ce que l'écran
    #  Résidence appelle pour son dépôt de plans et de règlements. Sans cette
    #  exclusion, chaque photo jointe à un ticket s'y afficherait dès le premier
    #  écran basculé — la faille exacte que #390 existe pour fermer, retournée.
    #
    #  ⚠️ On exclut au niveau de la REQUÊTE et non du filtrage par visibilité :
    #  `document_visible` répondrait « oui » pour l'auteur du ticket, ce qui est
    #  juste — la pièce jointe lui est bien lisible — mais elle n'a rien à faire
    #  dans la bibliothèque pour autant. Ce sont deux questions différentes.
    if not ticket_id and not evenement_id:
        stmt = stmt.where(Document.ticket_id.is_(None), Document.evenement_id.is_(None))
    return stmt.order_by(Document.publie_le.desc())


def nb_documents_par_contrat(
    session: Session, lecteur: Utilisateur, contrats: list[int]
) -> dict[int, int]:
    """`{contrat_id: nombre}` — ce que `GET /documents?contrat_id=` rendrait à `lecteur`
    pour chacun, en UNE requête pour tous."""
    if not contrats:
        return {}
    docs = session.exec(selection_documents(contrats=contrats)).all()
    lus = Counter(d.contrat_id for d in docs if document_visible(lecteur, d, session))
    return {c: lus.get(c, 0) for c in contrats}
