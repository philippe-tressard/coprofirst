"""Ce que le conseil remet à l'acheteur qu'il a noté sans compte (#4129).

Le site ne peut pas lui écrire, et le RGPD (art. 14) veut qu'on l'informe dans le mois : le
conseil ou le syndic joint ce texte aux documents d'arrivée. Il se compose ici, dans les deux
langues, parce qu'on ignore celle de l'acheteur. L'adresse et la durée viennent de leur source ;
le responsable et les entreprises par lesquelles passent les données se lisent dans la politique servie.
"""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session

from app.models.ventes import Vente
from app.schemas_ventes import TexteARemettre
from app.utils.dates_fr import date_longue
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.liens import adresse_du_site
from app.utils.messages_api import formuler
from app.utils.textes_legaux.identite import identite_legale
from app.utils.ventes import CONSERVATION_VENTES_JOURS


def _texte(vente: Vente, contact: str, langue: str) -> str:
    site = adresse_du_site()
    return "\n\n".join(
        (
            formuler(
                "Achat de votre lot : ce que le site de la résidence note sur vous",
                langue,
                "ventes",
            ),
            formuler(
                "Le conseil syndical a enregistré la vente du {date} sur le site de la "
                "résidence, {site}. Il y a noté votre nom, votre prénom s'il est connu, ou le "
                "nom de votre société, avec la date et les lots achetés. Si un lot est loué, "
                "il y a noté aussi qui en devient le bailleur, si cela a été précisé. Le "
                "conseil syndical a reçu ces informations lors de la vente, par le syndic, le "
                "vendeur, le notaire ou vous-même.",
                langue,
                "ventes",
                date=date_longue(vente.date_vente, langue),
                site=site,
            ),
            formuler(
                "Votre nom sert à vous rattacher votre lot quand vous aurez un compte, et à "
                "ne plus tenir compte du nom de l'ancien copropriétaire. La base légale est "
                "l'intérêt légitime (article 6-1-f du RGPD) à tenir à jour qui possède chaque "
                "lot et qui a accès à la résidence.",
                langue,
                "ventes",
            ),
            formuler(
                "Seuls le conseil syndical et l'administrateur du site lisent ce nom. Il est "
                "effacé quand le site reconnaît votre compte, quand le conseil syndical "
                "confirme que ce compte est le vôtre, ou si la vente est annulée. Une fois "
                "reconnu, votre compte reste lié à la vente, et la fiche du lot montre alors "
                "votre nom comme acheteur. Le nom noté et ce lien sont effacés au plus tard "
                "{ans} ans après l'enregistrement de la vente. Une copie de sauvegarde peut "
                "les garder jusqu'à son remplacement.",
                langue,
                "ventes",
                ans=str(CONSERVATION_VENTES_JOURS // 365),
            ),
            formuler(
                "Vous pouvez demander à lire ces informations, à les faire corriger ou "
                "effacer, ou à en limiter l'usage, et vous opposer à ce qu'elles soient "
                "gardées : écrivez à {contact}. Vous pouvez aussi adresser une réclamation à "
                "la CNIL, l'autorité française de protection des données : www.cnil.fr.",
                langue,
                "ventes",
                contact=contact,
            ),
            formuler(
                "La politique de confidentialité dit qui est responsable de ces données, par "
                "quelles entreprises elles passent et dans quels pays : {lien}",
                langue,
                "ventes",
                lien=f"{site}/politique-de-confidentialite",
            ),
        )
    )


def texte_a_remettre(session: Session, vente: Vente) -> Optional[TexteARemettre]:
    """`None` : l'adresse où exercer ses droits n'est pas renseignée, et sans elle le texte
    n'informe pas."""
    contact = identite_legale(session).contact
    if not contact:
        return None
    return TexteARemettre(
        fr=_texte(vente, contact, LANGUE_PAR_DEFAUT), en=_texte(vente, contact, "en")
    )


__all__ = ["texte_a_remettre"]
