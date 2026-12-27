"""La LANGUE d'un courriel : celle de ses destinataires, et la version qu'on leur sert (#3298).

## Les décisions (Philippe, 09/12/2026, #3291)

- Les notifications partent dans la langue du destinataire ; ce qu'une copropriété écrit
  reste dans sa langue ; les textes fournis par le produit se traduisent.
- La langue d'un destinataire : le choix de son compte, sinon le français
  (`langue.langue_des_envois` — à l'envoi il n'y a pas d'appareil). Un destinataire sans
  compte (le syndic, un prestataire) reçoit le français.
- Un message reçu par plusieurs personnes, qui se voient entre elles, ne se scinde pas : il
  part en anglais seulement si TOUTES ont choisi l'anglais.

## La version servie

Le français vit en base (`modele_email`, une ligne par code, réécrivable depuis
Admin › Présentation › Modèles e-mail) ; l'anglais vit dans le code (`seed/emails/en`).
Pas de ligne anglaise en base : l'image précédente lit un modèle par son seul `code`, et un
retour arrière n'est qu'un changement d'image (#1757) — deux lignes du même code lui
rendraient l'une ou l'autre au hasard.

Un modèle que la copropriété a RÉÉCRIT (une personne l'a modifié depuis l'écran, et son
texte n'est plus celui du code) part tel qu'elle l'a écrit, en français, à tout le monde :
son texte reste dans sa langue. Sinon, l'anglais du produit. La case « Actif » et
l'intention sont celles de la ligne, quelle que soit la langue servie.

## Les valeurs du contexte

Un appelant compose son contexte avant que la langue soit connue. Une valeur qui se dit
différemment selon la langue — une date en toutes lettres, un libellé — s'y place par
`selon_langue(fonction, *args)` : elle se calcule au rendu, dans la langue servie
(`resoudre`). En français, la valeur est celle d'aujourd'hui, à l'octet.
Ses arguments sont des VALEURS, jamais un objet de la base : le rendu a lieu dans une tâche
de fond, la session close et ses objets expirés — `DetachedInstanceError`, et le courriel ne
part pas (`figee`, `commun.evolution_figee`, 🔒 `test_historique_courriel_langue.py`).

🔒 `tests/test_contexte_courriel_langue.py` refuse un libellé (`libelle…`, `…label…`) ou une
table de libellés lue en direct, posés hors `selon_langue` dans un contexte de courriel ; un
texte saisi par la copropriété (`SAISIS`) et la dette (sous plafond) s'y déclarent (#3322).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable

from sqlmodel import Session

from app.models.core import ModeleEmail, Utilisateur
from app.utils.langue import LANGUE_PAR_DEFAUT, LANGUES, langue_des_envois


@dataclass(frozen=True)
class SelonLangue:
    """Une valeur de contexte qui se calcule dans la langue du courriel : `fonction(*args,
    langue=…)`. Les helpers de `dates_fr` et les accesseurs de libellés ont ce paramètre."""

    fonction: Callable[..., Any]
    args: tuple = ()

    def __str__(self) -> str:  # un rendu qui l'aurait oubliée écrit le français
        return str(self.fonction(*self.args))


def selon_langue(fonction: Callable[..., Any], *args: Any) -> SelonLangue:
    return SelonLangue(fonction, args)


def figee(fonction: Callable[..., Any], *args: Any) -> SelonLangue:
    """La même, calculée TOUT DE SUITE dans chaque langue : pour un objet de la base, que le
    rendu relirait depuis la boucle, ou session close."""
    dites = {langue: fonction(*args, langue=langue) for langue in LANGUES}
    return SelonLangue(_dite, (dites,))


def _dite(dites: dict[str, Any], langue: str = LANGUE_PAR_DEFAUT) -> Any:
    return dites[langue]


def resoudre(valeur: Any, langue: str) -> Any:
    """PURE. Le contexte, chaque `SelonLangue` calculée dans la langue — dicts, listes et
    tuples parcourus ; le reste tel quel."""
    if isinstance(valeur, SelonLangue):
        return valeur.fonction(*valeur.args, langue=langue)
    if isinstance(valeur, dict):
        return {cle: resoudre(v, langue) for cle, v in valeur.items()}
    if isinstance(valeur, list):
        return [resoudre(v, langue) for v in valeur]
    if isinstance(valeur, tuple):
        return tuple(resoudre(v, langue) for v in valeur)
    return valeur


def langue_du_destinataire(session: Session, uid: int | None, adresse: str | None) -> str:
    """La langue d'UN destinataire : son compte, par son identifiant ou par son adresse."""
    from app.auth.adresse_compte import compte_par_adresse

    compte = session.get(Utilisateur, uid) if uid else None
    if compte is None:
        compte = compte_par_adresse(session, adresse)
    return langue_des_envois(compte)


def langue_commune(langues: Iterable[str]) -> str:
    """PURE. La langue d'un message à plusieurs : la leur s'ils l'ont tous, sinon le français."""
    distinctes = set(langues)
    return distinctes.pop() if len(distinctes) == 1 else LANGUE_PAR_DEFAUT


def langue_des_destinataires(session: Session, destinataires: list[tuple[int | None, str]]) -> str:
    """La langue d'un message à ces destinataires (identifiant ou rien, adresse)."""
    return langue_commune(
        langue_du_destinataire(session, uid, adresse) for uid, adresse in destinataires
    )


def reecrit(modele: ModeleEmail) -> bool:
    """La copropriété a-t-elle RÉÉCRIT ce modèle ? Une personne en a changé l'objet ou le
    corps depuis l'écran (`modifie_par_id`, que la case « Actif » ni l'intention ne posent,
    #3322), et son texte n'est plus celui du code.

    L'égalité au texte du code seule ne suffit pas : `_poser_les_absents` ne reprend jamais
    une ligne, et une ligne posée avant un enrichissement du code en diffère sans que personne
    l'ait touchée. Remise par défaut depuis l'écran, elle n'est plus réécrite.
    """
    if modele.modifie_par_id is None:
        return False
    from app.seed.emails import EMAIL_TEMPLATES

    defaut = next((t for t in EMAIL_TEMPLATES if t[0] == modele.code), None)
    return defaut is None or (modele.sujet, modele.corps_html) != (defaut[2], defaut[3])


def version_servie(modele: ModeleEmail, langue: str) -> tuple[str, str, str]:
    """(objet, corps, langue servie) du modèle pour un destinataire de cette langue."""
    if langue != LANGUE_PAR_DEFAUT and not reecrit(modele):
        from app.seed.emails.en import MODELES_EN

        traduit = MODELES_EN.get(modele.code) if langue == "en" else None
        if traduit is not None:
            return traduit[0], traduit[1], langue
    return modele.sujet, modele.corps_html, LANGUE_PAR_DEFAUT
