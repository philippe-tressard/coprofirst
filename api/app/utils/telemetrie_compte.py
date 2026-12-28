"""Ce que la mesure d'audience garde d'UN compte : son accord (#4226) et son effacement (#1629).

**L'accord** : une page vue ne porte le compte que s'il a répondu OUI (Philippe,
27/12/2026). NON : plus rien n'est enregistré, et ce qui était rattaché s'efface. Pas encore
répondu : la vue est comptée comme celle d'un visiteur, sans identifiant.

**Quand la question s'affiche** (#4255) : rien le jour de la première connexion ; elle vient à
la première visite d'un AUTRE jour, et reste tant qu'on ne lui a ni répondu ni fermé. Fermée,
elle ne revient plus ; le compte reste sans réponse, et le profil garde le choix.

Trois tables portent le compte : les évènements (30 jours), la présence
mensuelle et le jour de la dernière visite (12 mois). Trois gestes les
effacent — le compte lui-même depuis son profil (`DELETE /auth/me/telemetrie`,
RGPD art. 17), son refus de la mesure et l'administrateur qui supprime le compte. Ce dernier n'effaçait
que les évènements : la présence mensuelle d'un compte supprimé restait en
base, sans clé étrangère pour la retenir (`purge_referentielle` ne voit que les
clés déclarées), et un nouveau compte qui aurait repris son identifiant en
aurait hérité. La liste vit ICI, et les trois gestes l'appellent.
"""

from datetime import datetime

from sqlmodel import Session, select

from app.models.core import Utilisateur
from app.models.telemetrie import DerniereVisite, PresenceMensuelle, TelemetryEvent
from app.utils import horloge
from app.utils.comptes import comptes_ouverts
from app.utils.demo import est_demo
from app.utils.noms import nom_affiche

#: Les valeurs de `Utilisateur.telemetrie_question` ; `None` : pas encore venue.
QUESTION_A_POSER = "a_poser"
QUESTION_FERMEE = "fermee"
#: A répondu à l'ancien texte : la question lui est reposée une fois (#4287, migration 0439).
QUESTION_A_REPOSER = "a_reposer"
#: « Plus tard » (#4287) : ce que la question redevient à la connexion suivante. La version
#: posée est retenue : une question reposée revient comme reposée.
REPORTS = {QUESTION_A_POSER: "plus_tard", QUESTION_A_REPOSER: "plus_tard_reposee"}
_RETOURS = {report: question for question, report in REPORTS.items()}


def refuse_la_mesure(user: Utilisateur) -> bool:
    """A-t-il répondu NON ? Aucune page vue ne porte alors son compte."""
    return user.opt_out_telemetrie and user.telemetrie_repondu_le is not None


def rien_n_est_mesure(user: Utilisateur) -> bool:
    """Un « Non » donné à l'ancien texte (« plus rien n'est mesuré ») : rien, pas même un compteur."""
    return refuse_la_mesure(user) and user.telemetrie_anonyme_le is None


def compte_anonymement(user: Utilisateur) -> bool:
    """Un « Non » donné au nouveau texte : compté par jour, sans son compte (#4287)."""
    return refuse_la_mesure(user) and user.telemetrie_anonyme_le is not None


def question_reposee(user: Utilisateur) -> bool:
    """La question revient-elle, parce que ce que « Non » veut dire a changé ?"""
    return user.telemetrie_question == QUESTION_A_REPOSER and not est_demo()


def compte_a_rattacher(user: Utilisateur | None) -> int | None:
    """Le compte que porte une page vue : celui qui a dit OUI, réponse datée. Un visiteur, ou
    un compte qui n'a pas encore répondu, est compté sans identifiant."""
    if user is None or user.opt_out_telemetrie or user.telemetrie_repondu_le is None:
        return None
    return user.id


def accord_a_demander(user: Utilisateur) -> bool:
    """La réponse manque-t-elle encore ? Jamais en démo : ses comptes sont partagés, la
    réponse d'un visiteur vaudrait pour tous les autres."""
    return user.telemetrie_repondu_le is None and not est_demo()


def reponses(session: Session) -> dict:
    """Qui accepte, qui refuse, parmi les comptes ouverts, par nom (#4257). Un compte sans
    réponse datée n'est ni l'un ni l'autre : il n'est que compté."""
    ouverts = comptes_ouverts(session)
    dates = [c for c in ouverts if c.telemetrie_repondu_le is not None]

    def lignes(refus: bool) -> list[dict]:
        choisis = [c for c in dates if refuse_la_mesure(c) is refus]
        return sorted(
            (
                {
                    "user_id": c.id,
                    "nom": nom_affiche(c.prenom, c.nom),
                    "repondu_le": c.telemetrie_repondu_le,
                }
                for c in choisis
            ),
            key=lambda ligne: ligne["nom"].casefold(),
        )

    return {
        "acceptent": lignes(False),
        "refusent": lignes(True),
        "sans_reponse": len(ouverts) - len(dates),
    }


def reporter_la_question(session: Session, user: Utilisateur) -> None:
    """« Plus tard » : ni réponse ni refus, la question reviendra — sans `commit`."""
    user.telemetrie_question = REPORTS.get(user.telemetrie_question, user.telemetrie_question)
    session.add(user)


def noter_visite(user: Utilisateur, maintenant: datetime, *, renouvellement: bool = False) -> None:
    """Le compte revient-il un autre jour que sa dernière venue ? La question peut alors
    s'afficher. À appeler AVANT `marquer_activite`, qui écrase cette dernière venue."""
    derniere = user.derniere_connexion
    autre_jour = derniere is not None and horloge.jour_civil(derniere) != horloge.jour_civil(
        maintenant
    )
    if user.telemetrie_question in _RETOURS:
        #  Reportée : à la connexion, ou à une visite d'un autre jour pour qui reste connecté.
        if not renouvellement or autre_jour:
            user.telemetrie_question = _RETOURS[user.telemetrie_question]
    elif user.telemetrie_question is None and autre_jour:
        user.telemetrie_question = QUESTION_A_POSER


def question_a_poser(user: Utilisateur) -> bool:
    """La fenêtre s'affiche-t-elle à cette ouverture du site ?"""
    return accord_a_demander(user) and user.telemetrie_question == QUESTION_A_POSER


def fermer_la_question(session: Session, user: Utilisateur) -> None:
    """Fermée sans répondre : elle ne revient plus — sans `commit`. Ce n'est PAS une réponse."""
    user.telemetrie_question = QUESTION_FERMEE
    session.add(user)


def enregistrer_reponse(
    session: Session, user: Utilisateur, *, accepte: bool, anonyme: bool = False
) -> None:
    """Oui ou non, et quand — sans `commit`. Un NON efface ce qui était rattaché.

    `anonyme` : la réponse a été donnée au texte qui annonce le comptage sans nom. Un client
    qui ne le dit pas (une app publiée) montre encore l'ancien : son « Non » ne compte rien.
    """
    user.opt_out_telemetrie = not accepte
    user.telemetrie_repondu_le = horloge.maintenant()
    user.telemetrie_anonyme_le = user.telemetrie_repondu_le if anonyme else None
    if user.telemetrie_question in (QUESTION_A_REPOSER, *REPORTS.values()):
        user.telemetrie_question = QUESTION_FERMEE
    session.add(user)
    if not accepte:
        effacer_telemetrie(session, user.id)


def effacer_telemetrie(session: Session, user_id: int) -> None:
    """Efface tout ce que la mesure d'audience tient de ce compte — sans `commit`."""
    for modele in (TelemetryEvent, PresenceMensuelle):
        for ligne in session.exec(select(modele).where(modele.user_id == user_id)).all():
            session.delete(ligne)
    visite = session.get(DerniereVisite, user_id)
    if visite is not None:
        session.delete(visite)
