import hashlib
import secrets
from datetime import timedelta
from app.utils import horloge
from typing import Optional

import jwt
from jwt.exceptions import PyJWTError
from passlib.context import CryptContext

from app import contexte
from app.config import get_settings

settings = get_settings()

# rounds=10 : conforme OWASP (minimum recommandé), ~4× plus rapide que 12
# sur Raspberry Pi (auto-hébergé, <100 utilisateurs)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=10)

#: bcrypt ne lit que les 72 premiers OCTETS d'un mot de passe.
BCRYPT_OCTETS = 72


def _octets_bcrypt(plain: str) -> bytes:
    """Ce que bcrypt hache d'un mot de passe : ses 72 premiers octets UTF-8.

    `bcrypt` 4 coupait là en silence ; `bcrypt` 5 lève `ValueError` au-delà
    (#3278), ce qui mettait en 500 la connexion d'une phrase de passe longue.
    Couper ICI, en octets, reproduit exactement l'ancienne coupe : toutes les
    empreintes déjà en base se vérifient sous les deux versions, dans les deux
    sens (témoins figés de `test_mots_de_passe.py`). Rien n'est affaibli : ce
    qui dépasse 72 octets n'a jamais compté.

    Les trois fonctions ci-dessous passent par elle — la connexion appelle
    `verify_and_rehash`, pas `verify_password`.
    """
    return plain.encode("utf-8")[:BCRYPT_OCTETS]


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(_octets_bcrypt(plain), hashed)


def verify_and_rehash(plain: str, hashed: str) -> tuple[bool, str | None]:
    """Vérifie le mot de passe et retourne (valide, nouveau_hash_si_upgrade_nécessaire).
    Permet de migrer silencieusement les hashes 12-rounds vers 10-rounds au login.
    """
    return pwd_context.verify_and_update(_octets_bcrypt(plain), hashed)


def eprouver_dans_le_vide() -> None:
    """Le temps d'une épreuve, sans compte à éprouver : la durée d'un refus ne dit pas si
    l'adresse a un compte."""
    pwd_context.dummy_verify()


def eprouver_mot_de_passe(saisi: str, condense: str | None) -> bool:
    """`saisi` est-il le mot de passe de ce compte ? `condense` absent — ni compte, ni mot de
    passe — : non, dans le même temps."""
    if not condense:
        eprouver_dans_le_vide()
        return False
    return verify_password(saisi, condense)


def hash_password(plain: str) -> str:
    return pwd_context.hash(_octets_bcrypt(plain))


def empreinte_secret(secret: str) -> str:
    """Une empreinte courte et non réversible d'un condensé de mot de passe.

    🔴 Elle voyage dans CHAQUE requête, à l'intérieur d'un jeton que son porteur
    peut lire : elle ne doit donc rien livrer du condensé. D'où un HMAC avec la
    clé du serveur plutôt qu'un simple `sha256` du condensé — sans la clé,
    l'empreinte n'est comparable à rien.

    Seize caractères hexadécimaux, soit 64 bits : de quoi rendre une collision
    hors de portée pour ce à quoi elle sert — distinguer deux mots de passe du
    même compte —, sans allonger inutilement le jeton.
    """
    return hashlib.blake2s(
        secret.encode("utf-8"), key=contexte.courante().secret.encode("utf-8")[:32], digest_size=8
    ).hexdigest()


#: Ce qui tient lieu de condensé à un compte sans mot de passe — aucun condensé bcrypt ne
#: s'écrit ainsi (ils commencent par « $ »).
SANS_MOT_DE_PASSE = "sans-mot-de-passe"


def empreinte_du_compte(hashed_password: str | None, generation: int = 0) -> str:
    """L'empreinte que porte le jeton d'accès, et que `_get_current_user` compare.

    Elle change quand le mot de passe change (#1063) ET quand un jeton de
    rafraîchissement rejoué incrémente `generation_sessions` (#2481) : dans les
    deux cas, tous les jetons d'accès du compte tombent au geste suivant. Une
    seule valeur, une seule comparaison — pas de liste de révocation.

    ⚠️ La génération 0 rend l'empreinte d'avant #2481, le condensé seul : sans
    cela, la mise en production aurait refusé tous les jetons d'accès en cours.

    Un compte SANS mot de passe (`None`, #3775) a la sienne, `SANS_MOT_DE_PASSE` : en
    poser un la change, comme en changer. Ici, et non chez les appelants : ils sont six,
    et celui qui l'oublierait refuserait la session qu'un autre vient d'ouvrir. Elle
    est la même pour tous ces comptes, sans conséquence : le jeton est signé et nomme
    le sien (`sub`).
    """
    condense = hashed_password or SANS_MOT_DE_PASSE
    if not generation:
        return empreinte_secret(condense)
    return empreinte_secret(f"{condense}#{generation}")


def create_access_token(
    data: dict, expires_delta: Optional[timedelta] = None, empreinte: str | None = None
) -> str:
    to_encode = data.copy()
    expire = horloge.maintenant() + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire, "type": "access"})
    if empreinte is not None:
        to_encode["pwd"] = empreinte
    return jwt.encode(to_encode, contexte.courante().secret, algorithm=settings.algorithm)


def creer_jeton_acces(
    user_id: int, hashed_password: str | None, generation: int = 0, session_id: str | None = None
) -> str:
    """LA porte d'émission d'un jeton d'accès (#1063, 22/09/2026).

    ## Pourquoi une porte, et pas deux appels qui composent leur charge

    Le jeton était fabriqué à la connexion ET au rafraîchissement, chacun
    écrivant son propre dictionnaire. Un jeton émis sans empreinte est
    aujourd'hui REFUSÉ : une porte oubliée ne se verrait pas à la relecture,
    elle déconnecterait des gens. `test_jeton_revocable.py` refuse un second
    appelant de `create_access_token`.

    ## Ce que l'empreinte apporte

    Le jeton d'accès est autoporteur : rien, côté serveur, ne pouvait
    l'invalider avant ses 120 minutes — ni un changement de mot de passe, ni une
    déconnexion. L'empreinte répond au premier, pas à la seconde : une
    déconnexion ne la change pas, elle ferme la SESSION (ci-dessous).
    Il porte désormais l'empreinte du condensé du mot de passe, que
    `_get_current_user` compare à celle du compte qu'il charge **déjà**. Coût :
    nul. Effet : un mot de passe changé — ou un jeton de rafraîchissement rejoué,
    qui incrémente `generation` (#2481) — invalide d'un coup tous les jetons.

    ## La session (`sid`, 23/11/2026)

    `session_id` est la session des jetons de rafraîchissement émis avec lui
    (`auth/jetons_rafraichissement.py`). Le jeton qui la porte n'est accepté que
    tant qu'elle est ouverte : la déconnexion ferme ainsi la session présentée,
    jetons d'accès compris, sans toucher aux autres. Ce n'est plus gratuit — une
    lecture indexée par requête —, et c'est le prix de l'arbitrage. Sans
    `session_id` (un jeton d'avant), le jeton est jugé sur l'empreinte seule.
    """
    charge = {"sub": str(user_id)}
    if session_id is not None:
        charge["sid"] = session_id
    return create_access_token(charge, empreinte=empreinte_du_compte(hashed_password, generation))


def create_refresh_token(data: dict) -> str:
    """Un jeton de rafraîchissement — **unique par construction**.

    ## Pourquoi le `jti` (19/08/2026, trouvé par le point 6 du pré-check)

    Le contenu était entièrement déterministe : `{"sub": …, "exp": …, "type": …}`.
    `exp` a une résolution d'UNE SECONDE. Deux rafraîchissements du même
    utilisateur dans la même seconde produisaient donc deux jetons **identiques
    octet pour octet**, et la colonne `refresh_token.token` étant UNIQUE :

        IntegrityError: UNIQUE constraint failed: refresh_token.token
        POST /auth/refresh → 500

    Ce n'était pas un cas de bord. Quand une page charge, plusieurs appels
    reçoivent 401 **en même temps** et déclenchent chacun un rafraîchissement :
    sur les dernières 24 h de production, **4 collisions pour 4 appels** — c'est
    la totalité d'entre eux.

    `jti` est le champ prévu pour cela par la RFC 7519 (« JWT ID ») : un
    identifiant unique par jeton. `token_urlsafe(16)` donne 128 bits d'entropie,
    tirés de `secrets` — le générateur cryptographique, jamais `random`.

    ⚠️ Le jeton d'accès n'en a pas besoin : il n'est stocké nulle part, donc
    aucune contrainte d'unicité ne le concerne. En ajouter un rallongerait chaque
    en-tête de requête sans rien protéger.
    """
    to_encode = data.copy()
    expire = horloge.maintenant() + timedelta(days=settings.refresh_token_expire_days)
    to_encode.update({"exp": expire, "type": "refresh", "jti": secrets.token_urlsafe(16)})
    return jwt.encode(to_encode, contexte.courante().secret, algorithm=settings.algorithm)


def creer_jeton_court(type_: str, charge: dict, duree: timedelta) -> str:
    """Un jeton signé à usage étroit — son `type` le distingue des jetons de session, que
    `_get_current_user` et `refresh` refusent sur ce champ. Il n'est stocké nulle part :
    ce qu'il désigne (un compte, son mot de passe, ses passkeys) est relu à son usage.
    Premier usage : le lien de secours des passkeys (`auth/passkey_admin`, #3775)."""
    to_encode = {**charge, "exp": horloge.maintenant() + duree, "type": type_}
    return jwt.encode(to_encode, contexte.courante().secret, algorithm=settings.algorithm)


def decode_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, contexte.courante().secret, algorithms=[settings.algorithm])
        return payload
    except PyJWTError:
        return None
