import logging
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import exc, util
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import QueuePool
from sqlalchemy.util import queue as file_d_attente
from sqlmodel import create_engine, Session, SQLModel

from app import boucle, connexions_tenues
from app import erreurs_sql  # noqa: F401 — aucune valeur dans une erreur SQL
from app.contexte import de_la_configuration

logger = logging.getLogger("hostachy.db")

#: L'attente qu'un fil s'accorde pour une connexion, dans un bloc `attente_bornee` —
#: `None` hors d'un tel bloc : le délai du pool.
_attente: ContextVar[float | None] = ContextVar("attente_bornee", default=None)


class ConnexionRefusee(exc.TimeoutError):
    """Aucune connexion libre, et l'appelant ne pouvait pas l'attendre (`ReserveBornee`)."""


@contextmanager
def attente_bornee(secondes: float) -> Iterator[None]:
    """Dans ce bloc, ce fil n'attend pas une connexion plus de `secondes`.

    Pour une lecture faite par un fil qui TIENT déjà une connexion (un cache relu
    pendant une requête, `utils/cache_relu`) : attendre le délai du pool, c'est retenir
    trente secondes la connexion que d'autres attendent — et, si tous attendent la
    même chose, personne ne rend rien (#3897).
    """
    jeton = _attente.set(secondes)
    try:
        yield
    finally:
        _attente.reset(jeton)


class ReserveBornee(QueuePool):
    """Le pool de la production, où le fil de la boucle n'ATTEND jamais (#3897).

    `QueuePool` fait patienter l'appelant jusqu'à son délai (30 s) quand tout est pris.
    Dans un fil du pool de fils, c'est une file d'attente. Dans le fil de la boucle,
    c'est l'arrêt du site : rendre la session d'une requête passe par la boucle, qui
    attend donc une connexion qu'elle seule peut faire rendre. Ici elle prend une
    connexion libre, en ouvre une tant que le débordement le permet, sinon reçoit
    `ConnexionRefusee` sur-le-champ : une réponse en erreur, jamais un site figé.

    Rien ne DOIT lire la base dans ce fil pendant qu'une requête est servie
    (`app/boucle`) ; cette classe borne le coût du chemin qu'aucun test n'aurait vu.
    Le démarrage, qui tourne dans ce fil sans rien retenir, garde le délai du pool.
    Un bloc `attente_bornee` donne la même prise, avec un délai court, au fil qui
    tient déjà une connexion — et la requête qui demande une SECONDE connexion de ce
    pool la reçoit d'office (`connexions_tenues.ATTENTE_SECONDE`, #3899) : quinze
    requêtes qui attendent chacune la seconde ne rendraient jamais la première.

    Elle s'appuie sur les rouages de `QueuePool._do_get` : 🔒
    `tests/test_reserve_bornee.py` joue ses trois issues sur un vrai serveur, et tombe
    à la montée de version qui les déplacerait.
    """

    def _do_get(self):
        attente = 0.0 if boucle.retient_le_service() else _attente.get()
        seconde = attente is None and connexions_tenues.tenues(self) >= 1
        if seconde:
            attente = connexions_tenues.ATTENTE_SECONDE
        if attente is None:
            return super()._do_get()
        prise = self._prise_sans_attendre()
        if prise is None and attente > 0:
            try:
                prise = self._pool.get(True, attente)
            except file_d_attente.Empty:
                #  Rien de rendu — mais une connexion a pu être FERMÉE entre-temps,
                #  ce qui libère une place sans rien remettre dans la file.
                prise = self._prise_sans_attendre()
        if prise is None:
            raise ConnexionRefusee(
                f"Les {self.size()} connexions et leurs {self._max_overflow} de débordement "
                "sont prises : connexion refusée "
                + (
                    f"après {attente:.1f} s (attente bornée"
                    + (", seconde connexion de la requête)" if seconde else ")")
                    if attente > 0
                    else "sans attendre (fil de la boucle)"
                ),
                code="3o7r",
            )
        return prise

    def _prise_sans_attendre(self):
        """Une connexion libre, sinon une neuve si le débordement le permet, sinon `None`."""
        try:
            return self._pool.get(False)
        except file_d_attente.Empty:
            pass
        if not self._inc_overflow():
            return None
        try:
            return self._create_connection()
        except BaseException:
            with util.safe_reraise():
                self._dec_overflow()
            raise


def creer_moteur(url: str):
    """Le moteur d'UNE base, réglé comme la production (#1746).

    `engine` ci-dessous est celui de l'unique copropriété ; `contexte.moteur()`
    l'appelle aussi pour une autre copropriété — une seule recette, jamais deux
    bases réglées différemment.
    """
    return create_engine(
        url,
        echo=False,
        pool_pre_ping=True,  # Teste chaque connexion avant usage : un serveur redémarré ne laisse pas de connexion morte
        poolclass=ReserveBornee,  # le fil de la boucle n'attend jamais une connexion (#3897)
    )


#  Le moteur de l'UNIQUE copropriété de la phase 2 : son URL vient du contexte (#1744), jamais
#  de `settings`. Ce module le construit ; le reste de l'application le demande à
#  `contexte.moteur()` / `contexte.nouvelle_session()` — 🔒 test_contexte_source_unique.
engine = creer_moteur(de_la_configuration().url_base)


def get_session():
    """Dépendance FastAPI : session DB avec auto-reconnexion sur OperationalError.

    Si SQLAlchemy perd le serveur (redémarrage, connexion coupée), on purge le
    pool avant de propager l'exception — qui sera capturée par le handler global
    dans main.py.
    """
    #  Le moteur de la copropriété que la requête sert (#1746) : posée à l'entrée
    #  par `contexte.ResolutionCopropriete`.
    from app import contexte

    moteur = contexte.moteur()
    try:
        with Session(moteur) as session:
            yield session
    except OperationalError as exc:
        logger.error("DB OperationalError — purge du pool et reconnexion : %s", exc)
        moteur.dispose()  # ferme toutes les connexions, force fresh connections
        # La requête en cours échoue proprement ; le prochain appel repartira sain
        raise


def create_db_and_tables():
    #  Dans la base de la copropriété servie (#1746), jamais dans celle par défaut.
    from app import contexte

    SQLModel.metadata.create_all(contexte.moteur())
