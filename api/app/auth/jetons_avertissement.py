"""Le jeton de lecture d'un TÉLÉPHONE : la dernière alerte, rien d'autre (#4053).

## Le besoin

Le signal d'une alerte ⚡ ne porte aucun contenu : Apple et Google n'en voient rien
(`specs/architecture/notifications-push.md` §5). Pour afficher son titre et ses premières
lignes, le téléphone les lit auprès de l'installation — application fermée, donc sans la
session, gardée derrière la biométrie. Le téléphone CONNECTÉ demande d'avance un jeton
propre à son appareil, et le range pour ce seul usage.

## Une portée du mécanisme commun

`PORTEES["avertissement"]` (`auth/jetons_appareil`, #2770) n'ouvre que
`GET /appareils/avertissement`, en lecture : ni la cloche, ni `/auth/me`, ni écriture.

## Il tombe avec l'appareil

- La ligne référence l'APPAREIL, pas le compte, et part avec lui **en base**
  (`ON DELETE CASCADE`) : déconnexion, sessions fermées, compte désactivé ou supprimé,
  jeton périmé chez Apple ou Google, purge des 60 jours. Les retraits groupés
  (`retirer_du_compte`, `purger_abandonnes`) n'ont donc rien à savoir de lui.
- Un téléphone qui CHANGE DE COMPTE garde sa ligne d'appareil : `push/appareils.enregistrer`
  y retire le jeton, sans quoi il lirait l'alerte du nouveau compte.
- Il tombe aussi quand le compte change d'empreinte — mot de passe posé, jeton de
  rafraîchissement rejoué —, comparée à chaque lecture, comme pour une montre.

Un appareil a UN jeton : en demander un autre remplace le précédent, qui cesse de servir.

🔒 `tests/test_jeton_avertissement.py`, `tests/test_jetons_appareil.py`.
"""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Session, select

from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_appareil import echeance, nouveau_brut
from app.auth.jwt import empreinte_du_compte
from app.models.appareils import Appareil
from app.models.core import Utilisateur
from app.models.jetons import JetonAvertissement

PORTEE = "avertissement"


def emettre(
    session: Session, user: Utilisateur, appareil: Appareil, maintenant: datetime
) -> tuple[JetonAvertissement, str]:
    """Émet le jeton de lecture de `appareil`, à la place du précédent. Rend la ligne et le
    brut, rendu UNE fois. Ne valide pas la transaction.

    La ligne de l'appareil est verrouillée : deux demandes simultanées du même téléphone se
    suivent, au lieu de se heurter à l'unicité du jeton."""
    session.exec(select(Appareil.id).where(Appareil.id == appareil.id).with_for_update()).one()
    jeton = session.exec(
        select(JetonAvertissement).where(JetonAvertissement.appareil_id == appareil.id)
    ).first() or JetonAvertissement(appareil_id=appareil.id)
    brut = nouveau_brut()
    jeton.empreinte = empreinte(brut)
    jeton.empreinte_compte = empreinte_du_compte(user.hashed_password, user.generation_sessions)
    jeton.cree_le = maintenant
    jeton.expire_le = echeance(PORTEE, maintenant)
    jeton.vu_le = None
    session.add(jeton)
    session.flush()
    return jeton, brut


__all__ = ["PORTEE", "emettre"]
