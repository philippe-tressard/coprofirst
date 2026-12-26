"""L'export PDF de la fiche d'une personne ou d'un lot (#3780).

Le PDF ne réassemble rien : il rend `FichePersonne` et `FicheLot`, les objets mêmes que
l'écran a reçus (`fiches_assemblage`). Une section vide se dit (« Rien à signaler »…) au
lieu de disparaître : sur un dossier imprimé, l'absence d'une rubrique se lirait comme un
oubli.

- 🔴 Tout texte est ÉCHAPPÉ par `_e` (`fiches_pdf_blocs`, avec les blocs de chaque
  section) : noms, notes d'un bail, commentaire du conseil sur un badge, titres d'affaires
  viennent de personnes.
- Les textes fixes viennent de la section `documents` du catalogue (`formuler_document`),
  dans la langue du compte qui demande l'export ; ce que la copropriété a écrit reste tel.
- Le document porte la mention « Confidentiel » : il réunit des données personnelles, à
  l'usage du seul conseil syndical. Celui qu'une personne tire de SA fiche (`MaFiche`,
  #4026) porte « Document personnel », sans la section « À vérifier ».
- Le thème — palette, page, moteur — vient de `pdf_theme`, jamais d'ici.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.routers.admin.fiches_annuaire import BAIL, FICHIER
from app.routers.admin.fiches_pdf_blocs import (
    Texte,
    _acces,
    _affaires,
    _baux,
    _champs,
    _constats,
    _coordonnees,
    _e,
    _jour,
    _lots,
    _mandats,
    _ventes,
    _participation,
    _personne,
    _table,
)
from app.routers.admin.fiches_schemas import (
    FicheLot,
    FichePersonne,
    FicheSansCompte,
)
from app.routers.admin.fiches_soi_schemas import MaFiche
from app.utils import horloge
from app.utils.dates_fr import date_courte, datetime_longue_paris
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
from app.utils.plan.impression import CSS_PLANS, plans_des_lots
from app.utils.plan.mes_niveaux import NiveauDeMesLots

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
{CSS_PLANS}"""


def _document(
    titre: str,
    sous_titre: str,
    sections: list[tuple[str, str]],
    t: Texte,
    *,
    site_nom: str,
    logo_png: bytes | None,
    langue: str,
    personnel: bool = False,
) -> str:
    edite = t("Édité le {date}", date=date_courte(horloge.aujourd_hui()))
    corps = "".join(f"<h2>{i}. {nom}</h2>{html}" for i, (nom, html) in enumerate(sections, 1))
    mention = (
        t(
            "Document personnel — il réunit les données de votre compte. "
            "Ne le transmettez qu'aux personnes de votre choix."
        )
        if personnel
        else t(
            "Confidentiel — données personnelles réservées au conseil syndical. "
            "Ne pas diffuser ; détruire après usage."
        )
    )
    return document_html(
        _e(titre),
        CSS_FICHE,
        f"{entete_rapport(logo_png, site_nom, edite)}"
        f"<h1>{_e(titre)}</h1>"
        + (f'<p class="sous-titre">{_e(sous_titre)}</p>' if sous_titre else "")
        + f'<p class="confidentiel">{mention}</p>{corps}',
        langue=langue,
    )


def html_fiche_personne(
    f: FichePersonne | MaFiche,
    *,
    site_nom: str,
    logo_png: bytes | None,
    langue: str,
    site_url: str = "",
    niveaux: Sequence[NiveauDeMesLots] | None = None,
) -> str:
    """PURE. Le document HTML de la fiche d'une personne, dans la langue — celle que lit le
    conseil, ou la sienne (`MaFiche`), qui porte les plans de ses lots (`niveaux`)."""
    soi = isinstance(f, MaFiche)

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
            _lots(f.lots, t) + (plans_des_lots(niveaux, f.lots, t) if niveaux is not None else ""),
        ),
        (t("Baux"), _baux(f.baux, t, soi=soi)),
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
        (t("Badges et télécommandes"), _acces(f.acces, t, soi=soi)),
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
    ]
    if isinstance(f, FichePersonne):
        sections.append((t("À vérifier"), _constats(f.a_verifier, t)))
    return _document(
        t("Fiche de {nom}", nom=c.nom_affiche),
        c.statut_libelle,
        sections,
        t,
        site_nom=site_nom,
        logo_png=logo_png,
        langue=langue,
        personnel=soi,
    )


def html_fiche_sans_compte(
    f: FicheSansCompte, *, site_nom: str, logo_png: bytes | None, langue: str
) -> str:
    """PURE. Le document HTML de la fiche d'une personne sans compte, dans la langue."""

    def t(gabarit: str, **valeurs: str) -> str:
        return formuler_document(gabarit, langue, **valeurs)

    connu_par = {BAIL: t("Un bail en cours"), FICHIER: t("Le fichier des lots")}
    sections = [
        (
            t("Identité et contact"),
            _champs(
                [
                    (t("Lien"), _e(", ".join(f.liens_libelles))),
                    (t("Courriel"), "<br>".join(map(_e, f.courriels))),
                    (t("Téléphone"), "<br>".join(map(_e, f.telephones))),
                    (t("Connu par"), "<br>".join(connu_par[s] for s in f.sources)),
                    (
                        t("Compte au même nom"),
                        "<br>".join(_personne(p, t) for p in f.comptes_du_meme_nom),
                    ),
                    (t("À savoir"), _e(f.avertissement)),
                ]
            ),
        ),
        (t("Lots et liens"), _lots(f.lots, t)),
        (t("Baux"), _baux(f.baux, t)),
        (t("Badges et télécommandes"), _acces(f.acces, t)),
        (t("À vérifier"), _constats(f.a_verifier, t)),
    ]
    return _document(
        t("Fiche de {nom}", nom=f.nom_affiche),
        t("sans compte"),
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
                    (t("Bâtiment"), _e(lot.batiment_situation)),
                    (t("Étage"), _e(lot.etage_libelle_complet)),
                    (t("Porte ou place"), _e(lot.numero_usage)),
                    (t("Désignation du règlement"), _e(lot.designation_reglement)),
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
        (t("Ventes"), _ventes(f.ventes, t)),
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
    situation = " · ".join(x for x in (lot.batiment_situation, lot.etage_libelle_complet) if x)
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
