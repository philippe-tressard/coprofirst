"""Compter sans le nom : les visites de qui a répondu « Non, anonyme » (#4287).

Des compteurs par jour, jamais un évènement : ni compte, ni heure, ni détail. La page (aux
identifiants masqués), le profil, le bâtiment, l'accès et l'appareil se comptent à part, jamais croisés.

**Le seuil** : ces comptes sont NOMMÉS dans la Télémétrie (liste « Refusent »). Un compteur
alimenté par une seule personne la décrirait : l'API ne rend aucun nombre sous `SEUIL`, ni
directement ni par soustraction, et un profil ou un bâtiment ne sort que s'il réunit autant de
comptes à lui seul.
"""

import re
from collections import Counter
from datetime import date, datetime

from sqlalchemy import func
from sqlmodel import Session, select

from app.models.core import Batiment, Utilisateur
from app.models.telemetrie import CompteurAnonyme
from app.utils import horloge
from app.utils.batiments import libelle_batiment
from app.utils.canaux_audience import libelle_appareil, libelle_canal
from app.utils.comptes import comptes_ouverts
from app.utils.roles_libelles import libelle_statut
from app.utils.telemetrie_compte import compte_anonymement
from app.utils.valeurs import valeur

#: En dessous de ce nombre de comptes, un compteur désignerait quelqu'un.
SEUIL = 5
#: Les pages rendues, les plus vues d'abord.
PAGES_AFFICHEES = 20
#: La case « non précisé » : comptée comme les autres, sinon le total d'une autre répartition
#: moins celle-ci la redonnerait.
SANS = "-"


def _page(page: str) -> str:
    return re.sub(r"/\d+", "/#", page.split("?")[0])


def compter(
    session: Session,
    user: Utilisateur,
    pages: list[str],
    canal: str,
    appareil: str | None,
    instant: datetime,
) -> None:
    """Ajoute les pages vues d'un lot aux compteurs du jour — sans `commit`."""
    if not pages:
        return
    jour = horloge.jour_civil(instant).isoformat()
    ajouts = Counter(("page", _page(p)) for p in pages)
    for categorie, cle in (
        ("profil", valeur(user.statut) if user.statut else SANS),
        ("batiment", str(user.batiment_id) if user.batiment_id else SANS),
        ("acces", canal),
        ("appareil", appareil or SANS),
    ):
        ajouts[(categorie, cle)] += len(pages)
    for (categorie, cle), n in ajouts.items():
        ligne = session.exec(
            select(CompteurAnonyme).where(
                CompteurAnonyme.jour == jour,
                CompteurAnonyme.categorie == categorie,
                CompteurAnonyme.valeur == cle,
            )
        ).first() or CompteurAnonyme(jour=jour, categorie=categorie, valeur=cle)
        ligne.total += n
        session.add(ligne)


def _publiables(lignes: list[tuple[str, int, int]]) -> list[dict]:
    """(libellé, visites, comptes) → ce qui se montre d'une répartition.

    Une case de moins de `SEUIL` visites ou comptes se tait. Et ce qui est tu se retrouverait
    par soustraction d'une autre répartition du même total : tant que la somme tue reste sous le
    seuil, la plus petite case montrée se tait aussi.
    """
    ordre = sorted(lignes, key=lambda x: (-x[1], x[0]))
    montrees = [x for x in ordre if x[1] >= SEUIL and x[2] >= SEUIL]
    tues = [x for x in ordre if x not in montrees]
    while montrees and tues and min(sum(t[1] for t in tues), sum(t[2] for t in tues)) < SEUIL:
        tues.append(montrees.pop())
    return [{"libelle": libelle, "total": total} for libelle, total, _ in montrees]


def synthese(session: Session, depuis: date, langue: str) -> dict:
    """Les visites sans nom depuis `depuis` (inclus). Aucun nombre sous le seuil ne sort d'ici."""
    comptes = [c for c in comptes_ouverts(session) if compte_anonymement(c)]
    rendu = {"assez": len(comptes) >= SEUIL, "seuil": SEUIL}
    rendu |= {cle: [] for cle in ("pages", "profils", "batiments", "acces", "appareils")}
    if not rendu["assez"]:
        return rendu
    totaux = session.exec(
        select(CompteurAnonyme.categorie, CompteurAnonyme.valeur, func.sum(CompteurAnonyme.total))
        .where(CompteurAnonyme.jour >= depuis.isoformat())
        .group_by(CompteurAnonyme.categorie, CompteurAnonyme.valeur)
    ).all()
    #  Le profil et le bâtiment sont connus du compte : on sait combien sont derrière un
    #  chiffre. La page, l'accès et l'appareil, non : ils se tiennent au nombre de visites.
    connus = {
        "profil": Counter(valeur(c.statut) if c.statut else SANS for c in comptes),
        "batiment": Counter(str(c.batiment_id) if c.batiment_id else SANS for c in comptes),
    }
    lignes: dict[str, list[tuple[str, int, int]]] = {}
    for categorie, cle, total in totaux:
        derriere = connus[categorie][cle] if categorie in connus else len(comptes)
        lignes.setdefault(categorie, []).append((cle, total, derriere))
    for categorie, nom, libelle in (
        ("page", "pages", lambda cle: cle),
        ("profil", "profils", lambda cle: libelle_statut(cle, langue)),
        ("batiment", "batiments", lambda cle: _batiment(session, cle, langue)),
        ("acces", "acces", lambda cle: libelle_canal(cle, langue)),
        ("appareil", "appareils", lambda cle: libelle_appareil(cle, langue)),
    ):
        rendu[nom] = [
            {
                **ligne,
                "libelle": libelle_appareil(None, langue)
                if ligne["libelle"] == SANS
                else libelle(ligne["libelle"]),
            }
            for ligne in _publiables(lignes.get(categorie, []))
        ]
    rendu["pages"] = rendu["pages"][:PAGES_AFFICHEES]
    return rendu


def _batiment(session: Session, cle: str, langue: str) -> str:
    batiment = session.get(Batiment, int(cle))
    return libelle_batiment(batiment, langue) if batiment else cle
