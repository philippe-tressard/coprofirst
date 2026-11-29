"""L'appairage d'un écran de hall ou d'une TV, sans saisie sur la télévision (RFC 8628).

## Le parcours

1. L'appareil demande, SANS être authentifié, un code d'appareil (secret, 256 bits) et un
   code court à afficher (`nouvelle_demande`). Les deux expirent au bout de `VALIDITE`.
2. Une personne CONNECTÉE saisit le code court et nomme l'appareil (`confirmer`) : un
   membre du conseil pour un écran de hall, avec son périmètre (#2770) ; toute personne,
   depuis son profil, pour SA TV (#3182) — la demande retient alors son compte.
3. L'appareil échange son code d'appareil contre son jeton (`echanger`), en interrogeant
   au plus toutes les `intervalle` secondes ; trop tôt, l'intervalle grandit (`ralentir`).
   L'écran ou la TV naît à cet instant, avec l'empreinte de son jeton, et la demande
   disparaît. La portée du jeton se lit sur la ligne née (`jetons_appareil.portee_de`).

## Ce qui protège

- **Le code court ne vaut rien sans le geste d'une personne connectée** : il ne fait que
  désigner une demande. Sa saisie est plafonnée (`LIMITE_SECRET_EPROUVE`), et un code
  faux ne dit pas s'il a existé.
- **Le code d'appareil est un secret** de 256 bits ; il n'est jamais saisi.
- **Rien ne se garde en clair** : les deux codes et le jeton se gardent par leur
  empreinte (`auth/empreinte_jeton`, #1389).
- **L'appairage ne révèle rien de l'installation** (`multi-coproprietes.md` §4.1 bis) :
  ni nom, ni adresse, ni périmètre — l'écran connaît déjà l'adresse qu'on lui a saisie.
- **Une demande anonyme écrit une ligne** : la demande est plafonnée par visiteur
  (`LIMITE_APPAIRAGE`), les échues se purgent à chaque demande, et au-delà de
  `DEMANDES_EN_COURS_MAX` en attente, la demande est refusée.

🔒 `tests/test_ecrans.py`, `tests/test_televisions.py`.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, Union

from sqlmodel import Session, delete, func, select

from app.auth.empreinte_jeton import empreinte
from app.auth.jetons_appareil import echeance, nouveau_brut
from app.models.ecrans import AppairageEcran, Ecran, Television

#: La vie d'une demande : le temps de prendre son téléphone et d'ouvrir le site.
VALIDITE = timedelta(minutes=10)
#: L'intervalle imposé entre deux interrogations, et ce qu'ajoute une interrogation pressée.
INTERVALLE = 5
#: Le code court : huit consonnes, sans voyelle (aucun mot), sans lettre ambiguë.
ALPHABET = "BCDFGHJKLMNPQRSTVWXZ"
LONGUEUR_CODE = 8
#: Au-delà, une demande anonyme est refusée : la table ne se remplit pas.
DEMANDES_EN_COURS_MAX = 50


def normaliser_code_court(saisi: str) -> str:
    """`bcdf-ghjk`, `BCDF GHJK` → `BCDFGHJK` : la forme sous laquelle il s'écrit ET se cherche."""
    return "".join(c for c in (saisi or "").upper() if c in ALPHABET)


def presenter_code_court(code: str) -> str:
    """`BCDFGHJK` → `BCDF-GHJK`, tel que l'écran l'affiche."""
    return f"{code[:4]}-{code[4:]}"


def _code_court() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(LONGUEUR_CODE))


@dataclass(frozen=True)
class Demande:
    """Une demande émise : les deux codes bruts, rendus UNE fois à l'écran."""

    code_appareil: str
    code_court: str
    expire_dans: int
    intervalle: int


def purger_demandes(session: Session, maintenant: datetime) -> int:
    """Supprime les demandes échues. Ne valide pas la transaction."""
    resultat = session.exec(delete(AppairageEcran).where(AppairageEcran.expire_le <= maintenant))
    return resultat.rowcount or 0


def nouvelle_demande(session: Session, maintenant: datetime) -> Optional[Demande]:
    """Une demande d'appairage neuve, ou `None` si trop sont en attente. Valide la transaction."""
    purger_demandes(session, maintenant)
    en_cours = session.exec(select(func.count()).select_from(AppairageEcran)).one()
    if en_cours >= DEMANDES_EN_COURS_MAX:
        session.commit()
        return None
    code_appareil = nouveau_brut()
    code_court = _code_court()
    while session.exec(
        select(AppairageEcran.id).where(
            AppairageEcran.empreinte_code_court == empreinte(code_court)
        )
    ).first():
        code_court = _code_court()
    session.add(
        AppairageEcran(
            empreinte_code_appareil=empreinte(code_appareil),
            empreinte_code_court=empreinte(code_court),
            cree_le=maintenant,
            expire_le=maintenant + VALIDITE,
            intervalle=INTERVALLE,
        )
    )
    session.commit()
    return Demande(
        code_appareil=code_appareil,
        code_court=presenter_code_court(code_court),
        expire_dans=int(VALIDITE.total_seconds()),
        intervalle=INTERVALLE,
    )


def confirmer(
    session: Session,
    code_court: str,
    nom: str,
    maintenant: datetime,
    *,
    perimetre: Optional[str] = None,
    utilisateur_id: Optional[int] = None,
) -> Optional[AppairageEcran]:
    """Le geste qui confirme : la demande de ce code court deviendra l'appareil `nom` —
    l'écran de hall de `perimetre` (le conseil), ou la TV du compte `utilisateur_id` (son
    profil). Exactement l'un des deux. `None` si le code est inconnu, échu ou déjà
    confirmé — sans dire lequel. Valide la transaction."""
    if (perimetre is None) == (utilisateur_id is None):
        raise ValueError("un écran (perimetre) ou une TV (utilisateur_id), exactement l'un")
    code = normaliser_code_court(code_court)
    if len(code) != LONGUEUR_CODE:
        return None
    demande = session.exec(
        select(AppairageEcran).where(AppairageEcran.empreinte_code_court == empreinte(code))
    ).first()
    if demande is None or demande.expire_le <= maintenant or demande.confirme_le is not None:
        return None
    demande.nom = nom
    demande.perimetre = perimetre
    demande.utilisateur_id = utilisateur_id
    demande.confirme_le = maintenant
    session.add(demande)
    session.commit()
    session.refresh(demande)
    return demande


def _appareil_de(demande: AppairageEcran, brut: str, maintenant: datetime):
    """L'appareil que la demande confirmée fait naître — `None` si elle ne désigne plus
    rien : une TV dont le compte a été supprimé entre-temps (la référence est déliée)."""
    if demande.utilisateur_id is not None:
        return Television(
            utilisateur_id=demande.utilisateur_id,
            nom=demande.nom or "",
            cree_le=maintenant,
            empreinte=empreinte(brut),
            expire_le=echeance("tv", maintenant),
        )
    if not demande.perimetre:
        return None
    return Ecran(
        nom=demande.nom or "",
        perimetre=demande.perimetre,
        cree_le=maintenant,
        empreinte=empreinte(brut),
        expire_le=echeance("ecran", maintenant),
    )


#: Les réponses d'une interrogation qui ne rend pas de jeton (RFC 8628 §3.5).
EN_ATTENTE = "en_attente"  # personne n'a encore confirmé
RALENTIR = "ralentir"  # trop tôt : l'intervalle a grandi
INCONNU = "inconnu"  # code inconnu ou échu : recommencer l'appairage


def echanger(
    session: Session, code_appareil: str, maintenant: datetime
) -> tuple[Optional[Union[Ecran, Television]], Optional[str], Optional[str]]:
    """L'appareil échange son code d'appareil. Rend `(appareil, jeton brut, None)` une fois
    la demande confirmée — le brut n'est rendu qu'ici —, sinon `(None, None, raison)`.
    Valide la transaction."""
    if not code_appareil:
        return None, None, INCONNU
    demande = session.exec(
        select(AppairageEcran).where(
            AppairageEcran.empreinte_code_appareil == empreinte(code_appareil)
        )
    ).first()
    if demande is None or demande.expire_le <= maintenant:
        return None, None, INCONNU
    trop_tot = demande.interroge_le is not None and maintenant < demande.interroge_le + timedelta(
        seconds=demande.intervalle
    )
    demande.interroge_le = maintenant
    if trop_tot:
        demande.intervalle += INTERVALLE
    if trop_tot or demande.confirme_le is None:
        session.add(demande)
        session.commit()
        return None, None, RALENTIR if trop_tot else EN_ATTENTE
    brut = nouveau_brut()
    appareil = _appareil_de(demande, brut, maintenant)
    session.delete(demande)
    if appareil is None:
        session.commit()
        return None, None, INCONNU
    session.add(appareil)
    session.commit()
    session.refresh(appareil)
    return appareil, brut, None
