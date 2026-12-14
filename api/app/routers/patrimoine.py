"""Périmètres — lecture pour tous, écriture pour l'administration.

L'arborescence remplace la table de libellés qui était écrite en dur à deux
endroits, avec deux contenus différents (`utils/perimetres.py` allait jusqu'à
`bat:9`, `front/src/lib/utils.ts` s'arrêtait à `bat:4`). Ce router est ce qui la
rend **éditable** : une autre copropriété n'a ni AFUL, ni quatre bâtiments, ni
forcément de caves, et doit pouvoir tout reconstruire sans livraison.

**Sous session, jamais public.** L'arborescence décrit la copropriété bâtiment par
bâtiment ; rien ici n'a à être lisible sans être connecté. Ce n'est pas dans la
liste blanche de `routers/config.py` et cela n'y entrera pas — l'audit du
26/07/2026 a montré ce que coûte une liste noire à cet endroit.

Trois refus serveur, et ils ne sont pas décoratifs :

1. **Le `code` ne se modifie pas.** C'est lui qui est stocké dans les tickets, les
   actualités et les événements déjà publiés : le changer les orphelinerait en
   silence. Le libellé, lui, se change librement — c'est la raison d'être de l'écran.
2. **Pas de cycle de parenté.** Une boucle rendrait la remontée d'arbre infinie ;
   les lecteurs s'en protègent déjà, mais accepter la donnée serait accepter
   d'écrire un état que rien ne peut interpréter.
3. **Pas de suppression d'un nœud cité par un contenu** — ni d'une branche dont
   un nœud l'est. On propose de le désactiver : il disparaît de la saisie, et les
   contenus publiés gardent leur libellé et leur visibilité. C'est le mécanisme
   retenu pour « la cave relève d'un bâtiment » sans migrer une seule ligne.

Une branche — un nœud et ses descendants — se duplique ou se supprime d'un bloc
(13/10/2026) ; ses règles vivent dans `utils/perimetres/branche.py`.
"""

from app.utils import horloge
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.auth.deps import get_current_user, require_admin
from app.database import get_session
from app.models.perimetre import Perimetre
from app.models.core import (
    AnnonceHall,
    Batiment,
    Evenement,
    Ticket,
    Utilisateur,
)
from app.utils.batiments import libelle_batiment
from app.utils.langue import LANGUE_PAR_DEFAUT, langue_de_la_requete
from app.utils.lecture import lire_objet
from app.utils.acces_choix import fixer_acces, types_fixes_par_code
from app.utils.perimetres import (
    code_par_defaut,
    invalider_cache,
    parse_json_perimetres,
    parse_perimetres,
)
from app.utils.perimetres.branche import (
    descendants,
    enfants_par_parent,
    refus_copie,
    refus_duplication,
)
from app.utils.perimetres.deplacement import sens_admis
from app.utils.perimetres.niveaux import (
    hauteur,
    niveau,
    niveaux_libres,
    nouveaux_trop_profonds,
    refus_niveau,
    trop_profonds,
)
from app.utils.equipements import retirer_liens_du_perimetre
from app.utils.perimetres.libelles import perimetre_badge
from app.utils.perimetres.servi import libelle_complet
from app.utils.recuperer import ou_404

from app.routers.patrimoine_schemas import (  # ré-exportés (patrimoine_branche, tests)
    PerimetreCreate,
    PerimetreRead,
    PerimetreUpdate,
)

router = APIRouter(prefix="/perimetres", tags=["perimetres"])

#: Le refus d'un parent nommé par un code qui n'existe pas — créer, déplacer ou
#: copier sous un parent (`patrimoine_branche`) : un refus, un message (#2949).
PARENT_INCONNU = "Périmètre parent inconnu"


# ── Aides internes ────────────────────────────────────────────────────────────


def _codes_cites(session: Session) -> set[str]:
    """Tous les codes de périmètre cités par un contenu, quel que soit le format.

    Les trois entités qui portent un périmètre utilisent deux formats — JSON pour
    `perimetre_cible`, CSV pour `perimetre`.

    ⚠️ `Publication` n'en fait plus partie (#1091, 23/09/2026) : les actualités
    sont des affaires, la 0210 les a recopiées, et la table subsiste non lue —
    même raisonnement que pour les devis ci-dessous.

    ⚠️ `DevisPrestataire` en faisait partie, et ne le fait plus (#603) : son modèle
    a disparu. Sa table subsiste, non lue — un périmètre cité UNIQUEMENT par un
    devis dormant redevient donc supprimable. C'est voulu : plus rien n'affiche
    ces lignes, et les retenir ferait dépendre l'arborescence d'un contenu que
    personne ne peut plus voir ni corriger. On les analyse avec les mêmes fonctions
    que le reste du produit plutôt qu'avec un `LIKE` sur du JSON, qui donnerait des
    correspondances partielles (« bat:1 » trouvé dans « bat:12 »).
    """
    cites: set[str] = set()
    for modele, champ, json_ in (
        (Ticket, "perimetre_cible", True),
        (AnnonceHall, "perimetre_cible", True),
        (Evenement, "perimetre", False),
    ):
        #  `session.exec(select(<colonne>))` rend des SCALAIRES, pas des tuples à un
        #  élément — contrairement à `session.execute`. La première écriture
        #  dépaquetait `(valeur,)` et levait `ValueError: too many values to unpack`
        #  sur toute chaîne de plus d'un caractère, donc sur *toutes* les valeurs
        #  réelles. `GET /perimetres` répondait 500 en production (12/08/2026), et
        #  aucun test ne couvrait ce router.
        for valeur in session.exec(select(getattr(modele, champ))).all():
            analyse = parse_json_perimetres(valeur) if json_ else parse_perimetres(valeur)
            cites.update(c.strip().lower() for c in analyse if c and c.strip())
    return cites


def _profondeurs(noeuds: list[Perimetre]) -> dict[int, int]:
    par_id = {n.id: n for n in noeuds}
    profondeur: dict[int, int] = {}

    def calculer(noeud: Perimetre) -> int:
        if noeud.id in profondeur:
            return profondeur[noeud.id]
        #  Borné par `vus` : un cycle en base — écrit avant ce router, ou à la main —
        #  ne doit pas suspendre la requête (`standards/04`).
        vus: set[int] = set()
        courant, niveau = noeud, 0
        while courant.parent_id is not None and courant.id not in vus:
            vus.add(courant.id)
            suivant = par_id.get(courant.parent_id)
            if suivant is None:
                break
            niveau += 1
            courant = suivant
        profondeur[noeud.id] = niveau
        return niveau

    for noeud in noeuds:
        calculer(noeud)
    return profondeur


def _concerne_tous(noeud: Perimetre, par_id: dict[int, Perimetre]) -> bool:
    vus: set[int] = set()
    courant: Optional[Perimetre] = noeud
    while courant is not None and courant.id not in vus:
        if courant.portee_globale:
            return True
        vus.add(courant.id)
        courant = par_id.get(courant.parent_id)
    return False


def _lu(
    noeud: Perimetre,
    cites: set[str],
    parent: Optional[str],
    profondeur: int,
    concerne_tous: bool,
    branche: list[Perimetre],
    fixes: dict[str, list[str]],
    deplacements: list[str],
    racine: Optional[str],
    par_id: dict[int, Perimetre],
    noeuds: list[Perimetre],
    batiments: dict[int, str],
) -> PerimetreRead:
    """Un nœud lu sur le modèle, avec ce que l'arbre seul sait dire.

    🔴 Ce `PerimetreRead` était écrit DEUX FOIS, colonne par colonne, ici même —
    l'arbre et l'orphelin, qui ne diffèrent que par les trois valeurs passées en
    paramètre (#1563). Un champ ajouté au schéma devait l'être aux deux.
    """
    return lire_objet(
        PerimetreRead,
        noeud,
        parent=parent,
        profondeur=profondeur,
        niveau=niveau(noeud, par_id),
        niveaux_libres=niveaux_libres(noeud, par_id),
        hauteur=hauteur(noeud, noeuds),
        concerne_tous=concerne_tous,
        libelle_court=noeud.libelle_court or noeud.libelle,
        description=noeud.description or "",
        utilise=noeud.code.lower() in cites,
        nb_descendants=len(branche),
        dupliquable=refus_duplication(branche) is None,
        copiable=refus_copie(noeud, branche) is None,
        deplacements=deplacements,
        acces_fixes=fixes.get(noeud.code, []),
        par_defaut=racine is not None and noeud.code == racine,
        batiment_libelle=batiments.get(noeud.batiment_id) if noeud.batiment_id else None,
    )


def _libelles_batiments(session: Session, langue: str = LANGUE_PAR_DEFAUT) -> dict[int, str]:
    """« Bât. 1 (D) » par identifiant de bâtiment — `libelle_batiment`, seule écriture."""
    return {
        b.id: libelle_batiment(b, langue)
        for b in session.exec(select(Batiment)).all()
        if b.id is not None
    }


def _en_lecture(
    noeuds: list[Perimetre],
    cites: set[str],
    fixes: Optional[dict[str, list[str]]] = None,
    racine: Optional[str] = None,
    batiments: Optional[dict[int, str]] = None,
) -> list[PerimetreRead]:
    """L'arborescence à plat, en ordre d'affichage (parcours en profondeur).

    L'ordre est calculé ici plutôt que côté front : c'est la même question pour
    toutes les rubriques, et deux tris divergents sont un tri de trop. `racine` :
    le périmètre par défaut (`code_par_defaut`), qui ne change pas de niveau.
    """
    fixes = fixes or {}
    batiments = batiments or {}
    par_id = {n.id: n for n in noeuds}
    profondeur = _profondeurs(noeuds)

    enfants = enfants_par_parent(noeuds)

    sortie: list[PerimetreRead] = []
    vus: set[int] = set()

    def descendre(parent_id: Optional[int]) -> None:
        for noeud in enfants.get(parent_id, []):
            if noeud.id in vus:
                continue
            vus.add(noeud.id)
            parent = par_id[noeud.parent_id].code if noeud.parent_id in par_id else None
            sortie.append(
                _lu(
                    noeud,
                    cites,
                    parent,
                    profondeur.get(noeud.id, 0),
                    _concerne_tous(noeud, par_id),
                    descendants(noeud, noeuds),
                    fixes,
                    sens_admis(noeud, noeuds, racine),
                    racine,
                    par_id,
                    noeuds,
                    batiments,
                )
            )
            descendre(noeud.id)

    descendre(None)
    #  Un nœud dont le parent a disparu n'apparaîtrait dans aucune branche : on le
    #  rend quand même, sinon l'écran ne permettrait pas de le réparer.
    for noeud in noeuds:
        if noeud.id not in vus:
            sortie.append(
                _lu(
                    noeud,
                    cites,
                    None,
                    0,
                    noeud.portee_globale,
                    descendants(noeud, noeuds),
                    fixes,
                    [],
                    racine,
                    par_id,
                    noeuds,
                    batiments,
                )
            )
    return sortie


def _arbre_lu(session: Session, langue: str) -> list[PerimetreRead]:
    """L'arbre entier rendu, dans la langue du lecteur — la liste et un nœud seul."""
    return _en_lecture(
        list(session.exec(select(Perimetre)).all()),
        _codes_cites(session),
        types_fixes_par_code(session),
        code_par_defaut(),
        _libelles_batiments(session, langue),
    )


def _un(session: Session, noeud: Perimetre, langue: str) -> PerimetreRead:
    """Un nœud rendu **dans le contexte de l'arbre entier**.

    Le calculer isolément donnerait un `parent` toujours nul et une `profondeur`
    toujours à zéro : ces deux valeurs ne se déduisent pas d'une ligne seule.
    """
    for lu in _arbre_lu(session, langue):
        if lu.id == noeud.id:
            return lu
    raise HTTPException(500, "Périmètre introuvable après écriture.")


def _noeud(session: Session, perimetre_id: int) -> Perimetre:
    noeud = ou_404(session, Perimetre, perimetre_id, "Périmètre")
    return noeud


def _resoudre_parent(session: Session, code_parent: Optional[str]) -> Optional[int]:
    if not code_parent:
        return None
    parent = session.exec(select(Perimetre).where(Perimetre.code == code_parent)).first()
    if not parent:
        raise HTTPException(422, f"{PARENT_INCONNU} : {code_parent}")
    return parent.id


def _refuser_cycle(session: Session, noeud_id: int, parent_id: Optional[int]) -> None:
    """Un nœud ne peut pas devenir son propre ancêtre."""
    courant_id = parent_id
    vus: set[int] = set()
    while courant_id is not None and courant_id not in vus:
        if courant_id == noeud_id:
            raise HTTPException(422, "Ce déplacement ferait d'un périmètre son propre ancêtre.")
        vus.add(courant_id)
        parent = session.get(Perimetre, courant_id)
        courant_id = parent.parent_id if parent else None


# ── Lecture ───────────────────────────────────────────────────────────────────


@router.get("", response_model=list[PerimetreRead])
def lister_perimetres(
    session: Session = Depends(get_session),
    user: Utilisateur = Depends(get_current_user),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    return _arbre_lu(session, langue_de_la_requete(request))


class LibellePerimetreEntree(BaseModel):
    """Une sélection de périmètres — celle d'une saisie en cours."""

    codes: list[str] = Field(default_factory=list, max_length=64)


class LibellePerimetre(BaseModel):
    #: Le lieu nommé, MÊME par défaut (`perimetre_label`) — vide sans code.
    libelle: str
    #: Le badge 🔹 : vide pour le périmètre par défaut (`perimetre_badge`).
    badge: str


@router.post("/libelle", response_model=LibellePerimetre)
def nommer_une_selection(
    corps: LibellePerimetreEntree,
    _: Utilisateur = Depends(get_current_user),
):
    """Comment se nomme cette sélection (#2633) — l'aperçu d'une saisie : le
    formulaire ne compose plus le lieu, il le demande (arbitrage du 11/11/2026)."""
    return LibellePerimetre(
        libelle=libelle_complet(corps.codes), badge=perimetre_badge(corps.codes)
    )


# ── Écriture (administration) ─────────────────────────────────────────────────


@router.post("", response_model=PerimetreRead, status_code=201)
def creer_perimetre(
    body: PerimetreCreate,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    code = body.code.strip()
    if not code:
        raise HTTPException(422, "Le code est obligatoire.")
    if session.exec(select(Perimetre).where(Perimetre.code == code)).first():
        raise HTTPException(422, f"Le code « {code} » est déjà utilisé.")
    parent_id = _resoudre_parent(session, body.parent)
    trop_bas = refus_niveau(
        None, body.selectionnable, parent_id, list(session.exec(select(Perimetre)).all())
    )
    if trop_bas:
        raise HTTPException(422, trop_bas)

    noeud = Perimetre(
        code=code,
        parent_id=parent_id,
        libelle=body.libelle,
        libelle_court=body.libelle_court,
        description=body.description,
        icone=body.icone,
        batiment_id=body.batiment_id,
        portee_globale=body.portee_globale,
        selectionnable=body.selectionnable,
        privatif=body.privatif,
        hors_copropriete=body.hors_copropriete,
        ordre=body.ordre,
        modifie_par_id=admin.id,
        modifie_le=horloge.maintenant(),
    )
    session.add(noeud)
    session.commit()
    invalider_cache()
    return _un(session, noeud, langue_de_la_requete(request))


@router.patch("/{perimetre_id}", response_model=PerimetreRead)
def modifier_perimetre(
    perimetre_id: int,
    body: PerimetreUpdate,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_admin),
    request: Request = None,  # injectée par FastAPI ; `None` hors requête
):
    noeud = _noeud(session, perimetre_id)
    donnees = body.model_dump(exclude_unset=True)
    #  Le parent et `selectionnable` (un regroupement qui devient une cible fait
    #  descendre toute sa branche d'un niveau) changent des niveaux : on compare
    #  l'arbre avant et après, sans rien écrire tant que l'écart n'est pas jugé.
    avant = trop_profonds(list(session.exec(select(Perimetre)).all()))

    if "parent" in donnees:
        parent_id = _resoudre_parent(session, donnees.pop("parent"))
        _refuser_cycle(session, noeud.id, parent_id)
        noeud.parent_id = parent_id
    if "acces_fixes" in donnees:
        fixer_acces(session, noeud.code, donnees.pop("acces_fixes") or [])

    for champ, valeur in donnees.items():
        setattr(noeud, champ, valeur)

    session.add(noeud)
    trop_bas = nouveaux_trop_profonds(avant, list(session.exec(select(Perimetre)).all()))
    if trop_bas:
        session.rollback()
        raise HTTPException(422, trop_bas)
    noeud.modifie_par_id = admin.id
    noeud.modifie_le = horloge.maintenant()
    session.add(noeud)
    session.commit()
    invalider_cache()
    return _un(session, noeud, langue_de_la_requete(request))


@router.delete("/{perimetre_id}", status_code=204)
def supprimer_perimetre(
    perimetre_id: int,
    avec_descendants: bool = False,
    session: Session = Depends(get_session),
    admin: Utilisateur = Depends(require_admin),
):
    """Supprime un nœud — et sa branche si `avec_descendants`, que l'écran ne pose
    qu'après une confirmation qui les compte.

    🔴 Le drapeau est EXPLICITE : un client resté en cache, qui ignore la
    cascade, rencontre le refus d'avant au lieu d'emporter une branche en silence.
    Refusé dès qu'UN nœud de la branche est cité par un contenu : on désactive.
    """
    noeud = _noeud(session, perimetre_id)
    branche = descendants(noeud, list(session.exec(select(Perimetre)).all()))

    if branche and not avec_descendants:
        raise HTTPException(
            409,
            f"« {noeud.libelle} » contient {len(branche)} sous-périmètre(s). "
            "Confirmez leur suppression, ou déplacez-les d'abord.",
        )

    cites = _codes_cites(session)
    for n in (noeud, *branche):
        if n.code.lower() in cites:
            raise HTTPException(
                409,
                f"« {n.libelle} » est utilisé par des contenus déjà publiés. "
                "Désactivez-le : il disparaîtra de la saisie, et ces contenus garderont "
                "leur libellé et leur visibilité.",
            )

    #  Les enfants avant leurs parents : la clé `parent_id` ne doit jamais
    #  désigner une ligne déjà retirée.
    for n in (*reversed(branche), noeud):
        #  Un équipement qui s'y trouvait le perd, il ne disparaît pas (#2442).
        retirer_liens_du_perimetre(session, n.id)
        session.delete(n)
        session.flush()
    session.commit()
    invalider_cache()
