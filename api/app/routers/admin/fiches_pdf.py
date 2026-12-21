"""L'export PDF de la fiche d'une personne ou d'un lot (#3780).

Le PDF ne réassemble rien : il rend `FichePersonne` et `FicheLot`, les objets mêmes que
l'écran a reçus (`fiches_assemblage`). Une section vide se dit (« Rien à signaler »…) au
lieu de disparaître : sur un dossier imprimé, l'absence d'une rubrique se lirait comme un
oubli.

- 🔴 Tout texte est ÉCHAPPÉ par `_e` : noms, notes d'un bail, commentaire du conseil sur un
  badge, titres d'affaires viennent de personnes.
- Les textes fixes viennent de la section `documents` du catalogue (`formuler_document`),
  dans la langue du compte qui demande l'export ; ce que la copropriété a écrit reste tel.
- Le document porte la mention « Confidentiel » : il réunit des données personnelles, à
  l'usage du seul conseil syndical.
- Le thème — palette, page, moteur — vient de `pdf_theme`, jamais d'ici.
"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from typing import Callable, Iterable, Optional

from app.routers.admin.fiches_schemas import (
    AccesFiche,
    AffaireFiche,
    BailFiche,
    FicheLot,
    FichePersonne,
    MandatFiche,
    Participation,
    PersonneLiee,
)
from app.utils import horloge
from app.utils.constats import Constat
from app.utils.dates_fr import date_courte, datetime_longue_paris
from app.utils.liens import lien_ticket
from app.utils.messages_api import formuler_document
from app.utils.palettes import recolorer
from app.utils.pdf_theme import (
    CSS_CORPS_RAPPORT,
    CSS_ENTETE_RAPPORT,
    PALETTE_CSS,
    document_html,
    entete_rapport,
    html_to_pdf,
    regle_page,
)

CSS_FICHE = f"""
{PALETTE_CSS}
{regle_page()}
{CSS_CORPS_RAPPORT}{CSS_ENTETE_RAPPORT}.confidentiel {{ border: 1px solid #c0392b; color: #c0392b; border-radius: 4pt;
  padding: 3pt 8pt; font-size: 8pt; margin-bottom: 10pt; }}
.sous-titre {{ color: var(--muted); margin: -4pt 0 10pt; }}
h2 {{ color: var(--navy); font-size: 11pt; margin: 12pt 0 4pt; border-bottom: 1px solid var(--border);
  padding-bottom: 2pt; break-after: avoid; }}
h3 {{ font-size: 9.5pt; margin: 8pt 0 3pt; break-after: avoid; }}
table {{ width: 100%; border-collapse: collapse; }}
th {{ text-align: left; font-size: 7.5pt; text-transform: uppercase; letter-spacing: .05em;
  color: var(--muted); border-bottom: 1.5pt solid var(--border); padding: 3pt 4pt; }}
td {{ border-bottom: 1px solid var(--border); padding: 4pt; vertical-align: top; }}
tr {{ break-inside: avoid; }}
table.champs td:first-child {{ color: var(--muted); width: 32%; }}
.note {{ color: var(--muted); font-size: 8.5pt; break-before: avoid; }}
.vide {{ color: var(--muted); font-style: italic; margin: 2pt 0; }}
ul.constats {{ margin: 2pt 0; padding-left: 14pt; }}
ul.constats li {{ margin-bottom: 3pt; }}
"""

Texte = Callable[..., str]


def _e(valeur) -> str:
    """Tout ce qui s'écrit dans le document passe par ici."""
    return escape("" if valeur is None else str(valeur))


def _jour(d: Optional[date | datetime]) -> str:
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


def _personne(p: PersonneLiee, t: Texte) -> str:
    """Un nom, et « sans compte » quand la personne n'en a pas."""
    suffixe = (
        f' <span class="note">({t("sans compte")})</span>' if p.id is None and p.source else ""
    )
    return _e(p.nom) + suffixe


def _coordonnees(p: PersonneLiee) -> str:
    return "<br>".join(_e(v) for v in (p.courriel, p.telephone) if v)


def _baux(baux: list[BailFiche], t: Texte) -> str:
    lignes = []
    for b in baux:
        periode = f"{_jour(b.date_entree)} → {_jour(b.date_sortie_reelle or b.date_sortie_prevue)}"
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
            t("Coordonnées, objets remis, notes"),
        ],
        lignes,
        t("Aucun bail enregistré."),
    )


def _mandats(mandats: list[MandatFiche], t: Texte) -> str:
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


def _confie_a(a: AccesFiche, t: Texte) -> str:
    """La personne extérieure à qui le lot a confié le badge (#3777), sous son porteur."""
    p = a.personne_exterieure
    if p is None:
        return ""
    lignes = [f"{_e(p.fonction)} — {_e(p.nom)}", _e(p.telephone), _e(p.courriel)]
    return f'<br><span class="note">{t("Confié à une personne extérieure")}</span><br>' + (
        "<br>".join(x for x in lignes if x)
    )


def _acces(acces: list[AccesFiche], t: Texte) -> str:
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
                _e(a.statut_libelle) + (f"<br>{t('Exception CS')}" if a.exception_cs else ""),
                _e(a.perimetre_libelle),
                _e(a.commentaire),
            ]
            for a in acces
        ],
        t("Aucun badge ni télécommande."),
    )


def _affaires(affaires: list[AffaireFiche], t: Texte, site_url: str) -> str:
    return _table(
        [t("N°"), t("Dossier"), t("État"), t("Ouvert le"), t("Clos le"), t("Auteur")],
        [
            [
                _lien(site_url, lien_ticket(a.id), _e(a.numero)),
                _e(a.titre),
                _e(a.etat_libelle),
                _jour(a.cree_le),
                _jour(a.ferme_le),
                _e(a.auteur_nom),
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


def _document(
    titre: str,
    sous_titre: str,
    sections: list[tuple[str, str]],
    t: Texte,
    *,
    site_nom: str,
    logo_png: bytes | None,
    langue: str,
) -> str:
    edite = t("Édité le {date}", date=date_courte(horloge.aujourd_hui()))
    corps = "".join(f"<h2>{i}. {nom}</h2>{html}" for i, (nom, html) in enumerate(sections, 1))
    confidentiel = t(
        "Confidentiel — données personnelles réservées au conseil syndical. "
        "Ne pas diffuser ; détruire après usage."
    )
    return document_html(
        _e(titre),
        CSS_FICHE,
        f"{entete_rapport(logo_png, site_nom, edite)}"
        f"<h1>{_e(titre)}</h1>"
        + (f'<p class="sous-titre">{_e(sous_titre)}</p>' if sous_titre else "")
        + f'<p class="confidentiel">{confidentiel}</p>{corps}',
        langue=langue,
    )


def html_fiche_personne(
    f: FichePersonne, *, site_nom: str, logo_png: bytes | None, langue: str, site_url: str = ""
) -> str:
    """PURE. Le document HTML de la fiche d'une personne, dans la langue."""

    def t(gabarit: str, **valeurs: str) -> str:
        return formuler_document(gabarit, langue, **valeurs)

    c, p = f.compte, f.participation
    oui, non = t("Oui"), t("Non")
    exclusion = {
        "definitif": t("Exclusion définitive"),
        "probatoire": t("Suspension jusqu'au {date}", date=_jour(c.communaute_exclu_jusqu_au)),
    }.get(c.communaute_exclusion or "", "")
    en_attente = [
        f"{cmd.quantite} × {_e(cmd.type_libelle)} — {_e(cmd.lot_nom)} ({_jour(cmd.cree_le)})"
        for cmd in f.commandes
    ]
    sections = [
        (
            t("Identité et contact"),
            _champs(
                [
                    (t("Profil"), _e(c.statut_libelle)),
                    (t("Rôles"), _e(", ".join(c.roles_libelles))),
                    (t("Courriel"), _e(c.email)),
                    (t("Téléphone"), _e(c.telephone)),
                    (t("Société"), _e(" — ".join(x for x in (c.societe, c.fonction) if x))),
                    (
                        t("Habite"),
                        _e(" · ".join(x for x in (c.batiment_nom, c.etage_libelle) if x)),
                    ),
                    (t("Propriétaire déclaré"), _e(c.nom_proprietaire)),
                ]
            ),
        ),
        (
            t("Lots et liens"),
            _table(
                [t("Lot"), t("Nature"), t("Situation"), t("Lien"), t("Occupant")],
                [
                    [
                        _e(lot.nom_du_lot),
                        _e(lot.libelle_type_complet),
                        _e(
                            " · ".join(
                                x for x in (lot.batiment_nom, lot.etage_libelle_complet) if x
                            )
                        ),
                        _e(lot.type_lien_libelle),
                        _personne(lot.occupant, t) if lot.occupant else "",
                    ]
                    for lot in f.lots
                ],
                t("Aucun lot rattaché."),
            ),
        ),
        (t("Baux"), _baux(f.baux, t)),
        (
            t("Mandats et délégations"),
            _mandats(f.mandats, t)
            + _table(
                [t("Personne aidée"), t("Aidant"), t("Période"), t("État")],
                [
                    [
                        _e(d.mandant_nom),
                        _e(d.aidant_nom),
                        f"{_jour(d.date_debut)} → {_jour(d.date_fin)}",
                        _e(d.statut_libelle),
                    ]
                    for d in f.delegations
                ],
                t("Aucune délégation."),
            ),
        ),
        (t("Badges et télécommandes"), _acces(f.acces, t)),
        (t("Dossiers"), _affaires(f.affaires, t, site_url)),
        (
            t("Participation"),
            _champs([(t("Communauté"), exclusion or t("Accès ouvert"))])
            + _participation(p, t, site_url),
        ),
        (
            t("Compte"),
            _champs(
                [
                    (t("Créé le"), _jour(c.cree_le)),
                    (
                        t("Dernière connexion"),
                        datetime_longue_paris(c.derniere_connexion, langue)
                        if c.derniere_connexion
                        else t("Jamais"),
                    ),
                    (t("Compte actif"), oui if c.actif else non),
                    (t("Adresse vérifiée"), oui if c.email_verifie else non),
                    (t("Compte fermé le"), _jour(c.compte_ferme_le)),
                    (t("Commandes en attente"), "<br>".join(en_attente)),
                    (
                        t("Changement de profil"),
                        t("Une demande attend le conseil syndical")
                        if f.demande_profil_en_attente
                        else "",
                    ),
                ]
            ),
        ),
        (t("À vérifier"), _constats(f.a_verifier, t)),
    ]
    return _document(
        t("Fiche de {nom}", nom=c.nom_affiche),
        c.statut_libelle,
        sections,
        t,
        site_nom=site_nom,
        logo_png=logo_png,
        langue=langue,
    )


def html_fiche_lot(
    f: FicheLot, *, site_nom: str, logo_png: bytes | None, langue: str, site_url: str = ""
) -> str:
    """PURE. Le document HTML de la fiche d'un lot, dans la langue."""

    def t(gabarit: str, **valeurs: str) -> str:
        return formuler_document(gabarit, langue, **valeurs)

    lot = f.lot
    tantiemes = "<br>".join(
        f"{_e(q.libelle)} : {q.numerateur} / {q.denominateur}" for q in (lot.quotes_parts or [])
    )
    sections = [
        (
            t("Le bien"),
            _champs(
                [
                    (t("Nature"), _e(lot.libelle_type_complet)),
                    (t("Bâtiment"), _e(lot.batiment_nom)),
                    (t("Étage"), _e(lot.etage_libelle_complet)),
                    (t("Porte ou place"), _e(lot.numero_usage)),
                    (
                        t("Superficie"),
                        t("{surface} m²", surface=f"{lot.superficie:g}".replace(".", ","))
                        if lot.superficie
                        else "",
                    ),
                    (t("Desservi par"), _e(lot.circulation.libelle if lot.circulation else "")),
                    (t("Tantièmes"), tantiemes),
                    (t("En bref"), _e(lot.explication)),
                ]
            ),
        ),
        (
            t("Personnes liées"),
            _table(
                [t("Personne"), t("Lien"), t("Coordonnées"), t("Autres lots")],
                [
                    [
                        _personne(p, t),
                        _e(p.lien_libelle),
                        _coordonnees(p),
                        _e(", ".join(p.autres_lots)),
                    ]
                    for p in f.personnes
                ],
                t("Personne n'est rattaché à ce lot."),
            ),
        ),
        (t("Baux"), _baux(f.baux, t)),
        (t("Mandats de gestion"), _mandats(f.mandats, t)),
        (t("Badges et télécommandes"), _acces(f.acces, t)),
        (t("Dossiers"), _affaires(f.affaires, t, site_url)),
        (
            t("Documents"),
            _table(
                [t("Document"), t("Publié le")],
                [[_e(d.titre), _jour(d.publie_le)] for d in f.documents],
                t("Aucun document rattaché."),
            ),
        ),
        (t("À vérifier"), _constats(f.a_verifier, t)),
    ]
    situation = " · ".join(x for x in (lot.batiment_nom, lot.etage_libelle_complet) if x)
    return _document(
        t("Fiche du lot — {nom}", nom=lot.nom_du_lot),
        situation,
        sections,
        t,
        site_nom=site_nom,
        logo_png=logo_png,
        langue=langue,
    )


def generer_pdf(html: str, palette: str | None = None) -> bytes:
    """Le document aux couleurs de la copropriété (`palette`, #2819)."""
    return html_to_pdf(recolorer(html, palette))
