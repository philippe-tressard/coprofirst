"""La TV d'une personne — appairée depuis son profil, elle lit ce que son compte voit (#3182).

## Le besoin

Décision du 28/11/2026 : tout compte, quel que soit son profil (locataire, propriétaire,
conseil…), appaire SEUL son Apple TV, et elle montre son contenu — la cloche, le Fil du
compte, la Communauté. Elle est à lui : lui seul la voit et la retire ; le conseil ne la
voit pas.

## Une portée du mécanisme commun

Le jeton d'une TV est un jeton d'APPAREIL (`auth/jetons_appareil`, #2770) : sa portée,
`PORTEES["tv"]`, ouvre les routes de LECTURE du compte, en GET seul. Il naît du même
appairage RFC 8628 que l'écran de hall (`auth/appairage_ecran`) : la TV affiche un code
court, la personne le saisit dans son profil (`POST /televisions`), et la TV échange son
code d'appareil contre son jeton (`POST /ecrans/appairage/jeton`). Ce module ne garde que
ce qui est propre à la TV : le plafond par compte et son retrait.

## Révocable et expirant

- Elle **expire** après `PORTEES["tv"].duree` sans lecture : l'échéance est glissante.
- Elle **tombe** quand la personne la retire (`DELETE /televisions/{id}`), à la
  suppression du compte (`suppression_compte.CONTENUS_PERSONNELS`), et quand les sessions
  du compte se ferment sur un mot de passe posé ou un vol de session détecté
  (`jetons_rafraichissement.revoquer_sessions`) : une TV appairée par qui avait pris le
  compte ne survit pas à sa reprise — la sécurité tranche (`standards/03`), arbitré au lot.
- **La déconnexion d'un téléphone ne la retire pas** (décision du 29/11/2026) : elle ferme
  la session présentée (`fermer_session`), rien d'autre. C'est l'inverse de la montre, que
  le téléphone retire en se déconnectant.

🔒 `tests/test_televisions.py`, `tests/test_jetons_appareil.py`.
"""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Session, delete, func, select

from app.models.ecrans import AppairageEcran, Television

#: Combien de TV par compte, au plus : au-delà, l'appairage est refusé jusqu'à un retrait.
TELEVISIONS_PAR_COMPTE = 8


def place_pour_une_television(session: Session, user_id: int, maintenant: datetime) -> bool:
    """Le compte peut-il appairer une TV de plus ? Les codes qu'il a confirmés et qu'aucune
    TV n'a encore échangés comptent aussi : sinon, confirmer plusieurs codes d'affilée
    passerait le plafond."""
    nees = session.exec(
        select(func.count()).select_from(Television).where(Television.utilisateur_id == user_id)
    ).one()
    en_attente = session.exec(
        select(func.count())
        .select_from(AppairageEcran)
        .where(AppairageEcran.utilisateur_id == user_id, AppairageEcran.expire_le > maintenant)
    ).one()
    return nees + en_attente < TELEVISIONS_PAR_COMPTE


def retirer_televisions(session: Session, user_id: int) -> int:
    """Retire TOUTES les TV du compte. Ne valide pas la transaction."""
    resultat = session.exec(delete(Television).where(Television.utilisateur_id == user_id))
    return resultat.rowcount or 0
