"""Les BLOCS du PDF d'une fiche du conseil (#3780) : les briques — échapper, dater, un
tableau, un lien, des champs — et le rendu de chaque section qui en a besoin (baux, mandats,
badges, dossiers, participation, constats). `fiches_pdf` les assemble en document ; ici,
rien ne sait ce qu'est une page.

Sortis de `fiches_pdf` par notion quand la participation s'y est découpée en sous-sections
(#3840) : le document d'un côté, ses blocs de l'autre.

- 🔴 Tout texte est ÉCHAPPÉ par `_e` : noms, notes d'un bail, commentaire du conseil sur un
  badge, titres d'affaires viennent de personnes.
- Les mêmes blocs rendent la fiche qu'une personne lit d'elle-même (`fiches_soi_schemas`,
  #4026) : les autres n'y ont qu'un nom, et la note d'un badge est celle qui lui est adressée.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date, datetime
from html import escape

from app.routers.admin.fiches_schemas import (
    AccesFiche,
    AffaireFiche,
    BailFiche,
    LotDeLaPersonne,
    MandatFiche,
    Participation,
    PersonneLiee,
)
from app.routers.admin.fiches_soi_schemas import (
    AccesDeMaFiche,
    AffaireDeMaFiche,
    BailDeMaFiche,
    LotDeMaFiche,
    MandatDeMaFiche,
    PersonneNommee,
)
from app.schemas_ventes import VenteFiche
from app.utils import horloge
from app.utils.acces_personne_exterieure import PersonneExterieureOut
from app.utils.constats import Constat
from app.utils.dates_fr import date_courte
from app.utils.liens import lien_ticket

Texte = Callable[..., str]


def _e(valeur) -> str:
    """Tout ce qui s'écrit dans le document passe par ici."""
    return escape("" if valeur is None else str(valeur))


def _jour(d: date | datetime | None) -> str:
    """Le jour qu'il était À PARIS — un instant de la base est en UTC (`horloge.jour_civil`)."""
    return date_courte(horloge.jour_civil(d)) if d else ""


def _table(entetes: Iterable[str], lignes: list[list[str]], vide: str) -> str:
    """Un tableau — cellules DÉJÀ échappées par l'appelant ; `vide` quand il n'y a rien."""
    if not lignes:
        return f'<p class="vide">{vide}</p>'
    tete = "".join(f"<th>{e}</th>" for e in entetes)
    corps = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in ligne) + "</tr>" for ligne in lignes)
    return f"<table><thead><tr>{tete}</tr></thead><tbody>{corps}</tbody></table>"


def _lien(site_url: str, chemin: str, texte: str) -> str:
    """`texte` (DÉJÀ échappé) en lien vers `chemin` sur le site — sans adresse, le texte seul."""
    return f'<a href="{_e(site_url.rstrip("/") + chemin)}">{texte}</a>' if site_url else texte


def _champs(paires: list[tuple[str, str]]) -> str:
    """Libellé / valeur — une ligne sans valeur ne s'écrit pas."""
    lignes = "".join(f"<tr><td>{lib}</td><td>{val}</td></tr>" for lib, val in paires if val)
    return f'<table class="champs"><tbody>{lignes}</tbody></table>'


def _personne(p: PersonneLiee | PersonneNommee, t: Texte) -> str:
    """Un nom, et « sans compte » quand la personne n'en a pas."""
    sans_compte = isinstance(p, PersonneLiee) and p.id is None and p.source
    return _e(p.nom) + (f' <span class="note">({t("sans compte")})</span>' if sans_compte else "")


def _coordonnees(p: PersonneLiee | PersonneExterieureOut | PersonneNommee) -> str:
    if isinstance(p, PersonneNommee):
        return ""
    return "<br>".join(_e(v) for v in (p.courriel, p.telephone) if v)


def _lots(lots: list[LotDeLaPersonne] | list[LotDeMaFiche], t: Texte) -> str:
    """Les lots d'une personne, inscrite ou non."""
    #  La colonne « Copropriétaire » ne paraît que si un lot n'est pas à la personne seule.
    copro = any(lot.coproprietaires for lot in lots)
    return _table(
        [t("Lot"), t("Nature"), t("Situation"), t("Lien"), t("Occupant")]
        + ([t("Copropriétaire")] if copro else []),
        [
            [
                _e(lot.nom_du_lot),
                _e(lot.libelle_type_complet),
                _e(" · ".join(x for x in (lot.batiment_situation, lot.etage_libelle_complet) if x)),
                _e(lot.type_lien_libelle),
                "<br>".join(_personne(p, t) for p in lot.occupants),
            ]
            + (["<br>".join(_personne(p, t) for p in lot.coproprietaires)] if copro else [])
            for lot in lots
        ],
        t("Aucun lot rattaché."),
    )


def _baux(baux: list[BailFiche] | list[BailDeMaFiche], t: Texte, *, soi: bool = False) -> str:
    lignes = []
    for b in baux:
        entree = _jour(b.date_entree) if b.date_entree_connue else "—"
        periode = f"{entree} → {_jour(b.date_sortie_reelle or b.date_sortie_prevue)}"
        objets = ", ".join(f"{o.quantite} × {_e(o.libelle)}" for o in b.objets)
        details = "<br>".join(
            x for x in (_coordonnees(b.locataire), objets, _e(b.notes) if b.notes else "") if x
        )
        lignes.append(
            [
                _e(b.lot_nom),
                _personne(b.locataire, t),
                _personne(b.bailleur, t),
                periode,
                _e(b.statut_libelle),
                details,
            ]
        )
    return _table(
        [
            t("Lot"),
            t("Locataire"),
            t("Bailleur"),
            t("Période"),
            t("État"),
            t("Objets remis, notes") if soi else t("Coordonnées, objets remis, notes"),
        ],
        lignes,
        t("Aucun bail enregistré."),
    )


def _mandats(mandats: list[MandatFiche] | list[MandatDeMaFiche], t: Texte) -> str:
    return _table(
        [t("Lot"), t("Mandataire"), t("Pour"), t("Période"), t("État")],
        [
            [
                _e(m.lot_nom),
                _personne(m.mandataire, t),
                _personne(m.bailleur, t),
                f"{_jour(m.date_debut)} → {_jour(m.date_fin)}",
                t("En cours") if m.actif else t("Terminé"),
            ]
            for m in mandats
        ],
        t("Aucun mandat de gestion."),
    )


def _ventes(ventes: list[VenteFiche], t: Texte) -> str:
    return _table(
        [t("Date de la vente"), t("Lots"), t("Vendeur"), t("Acheteur"), t("À récupérer")],
        [
            [
                _jour(v.date_vente),
                _e(", ".join(v.lots)),
                _e(", ".join(v.vendeurs)),
                _e(", ".join(v.acheteurs)),
                _e(", ".join(v.a_reprendre)),
            ]
            for v in ventes
        ],
        t("Aucune vente enregistrée."),
    )


def _confie_a(a: AccesFiche | AccesDeMaFiche, t: Texte) -> str:
    """La personne extérieure à qui le lot a confié le badge (#3777), sous son porteur."""
    p = a.personne_exterieure
    if p is None:
        return ""
    lignes = [f"{_e(p.fonction)} — {_e(p.nom)}", _coordonnees(p)]
    return f'<br><span class="note">{t("Confié à une personne extérieure")}</span><br>' + (
        "<br>".join(x for x in lignes if x)
    )


def _statut_acces(a: AccesFiche | AccesDeMaFiche, t: Texte) -> str:
    exception = isinstance(a, AccesFiche) and a.exception_cs
    return _e(a.statut_libelle) + (f"<br>{t('Exception CS')}" if exception else "")


def _acces(acces: list[AccesFiche] | list[AccesDeMaFiche], t: Texte, *, soi: bool = False) -> str:
    return _table(
        [
            t("Type"),
            t("Code"),
            t("Lot"),
            t("Porteurs"),
            t("État"),
            t("Accès"),
            t("Note du conseil syndical"),
        ],
        [
            [
                _e(a.type_libelle),
                _e(a.code),
                _e(a.lot_libelle),
                _e(a.porteur_nom) + _confie_a(a, t),
                _statut_acces(a, t),
                _e(a.perimetre_libelle),
                _e(a.note_occupant if soi else a.commentaire),
            ]
            for a in acces
        ],
        t("Aucun badge ni télécommande."),
    )


def _affaires(
    affaires: list[AffaireFiche] | list[AffaireDeMaFiche], t: Texte, site_url: str
) -> str:
    return _table(
        [t("N°"), t("Dossier"), t("État"), t("Ouvert le"), t("Clos le"), t("Auteur")],
        [
            [
                _lien(site_url, lien_ticket(a.id), _e(a.numero)),
                _e(a.titre),
                _e(a.etat_libelle),
                _jour(a.cree_le),
                _jour(a.ferme_le),
                _e(a.auteur.nom),
            ]
            for a in affaires
        ],
        t("Aucun dossier."),
    )


def _participation(p: Participation, t: Texte, site_url: str) -> str:
    """Une sous-section par nature (#3840), toujours les trois et dans l'ordre de l'écran
    (`TableParticipationFiche`) : son intitulé et son compte, puis ses objets ou sa phrase."""
    natures = (
        (t("Sondages votés ({n})", n=str(p.sondages_votes)), t("Aucun sondage voté."), p.sondages),
        (t("Idées proposées ({n})", n=str(p.idees)), t("Aucune idée proposée."), p.liste_idees),
        (
            t("Petites annonces ({n})", n=str(p.annonces)),
            t("Aucune petite annonce."),
            p.liste_annonces,
        ),
    )
    html = ""
    for rang, (intitule, vide, liste) in enumerate(natures):
        html += f"<h3>{intitule}</h3>" + _table(
            [t("Titre"), t("Date")],
            [[_lien(site_url, el.lien, _e(el.titre)), _jour(el.date)] for el in liste],
            vide,
        )
        if rang == 0:
            html += f'<p class="note">{t("Le sens des votes n’est jamais consulté.")}</p>'
    return html


def _constats(constats: list[Constat], t: Texte) -> str:
    if not constats:
        return f'<p class="vide">{t("Rien à vérifier.")}</p>'
    lignes = []
    for c in constats:
        reperes = ", ".join(_e(r) for r in [*c.lots, *c.objets])
        lignes.append(
            f"<li>{_e(c.message)}"
            + (f' <span class="note">({reperes})</span>' if reperes else "")
            + "</li>"
        )
    return f'<ul class="constats">{"".join(lignes)}</ul>'
