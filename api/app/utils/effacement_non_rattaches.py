"""Effacer, chaque nuit, les fichiers envoyés que rien ne cite — juste après leur relevé.

## Ce que l'accord permet (Philippe, 29/12/2026), et rien de plus

L'envoi est noté dans `fichier_recu`, il a plus de `AGE_JOURS` jours, rien ne le cite : ce que
rend `fichiers_non_rattaches.relever`, et lui seul. L'accord vaut pour la résidence de
référence ; ailleurs, le relevé se fait et rien ne s'efface.
La politique servie le dit là, et là seulement (`seed/contenus_legaux_fichiers`) : étendre
l'effacement, c'est l'écrire au gabarit dans le même lot.

## Au moindre doute, on s'arrête

- un relevé `inconnu` n'efface rien ;
- sans sauvegarde réussie récente, rien : c'est elle qui permet de reprendre un fichier, le
  temps que la rotation la garde ;
- chaque fichier est jugé de NOUVEAU, base entière relue, juste avant de partir : cité depuis,
  il reste ; un doute à ce moment-là arrête tout le passage, comme une erreur du disque ;
- au plus `PLAFOND` fichiers par nuit, les plus anciens d'abord.

Pas de quarantaine : le fichier est dans chaque sauvegarde des jours d'avant. Un dossier de plus
devrait être fermé au public, copié à la bascule et purgé à son tour, pour la même chose.

## Deux nœuds

`stockage().supprimer`, la seule porte : l'effacement est noté, le pair le rejoue en prenant la
main (`effacements`). La tâche ne passe que sur le nœud actif, loin de la bascule.

Au journal de sécurité : une ligne par fichier effacé, puis le bilan — identifiant, jour, type,
taille, jamais un nom. 🔒 `test_effacement_non_rattaches.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.utils import installation
from app.utils.backup import sauvegarde_recente
from app.utils.fichiers_non_rattaches import NonRattache, Releve, relever, relever_chaque_nuit
from app.utils.journal_securite import journaliser_securite
from app.utils.stockage import stockage

#: Les fichiers effacés au plus en une nuit. La résidence en comptait dix-huit, toute son
#: histoire réunie (29/12/2026) : deux nuits, le temps de voir le premier bilan.
PLAFOND = 10


@dataclass
class Bilan:
    a_effacer: int = 0
    effaces: int = 0
    gardes: int = 0  #: cités, ou disparus, depuis le relevé
    arret: str = ""  #: ce qui a arrêté le passage ; vide s'il est allé au bout


def _empechement(releve: Releve) -> str:
    """Pourquoi rien ne s'efface cette nuit, ou une chaîne vide."""
    from app import contexte

    if releve.etat != "complet":
        return "relevé inconnu"
    if not installation.est_reference():
        return "hors de la résidence de référence"
    with contexte.nouvelle_session() as session:
        return "" if sauvegarde_recente(session) else "aucune sauvegarde récente"


def _effacer_un(fichier: NonRattache, bilan: Bilan) -> None:
    """Juge de nouveau, puis efface. Pose `bilan.arret` au moindre doute."""
    from app import contexte

    with contexte.nouvelle_session() as session:
        encore = relever(session, seulement=fichier.id)
    if encore.etat != "complet":
        bilan.arret = "relevé inconnu juste avant un effacement"
    elif [f.cle for f in encore.fichiers] != [fichier.cle]:
        bilan.gardes += 1
    else:
        stockage().supprimer(fichier.cle)
        bilan.effaces += 1
        journaliser_securite("fichier_non_rattache_efface", detail=str(fichier))


def effacer(releve: Releve) -> Bilan:
    """Efface, dans les gardes de l'en-tête, ce que `releve` a listé. ⚠️ Ne lève jamais."""
    bilan = Bilan(a_effacer=len(releve.fichiers))
    try:
        bilan.arret = _empechement(releve)
        for fichier in releve.fichiers[:PLAFOND]:
            if bilan.arret:
                break
            _effacer_un(fichier, bilan)
    except Exception as exc:  # noqa: BLE001 — une erreur arrête le passage, et se dit
        #  Le TYPE seul : le message d'une erreur de fichier porte un chemin, donc un nom.
        bilan.arret = type(exc).__name__
    journaliser_securite("effacement_non_rattaches", detail=en_clair(bilan))
    return bilan


def en_clair(b: Bilan) -> str:
    texte = (
        f"{b.effaces} effacé(s) sur {b.a_effacer} (au plus {PLAFOND} par nuit), "
        f"{b.gardes} gardé(s) après relecture"
    )
    return f"{texte} ; passage arrêté : {b.arret}" if b.arret else texte


def passer_chaque_nuit() -> Bilan:
    """La tâche permanente : le relevé, puis l'effacement de ce qu'il a listé."""
    return effacer(relever_chaque_nuit())


def enregistrer(planificateur) -> None:
    """Chaque jour à 05:20 — loin de la bascule (02:00) et après les purges de 04:30 à 05:00 —,
    pour chaque copropriété. L'API ne tourne que sur le nœud actif."""
    from app import contexte

    planificateur.add_job(
        contexte.pour_chaque_copropriete(passer_chaque_nuit, "fichiers_non_rattaches"),
        "cron",
        hour=5,
        minute=20,
        id="fichiers_non_rattaches",
    )


__all__ = ["PLAFOND", "Bilan", "effacer", "en_clair", "enregistrer", "passer_chaque_nuit"]
