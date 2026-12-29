"""Flux — rubrique Tickets : ouvertures, changements d'état, réponses, commentaires.

Extrait de `flux.py` le 08/08/2026. Voir `__init__.py` pour la règle de découpage.

## Ce qui a été factorisé en même temps

Les quatre sources d'une ligne de ticket (état, réponse du CS, commentaire,
ticket neuf) recopiaient la même cascade de périmètre, et les blocs « réponse »
et « commentaire » étaient identiques **au caractère près** hors trois valeurs —
libellé, icône et préfixe d'identifiant — commentaire de six lignes compris,
recopié tel quel dans les deux. Deux écritures d'une même carte, c'est-à-dire
deux endroits à corriger : le 07/08/2026, il en a manqué un et la photo d'un
commentaire est restée invisible dans le fil.

Il n'en reste qu'une écriture : `_carte_mise_a_jour`, alimentée par
`_MISES_A_JOUR`. Ajouter un type d'évolution au fil est désormais une ligne de
table, pas un quatrième bloc à recopier.
"""

from functools import partial

from sqlalchemy import and_, or_
from sqlmodel import select

from app.models.core import (
    STATUTS_TICKET_ACTIFS,
    STATUTS_TICKET_CLOS,
    PrioriteTicket,
    Ticket,
    TicketEvolution,
    Utilisateur,
)
from app.models.synthese import VALIDEE
from app.utils.nature_affaire import ACTUALITE
from app.utils.dates_fr import duree_jhm
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler
from app.utils.etat_affaire import libelle_etat
from app.utils.affaire_absorbee import pas_absorbee
from app.utils.archivage import est_archivable, seuil_archivage_jours
from app.utils.badges_fil import badges_ticket
from app.utils.masquage import auteurs_masques
from app.utils.photos import parse_photos
from app.utils.recuperer import precharger
from app.utils.synthese_affaire.lecture import lisible, syntheses_courantes
from app.utils.valeurs import valeur
from app.utils.visibility import ticket_visible

from app.utils.copie_auteur import proprietaire
from .commun import (
    ContexteFlux,
    auteur_nom,
    pastilles_affaire,
    perimetres_de,
    pieces_de_evolution,
    repartir_pieces,
    strip_html,
)
from .schemas import FluxItem
from app.utils.corrections import est_correction

#: Évolutions qui produisent une carte « ticket mis à jour » sans changer l'état.
#: (type en base, préfixe d'identifiant, libellé, icône)
#:
#: 🔴 LES ICÔNES SONT CELLES DE `front/src/lib/evolutions.ts`, et elles doivent le
#: rester. Le 19/08/2026, la même notion était écrite QUATRE fois avec TROIS
#: valeurs : le bouton disait « 💬 Commenter », les deux fils affichaient 📝, et
#: cette table 🔧. Signalé à l'écran — *« pourquoi mon commentaire a une icône de
#: type relance ? »*.
#:
#: ⚠️ Front et API ne peuvent pas partager ce fichier : les contextes de build
#: sont `./api` et `./front`, rien de la racine n'entre dans les images. Les deux
#: écritures sont donc inévitables — c'est `api/tests/test_icones_evolution.py`
#: qui les empêche de diverger, pas la bonne volonté.
#:
#: Le LIBELLÉ, lui, reste propre à cet écran : « Mise à jour » décrit une carte de
#: flux, pas une entrée de fil. Ce sont deux rendus du même fait, et seule
#: l'icône est commune.
#  Le libellé est un gabarit du catalogue, dit dans la langue du lecteur à la pose
#  (#3392) ; 🔒 `test_fil_langue.py` exige qu'il y soit.
_MISES_A_JOUR = (
    ("reponse", "tk_rep", "Réponse du CS", "↩️"),
    ("commentaire", "tk_com", "Mise à jour", "💬"),
)


def _duree_resolution(tk, langue: str) -> str | None:
    """`00j23h54'` entre l'ouverture et la clôture ; `None` sans l'une des deux dates."""
    return duree_jhm(tk.ferme_le - tk.cree_le, langue) if tk.ferme_le and tk.cree_le else None


def detail_resolu(tk, langue: str) -> str:
    """« Résolu en 00j23h54' », dans la langue du lecteur ; « Résolu » sans durée.

    ⚠️ `is not None` et non `if duree`. L'ancien code testait un FLOAT : une résolution
    en moins de six minutes s'arrondissait à `0.0`, donc falsy, et la mention
    disparaissait — le ticket le plus vite résolu était le seul à ne pas le dire.
    `duree_jhm` rend `None` sur une donnée incohérente, jamais sur un zéro.
    """
    duree = _duree_resolution(tk, langue)
    if duree is None:
        return formuler("Résolu", langue)
    return formuler("Résolu en {duree}", langue, duree=duree)


def _meta_ticket(ctx: ContexteFlux, tk) -> dict:
    """Le socle de `meta` commun aux quatre cartes de ticket.

    🔴 `auteur` ajouté le 11/09/2026, signalé à l'écran : le fil ne disait pas
    QUI avait déposé le ticket, alors que sa propre carte le porte depuis le
    18/08 — « état, puis 🔹 périmètre, puis les marqueurs, puis l'auteur », un
    ordre lui-même repris de l'actualité. Le fil était le seul écran à ne pas
    suivre la règle, et il est celui qu'on regarde en premier.

    ⚠️ Il vit ICI, dans le socle des QUATRE cartes : l'écrire dans chacune aurait
    donné quatre occasions de l'oublier — c'est d'ailleurs ce qui vient d'arriver
    aux pièces jointes (#531).
    """
    return {
        "ticket_id": tk.id,
        "numero": tk.numero,
        "perimetre_codes": perimetres_de(tk),
        "description": strip_html(tk.description, 300),
        #  🔴 Le PROPRIÉTAIRE, pas celui qui a tapé (12/09/2026) : quand le
        #  conseil syndical enregistre le signalement d'un résident ou d'un
        #  intervenant, c'est ce dernier que le fil doit nommer. La règle vit dans
        #  `copie_auteur.proprietaire` — celle-là même qui décide à qui part la
        #  copie, pour que le nom lu et le destinataire servi soient la même
        #  personne.
        "auteur": proprietaire(ctx.session, tk)[0],
        #  La ligne de pastilles de la carte d'affaire, rendue telle quelle (27/09).
        "affaire": pastilles_affaire(tk, ctx.langue),
        #  🔴 La DEMANDE, rubrique à part de la carte dépliée (maquette A,
        #  15/10/2026) : sa date et SES pièces — jamais celles de la dernière
        #  suite. Son texte reste `description`, que la carte pliée lit aussi.
        "demande": {
            "le": tk.cree_le.isoformat(),
            **repartir_pieces(tk.photos_urls, tk.fichiers_urls),
        },
    }


def _derniere_suite(ctx: ContexteFlux, evol) -> dict:
    """La rubrique « Dernière mise à jour » : texte, auteur et pièces de L'ENTRÉE.

    Une seule écriture pour la carte de mise à jour ET celle de résolution :
    la seconde n'envoyait pas le texte de clôture, et la carte dépliée montrait
    ses photos sous le texte de la demande (TK-109008, 15/10/2026).

    `evol_pieces` sans repli sur l'affaire — la demande porte les siennes ;
    `photos_urls`, avec repli, reste la vignette de la carte pliée.
    """
    return {
        #  ⚠️ 400 et non 300 (#531). La carte PLIÉE affiche cet extrait sous le
        #  libellé, sur trois lignes au plus (`clamp-3`). 300 caractères en
        #  remplissent 2,3 : la coupure venait de la longueur, pas du gabarit.
        "evol_contenu": strip_html(evol.contenu, 400) if evol.contenu else None,
        "evol_auteur": auteur_nom(
            ctx.session, evol.auteur_id, getattr(evol, "auteur_qualite", None)
        ),
        "evol_pieces": repartir_pieces(evol.fichiers_urls),
    }


def _carte_mise_a_jour(ctx: ContexteFlux, evol, tk, *, ident, detail, icon, statut) -> FluxItem:
    """Carte « ticket mis à jour » — la seule écriture, pour les trois origines.

    Les pièces jointes de l'**évolution** priment sur celles du ticket. La carte
    annonce une mise à jour et affiche déjà `evol_contenu` : lui faire porter les
    photos d'origine montrerait une image vieille de dix jours à côté d'un texte
    du jour. Repli sur le ticket si l'évolution n'en porte aucune, pour ne rien
    retirer aux cartes qui fonctionnaient.

    Constaté le 07/08/2026 : les blocs « réponse » et « commentaire » n'émettaient
    aucune clé de pièce jointe, donc la carte du fil ne pouvait rien afficher même
    quand l'évolution en portait — alors que la photo l'était déjà dans le ticket
    et dans l'e-mail.
    """
    return FluxItem(
        id=ident,
        type="ticket_mis_a_jour",
        date=evol.cree_le,
        cree_le=tk.cree_le,
        titre=tk.titre,
        detail=detail,
        icon=icon,
        badges=badges_ticket(tk),
        lien="/tickets",
        meta={
            **_meta_ticket(ctx, tk),
            "statut": statut,
            "statut_libelle": libelle_etat(statut, ctx.langue),
            **pieces_de_evolution(evol, tk),
            **_derniere_suite(ctx, evol),
        },
    )


def _au_fil(ctx: ContexteFlux, date_de_la_carte):
    """Ce que le fil lit : ce qui est dans la fenêtre, et ce qui y échappe.

    📌 Une affaire ÉPINGLÉE y échappe, comme une actualité (`publications`) : sans quoi,
    restée muette plus de `_FENETRE_JOURS`, elle quittait le bandeau « Épinglé » de
    l'accueil en gardant sa pastille dans la liste Dossiers (18/12/2026).
    🔴 Une affaire URGENTE et non close aussi (#4339) : elle reste au bandeau « Urgence »
    jusqu'à sa clôture, et la fenêtre l'en aurait sortie sans que personne ne l'ait close.
    🔒 `test_registre_fil_http.py`.
    """
    return or_(
        date_de_la_carte >= ctx.since,
        Ticket.epingle,
        and_(
            Ticket.priorite == PrioriteTicket.haute,
            Ticket.statut.not_in(STATUTS_TICKET_CLOS),
        ),
    )


def _evolutions(ctx: ContexteFlux, type_evolution: str, masques: frozenset[int]):
    """Les évolutions d'un type donné, ticket joint, les plus récentes d'abord — sans celles
    de qui ce lecteur a masqué, comme sur la fiche du dossier (#4235) : l'affaire reste, et
    sa carte dit l'entrée d'avant."""
    return ctx.session.exec(
        select(TicketEvolution, Ticket)
        .join(Ticket, TicketEvolution.ticket_id == Ticket.id)
        .where(
            TicketEvolution.type == type_evolution,
            _au_fil(ctx, TicketEvolution.cree_le),
            #  Une actualité a sa rubrique (`publications`) : ici, elle
            #  paraîtrait une seconde fois, sous une autre forme (#1091).
            Ticket.categorie != ACTUALITE,
            #  Une affaire ABSORBÉE par une fusion (#1704) est racontée par sa
            #  principale : elle y dirait « Résolu » une seconde fois.
            pas_absorbee(),
            or_(TicketEvolution.auteur_id.is_(None), TicketEvolution.auteur_id.not_in(masques)),
        )
        .order_by(TicketEvolution.cree_le.desc())
    ).all()


def _carte_resolue(ctx: ContexteFlux, evol, tk) -> FluxItem:
    """Carte « ticket résolu », avec la durée de résolution."""
    #  🔴 `00j23h54'`, et non un arrondi décimal d'heures (01/09/2026,
    #  demandé à l'écran). « Résolu en 23.9h » n'a de sens nulle part
    #  ailleurs sur le site et se convertit de tête ; le point décimal
    #  était en prime un point sur un site intégralement en français.
    #  Les unités sont portées : `00:00:30` se lisait trente secondes
    #  alors qu'il voulait dire trente minutes.
    #  Le format vit dans `dates_fr.duree_jhm` — une durée EST un format.
    return FluxItem(
        id=f"tk_{tk.id}",
        type="ticket_resolu",
        date=evol.cree_le,
        cree_le=tk.cree_le,
        titre=tk.titre,
        detail=detail_resolu(tk, ctx.langue),
        icon="✅",
        badges=badges_ticket(tk),
        lien="/tickets",
        meta={
            **_meta_ticket(ctx, tk),
            "statut": "résolu",
            "statut_libelle": libelle_etat("résolu", ctx.langue),
            #  Le nom dit désormais ce que la valeur EST : plus des heures
            #  décimales, mais `00j23h54'`. Aucun écran ne la lisait — le
            #  renommer maintenant évite qu'un futur lecteur croie à un nombre.
            "duree": _duree_resolution(tk, LANGUE_PAR_DEFAUT),
            "cloture_le": tk.ferme_le.isoformat() if tk.ferme_le else None,
            #  Même règle que les trois autres cartes de ticket : une photo
            #  jointe au commentaire de clôture doit se voir.
            **pieces_de_evolution(evol, tk),
            **_derniere_suite(ctx, evol),
        },
    )


def _carte_ouverte(ctx: ContexteFlux, _evol, tk) -> FluxItem:
    """Carte « nouveau ticket » — une affaire récente, sans aucune évolution."""
    return FluxItem(
        id=f"tk_{tk.id}",
        type="ticket_ouvert",
        date=tk.cree_le,
        cree_le=tk.cree_le,
        titre=tk.titre,
        detail=formuler("Nouveau ticket", ctx.langue),
        icon="🎫",
        badges=badges_ticket(tk),
        lien="/tickets",
        meta={
            **_meta_ticket(ctx, tk),
            "statut": tk.statut,
            "statut_libelle": libelle_etat(tk.statut, ctx.langue),
            "photos_urls": parse_photos(tk.photos_urls),
            "fichiers_urls": parse_photos(tk.fichiers_urls),
        },
    )


def collecter(ctx: ContexteFlux) -> list[FluxItem]:
    """Une seule ligne par ticket : la plus récente.

    L'historique complet reste consultable sur la fiche du ticket — le fil n'est
    qu'un résumé « quoi de neuf ».

    🔴 L'entrée retenue se CHOISIT avant que sa carte se construise (#1838). Le
    fil construisait une carte par évolution de la période — propriétaire,
    auteur, extrait du texte — puis n'en gardait qu'une par affaire : 135
    lectures d'utilisateur pour 40 affaires. Chaque candidate est désormais une
    date et une fabrique ; seules les retenues sont fabriquées, et leurs
    personnes sont lues en une requête.
    """
    #  (ticket, date, évolution ou None, ticket, fabrique) — dans l'ordre où
    #  l'ancien code construisait ses cartes : à date égale, la PREMIÈRE vue
    #  l'emporte, comme avant.
    candidates: list[tuple] = []
    vus: set[int] = set()
    masques = auteurs_masques(ctx.session, ctx.user)

    # ── Changements d'état ───────────────────────────────────────────────────
    for evol, tk in _evolutions(ctx, "etat", masques):
        if not ticket_visible(tk, ctx.user):
            continue
        vus.add(tk.id)
        nouveau = evol.nouveau_statut or ""
        if nouveau == "résolu":
            candidates.append((tk.id, evol.cree_le, evol, tk, _carte_resolue))
        elif nouveau in STATUTS_TICKET_ACTIFS:
            fabrique = partial(
                _carte_mise_a_jour,
                ident=f"tk_{tk.id}",
                detail=formuler("Réouvert", ctx.langue)
                if nouveau == "ouvert"
                else formuler("Pris en charge", ctx.langue),
                icon="🔧",
                statut=nouveau,
            )
            candidates.append((tk.id, evol.cree_le, evol, tk, fabrique))

    # ── Réponses du CS et commentaires ───────────────────────────────────────
    for type_evolution, prefixe, detail, icon in _MISES_A_JOUR:
        for evol, tk in _evolutions(ctx, type_evolution, masques):
            if not ticket_visible(tk, ctx.user):
                continue
            #  🔴 UNE CORRECTION N'EST PAS UNE NOUVELLE — même règle que les
            #  événements (01/09/2026). Corriger un ticket écrit « Correction :
            #  Périmètre » dans son Historique, et cela n'a rien à faire dans le
            #  fil de la copropriété. `app/utils/corrections.py`.
            if est_correction(evol):
                continue
            vus.add(tk.id)
            fabrique = partial(
                _carte_mise_a_jour,
                ident=f"{prefixe}_{evol.id}",
                detail=formuler(detail, ctx.langue),
                icon=icon,
                statut=tk.statut,
            )
            candidates.append((tk.id, evol.cree_le, evol, tk, fabrique))

    # ── Tickets récemment créés, sans aucune évolution ───────────────────────
    for tk in ctx.session.exec(
        select(Ticket)
        .where(
            _au_fil(ctx, Ticket.cree_le),
            Ticket.categorie != ACTUALITE,
            pas_absorbee(),
        )
        .order_by(Ticket.cree_le.desc())
    ).all():
        if tk.id in vus or not ticket_visible(tk, ctx.user):
            continue
        candidates.append((tk.id, tk.cree_le, None, tk, _carte_ouverte))

    # Un seul événement par ticket dans le fil : le plus récent.
    retenues: dict[int, tuple] = {}
    for candidate in candidates:
        tid, date = candidate[0], candidate[1]
        if tid not in retenues or date > retenues[tid][1]:
            retenues[tid] = candidate
    #  🔴 Ce qui s'archive se retire du fil (#flux, 31/08/2026) — la règle de la
    #  liste des affaires, la même que la rubrique des actualités. Elle manquait
    #  ici : une affaire archivée par le conseil restait au fil (15/10/2026,
    #  TK-973074). Une affaire résolue y reste, elle, ses trente jours.
    seuil_jours = seuil_archivage_jours(ctx.session)
    retenues = {
        tid: c
        for tid, c in retenues.items()
        if not est_archivable("ticket", c[3], seuil_jours=seuil_jours)
    }
    #  Les personnes que les cartes nomment, lues d'un coup ; la liste les retient
    #  le temps de la fabrication (`recuperer.precharger`).
    _personnes = precharger(
        ctx.session,
        Utilisateur,
        {
            i
            for _, _, evol, tk, _ in retenues.values()
            for i in (tk.auteur_id, tk.saisi_pour_user_id, evol.auteur_id if evol else None)
        },
    )
    cartes = [fabrique(ctx, evol, tk) for _, _, evol, tk, fabrique in retenues.values()]
    _joindre_syntheses(ctx, cartes, {tid: c[3] for tid, c in retenues.items()})
    return cartes


def _joindre_syntheses(ctx: ContexteFlux, cartes: list[FluxItem], tickets: dict) -> None:
    """La synthèse d'une affaire CLOSE, rubrique de sa carte dépliée (maquette A).

    🔴 Elle enrichit la carte, elle ne la date pas (arbitré le 15/10/2026) : la
    validation arrive un ou deux jours après la clôture, et une affaire qui
    remonterait en tête du fil se lirait comme une nouvelle panne. La Suite
    `synthese` n'est donc pas une candidate de `collecter` — seul son texte
    rejoint la carte déjà retenue.

    La règle de lecture est celle de la fiche (`lecture.lisible`) : validée,
    qui lit l'affaire ; brouillon, le conseil seul. Une Suite vide (assistant
    coupé, plafond atteint) n'a rien à dire au fil.
    """
    closes = {tid: tk for tid, tk in tickets.items() if valeur(tk.statut) in STATUTS_TICKET_CLOS}
    syntheses = syntheses_courantes(ctx.session, closes)
    for carte in cartes:
        tid = carte.meta.get("ticket_id") if carte.meta else None
        synthese = syntheses.get(tid)
        if not synthese or not synthese.synthese or not lisible(synthese, closes[tid], ctx.user):
            continue
        carte.meta["synthese"] = {
            "texte": strip_html(synthese.synthese, 400),
            "validee": synthese.statut == VALIDEE,
        }
