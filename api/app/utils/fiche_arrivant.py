"""Génération dynamique de la fiche d'accueil (fiche arrivant) en HTML.

Gros caractères depuis #2776 : la mise en page et ses tailles sont dans
`fiche_arrivant_css.py` ; ici, la structure du document et ses données.
"""

from __future__ import annotations

import re
from collections import defaultdict
from html import escape
from typing import NamedTuple, Optional

from app.seed.consignes_arrivant import ACCUEIL_GABARIT
from app.utils.consignes_arrivant import texte_en_html
from app.utils.dates_fr import date_longue
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler_document, texte
from app.utils.fiche_arrivant_consignes import TITRE_CONSIGNES, consignes_html
from app.models.core import RoleUtilisateur
from app.utils.roles_libelles import libelle_role
from app.utils.langue import langue_admise
from app.utils import fiche_arrivant_noms as noms
from app.utils.fiche_arrivant_css import (
    CSS,
    CSS_PDF,
    ECART_CARTES_PX,
    ECART_SYNDIC_PX,
    PHOTO_ECART_PX,
    PHOTO_PX,
    QR_PX,
    Place,
    place_lineaire,
)
from app.utils.liens import adresse_lisible
from app.utils.palettes import recolorer
from app.utils.pdf_theme import (
    icone_svg,
    image_data_uri as _photo_data_uri,
    logo_html,
    police_lisible_css,
    qr_data_uri as _qr_data_uri,
)
from app.utils.perimetres import perimetre_du_batiment, perimetre_label_un
from app.utils.etages import etage_label


# ── Icônes ───────────────────────────────────────────────────────────────────
#
#  Le globe et le logo WhatsApp étaient dessinés ICI, en dur — le second étant
#  précisément celui qu'on avait consolidé côté site le 08/08/2026 parce qu'il
#  existait en six exemplaires et deux tracés. La consolidation s'était arrêtée à
#  la frontière front/api. Les deux viennent maintenant du catalogue commun, et
#  le tracé WhatsApp qui subsistait ici (il différait de celui du site de deux
#  caractères) a disparu avec eux.
#
#  Appel à l'usage et non à l'import : si le catalogue était momentanément
#  illisible, une constante de module figerait le repli (chaîne vide) pour toute
#  la vie du process — même raisonnement que le cache de `utils/perimetres.py`,
#  qui refuse de mémoriser un arbre vide.


# ── CSS ── la feuille de style vit dans `fiche_arrivant_css.py` (plafond de 500 l.)


# ── Consignes ── elles vivent en base, éditables par le CS (#1727) : le texte
#    arrive ÉCHAPPÉ et rendu par `utils/consignes_arrivant`, jamais écrit ici.

# ── Builders ─────────────────────────────────────────────────────────────────


class _Carte(NamedTuple):
    """Une personne à nommer : la place de son nom se décide UNE fois, photo déduite,
    et sert à la mesure comme au rendu (#3151)."""

    membre: dict
    place: Place  #: la largeur laissée au texte du nom, selon celle de la page
    photo_html: str = ""


def _carte(m: dict, place: Place) -> _Carte:
    """La carte d'une personne, conseil ou syndic : sa photo devant son nom quand elle en
    a une, comme l'Annuaire la montre (#3379), et la place du nom réduite d'autant.

    La fiche ne montrait que celle du gestionnaire du site. Sans photo, rien : les
    pastilles d'initiales sont parties avec #2776, elles ne disaient rien que le nom ne
    dise."""
    uri = _photo_data_uri(m.get("photo_url"))
    if not uri:
        return _Carte(m, place)
    photo = f'<img class="membre-photo" src="{uri}" alt="">'
    return _Carte(m, place.moins(PHOTO_PX + PHOTO_ECART_PX), photo)


def _texte_du_nom(m: dict) -> str:
    return noms.nom_complet(m.get("genre", ""), m.get("prenom", ""), m.get("nom", ""))


def _taille_des_noms(*rangees: list[_Carte]) -> tuple[float, str]:
    """UNE taille pour tous les noms du document, conseil et syndic (#3151) : la plus
    grande où chacun tient dans sa place, photo comprise (`fiche_arrivant_noms`) — sur
    la feuille A4, puis en CSS à la largeur où le navigateur imprime."""
    places = [(_texte_du_nom(c.membre), c.place) for r in rangees for c in r]
    taille = noms.taille_commune([(texte, place.nominale) for texte, place in places])
    return taille, noms.taille_selon_la_page(places, taille)


def _nom(carte: _Carte, taille: float) -> str:
    """Le nom d'une personne, en entier, sur UNE ligne s'il tient. Échappé ici."""
    m = carte.membre
    pose = noms.poser(
        m.get("genre", ""), m.get("prenom", ""), m.get("nom", ""), taille, carte.place.nominale
    )
    classe = "membre-nom" if pose.tient else "membre-nom long"
    return f'<div class="{classe}">{carte.photo_html}{escape(pose.texte)}</div>'


def _vignette(texte: str) -> str:
    return f'<div class="vignette-ligne"><span class="vignette">{escape(texte)}</span></div>'


def _cartes_du_conseil(membres: list[dict]) -> tuple[int, list[_Carte]]:
    """(colonnes, cartes) du conseil : quatre colonnes au plus, au-delà les bâtiments
    passent à la ligne."""
    colonnes = min(len({m.get("batiment_id") for m in membres}), 4)
    place = place_lineaire(colonnes, ecart=ECART_CARTES_PX)
    return colonnes, [_carte(m, place) for m in membres]


def _build_cs_membre(carte: _Carte, taille: float, langue: str) -> str:
    """Un membre du conseil, en trois lignes : nom, étage, puis son rôle en vignette."""
    m = carte.membre
    is_president = m.get("est_president", False)
    is_gestionnaire = m.get("est_gestionnaire_site", False)

    role = (
        formuler_document("Gestionnaire du site", langue)
        if is_gestionnaire
        else (formuler_document("Président", langue) if is_president else "")
    )

    #  🔴 `is not None`, jamais un test de vérité : `0` est le rez-de-chaussée,
    #  et il était faux en Python. Un conseiller du RDC n'avait donc AUCUN
    #  étage sur cette fiche — pas un étage faux, un étage absent.
    etage = m.get("etage")
    etage_html = (
        f'<div class="membre-detail">{escape(etage_label(etage, suffixe=True, langue=langue))}</div>'
        if etage is not None
        else ""
    )
    return (
        '<div class="membre">'
        + _nom(carte, taille)
        + etage_html
        + (_vignette(role) if role else "")
        + "</div>"
    )


#: Un bâtiment nommé selon la convention du produit (« Bâtiment 3 », « Bât. 3 ») : la fiche
#: anglaise le dit « Block 3 » (terme `batiment` du glossaire, #3358). Un nom libre, saisi
#: par la copropriété, reste tel quel.
_BATIMENT_NUMEROTE = re.compile(r"(?:Bâtiment|Bât\.)\s*(\d+)")


def libelle_du_batiment(libelle: str, langue: str) -> str:
    """Le libellé d'un bâtiment sur la fiche : traduit s'il suit la convention, sinon tel quel."""
    numero = _BATIMENT_NUMEROTE.fullmatch(libelle.strip())
    if numero is None or langue == LANGUE_PAR_DEFAUT:
        return libelle
    return formuler_document("Bâtiment {numero}", langue, numero=numero.group(1))


def _batiment_entete(
    batiment_id: Optional[int], membres: list, langue: str
) -> tuple[tuple, str, list]:
    """Clé de tri, en-tête HTML et membres d'un bâtiment.

    L'en-tête vient de l'**arbre des périmètres**, jamais d'un `f"Bât. {n}"`
    écrit ici : une copropriété qui renomme un bâtiment depuis `/admin/patrimoine`
    doit le voir renommé sur le document imprimé, et c'est précisément ce qui ne
    marchait pas — ce document ne passant par aucun écran, la divergence y était
    invisible. Le seed nomme d'ailleurs les nœuds « Bât. {id} » quand la fiche
    écrivait « Bât. {numero} » : les deux ne disaient déjà pas la même chose.

    L'ordre est celui de l'administration (`Noeud.ordre`), pas l'ordre
    alphabétique d'un libellé : « Bât. 10 » se rangeait avant « Bât. 2 ».

    Trois replis, du plus au moins renseigné, aucun qui puisse lever :
    l'arbre connaît le bâtiment → son libellé et son icône ; l'arbre est vide ou
    ne le connaît pas → `perimetre_label_un` rend la convention `bat:{id}` sans
    qu'on la réécrive ici ; aucun identifiant → le nom transmis, ou « ? ».
    """
    noeud = perimetre_du_batiment(batiment_id)
    if noeud is not None:
        libelle, icone, rang = noeud.libelle, noeud.icone, (0, noeud.ordre, noeud.code)
    elif batiment_id is not None:
        libelle, icone, rang = (
            perimetre_label_un(f"bat:{batiment_id}", langue),
            None,
            (1, batiment_id, ""),
        )
    else:
        #  Aucun bâtiment rattaché : le membre reste affiché, sous un en-tête
        #  neutre et en dernier. Le faire disparaître serait pire — mais l'en-tête
        #  doit rester lisible : ce document est imprimé et remis à un arrivant,
        #  qui n'a aucun moyen d'interpréter un « ? » ni un « Bât. ? » (ce que
        #  produisait la version précédente).
        libelle, icone, rang = formuler_document("Bâtiment non précisé", langue), None, (2, 0, "")

    #  Icône hors du texte échappé : c'est du balisage produit par le catalogue,
    #  pas une donnée. Le libellé, lui, vient de la base — donc échappé.
    libelle = libelle_du_batiment(libelle, langue)
    return rang, f"{icone_svg(icone, taille=11)}{escape(libelle)}", membres


def _build_cs_section(
    cs_data: dict, colonnes: int, cartes: list[_Carte], taille: float, langue: str
) -> str:
    """Section Conseil Syndical groupée par bâtiment, un bâtiment par colonne."""
    if not cartes:
        return ""

    ag_annee = cs_data.get("ag_annee")
    ag_date = cs_data.get("ag_date", "")

    #  Groupé par identifiant de bâtiment, et non par son nom : le nom vient de
    #  l'arbre des périmètres, qui est seul à savoir comment l'administration a
    #  choisi de l'appeler. Grouper sur un libellé reviendrait à fusionner deux
    #  bâtiments qu'une copropriété aurait nommés pareil.
    by_bat: dict[Optional[int], list[_Carte]] = defaultdict(list)
    for c in cartes:
        by_bat[c.membre.get("batiment_id")].append(c)

    vote = ""
    if ag_annee:
        vote = formuler_document("Voté en AG {annee}", langue, annee=str(ag_annee))
        if ag_date:
            from datetime import date as dt_date

            try:
                vote += f" — {date_longue(dt_date.fromisoformat(ag_date), langue)}"
            except (ValueError, TypeError):
                vote += f" — {ag_date}"

    html = '<section class="annuaire-section">\n'
    titre = libelle_role(RoleUtilisateur.conseil_syndical, langue)
    html += f'  <div class="sec-titre"><h3>📇 {titre}</h3><span class="muted">{escape(vote)}</span></div>\n'
    html += f'  <div class="bats" style="grid-template-columns: repeat({colonnes}, 1fr)">\n'
    for _, entete, bat_membres in sorted(
        (_batiment_entete(bid, ms, langue) for bid, ms in by_bat.items()),
        key=lambda t: t[0],
    ):
        html += '    <div class="bat">\n'
        html += f'      <div class="bat-label">{entete}</div>\n'
        html += '      <div class="bat-corps">\n'
        for c in bat_membres:
            html += f"        {_build_cs_membre(c, taille, langue)}\n"
        html += "      </div>\n    </div>\n"
    html += "  </div>\n</section>\n"
    return html


def _cartes_du_syndic(syndic_data: dict, langue: str) -> tuple[int, str, list[_Carte]]:
    """(colonnes, QR de l'extranet, cartes) du syndic : trois contacts par ligne au
    plus, comme avant #2776 ; le QR prend sa place à droite de la rangée."""
    site_web = syndic_data.get("site_web")
    membres = syndic_data.get("membres", [])
    qr_src = _qr_data_uri(site_web) if site_web else ""
    qr_html = (
        f'<img class="qr-code" src="{qr_src}" alt="{formuler_document("QR Extranet", langue)}">'
        if qr_src
        else ""
    )
    colonnes = max(1, min(len(membres), 3))
    place = place_lineaire(
        colonnes, ecart=ECART_SYNDIC_PX, reserve=QR_PX + ECART_SYNDIC_PX if qr_html else 0.0
    )
    return colonnes, qr_html, [_carte(m, place) for m in membres]


def _build_syndic_section(
    syndic_data: dict,
    colonnes: int,
    qr_html: str,
    cartes: list[_Carte],
    taille: float,
    langue: str,
) -> str:
    """Section Syndic : son identité, ses contacts côte à côte, le QR de son extranet."""
    #  Le nom vient de `nom_du_syndic` en amont (#535) : il n'est plus lu
    #  dans `SyndicInfo`, qui pouvait diverger du contrat désigné.
    nom = syndic_data.get("nom_syndic", "")
    adresse = syndic_data.get("adresse", "")

    contacts = ""
    for c in cartes:
        m = c.membre
        #  La fonction dans le bandeau ; l'interlocuteur principal le dit en
        #  vignette, sous son nom (#3144) — l'étoile qui le marquait est partie.
        fonction = m.get("fonction") or formuler_document(
            "Gestionnaire" if m.get("est_principal") else "Contact", langue
        )
        lignes = []
        if m.get("email"):
            lignes.append(f"✉ {escape(m['email'])}")
        for tel in (m.get("telephone") or "").split(","):
            if tel.strip():
                lignes.append(f"☎ {escape(tel.strip())}")
        contacts += (
            '<div class="bat">'
            f'<div class="bat-label">{escape(fonction)}</div>'
            '<div class="bat-corps">'
            + _nom(c, taille)
            + (
                _vignette(formuler_document("Interlocuteur principal", langue))
                if m.get("est_principal")
                else ""
            )
            + (f'<div class="membre-detail">{"<br>".join(lignes)}</div>' if lignes else "")
            + "</div></div>"
        )

    #  Le cabinet et son adresse montent dans le titre : les contacts gardent
    #  toute la largeur, et leurs noms une ligne.
    nom_html = f'<span class="syndic-titre-nom">{escape(nom)}</span>' if nom else ""
    adresse_html = (
        f'<span class="syndic-titre-adresse">📍 {escape(adresse)}</span>' if adresse else ""
    )
    return (
        f'<section>\n  <div class="sec-titre"><h3>🏛 {formuler_document("Syndic", langue)}</h3>'
        f"{nom_html}{adresse_html}</div>\n"
        '  <div class="syndic">'
        '<div class="syndic-contacts" style="grid-template-columns: '
        f'repeat({colonnes}, 1fr)">{contacts}</div>'
        f"{qr_html}</div>\n</section>\n"
    )


def _civilites(membres: list[dict], langue: str) -> list[dict]:
    """La civilité dans la langue de la fiche (« Mme » → « Ms », l'usage britannique neutre,
    Philippe le 11/12/2026, #3358) ; le reste tel quel."""
    if langue == LANGUE_PAR_DEFAUT:
        return membres
    return [{**m, "genre": texte(m.get("genre") or "", langue)} for m in membres]


# ── Public API ───────────────────────────────────────────────────────────────


def generer_fiche_arrivant(
    *,
    cs_data: dict,
    syndic_data: dict,
    site_nom: str,
    site_url: str,
    logo_png: bytes | None,
    whatsapp_url: str | None = None,
    consignes: list[tuple[str, str]],
    accueil: str | None = None,
    annee: int = 2026,
    palette: str | None = None,
    langue: str = LANGUE_PAR_DEFAUT,
    langue_consignes: str | None = None,
    pour_pdf: bool = False,
) -> str:
    """Génère le HTML complet de la fiche arrivant à partir des données annuaire.

    Composée aux couleurs de la charte, puis recolorée à la `palette` de la
    copropriété (#2780), comme l'annonce de hall : là où le document se termine,
    jamais chez un appelant.

    `site_nom` et `site_url` sont ceux de la CONFIGURATION, sans défaut (#1725) :
    le paramètre valait `"5hostachy.fr"` par défaut et le seul appelant ne le
    passait pas — la fiche imprimait donc l'adresse de cette résidence quelle que
    soit la configuration, et le nom « Résidence 5 Hostachy » était écrit en dur.

    `langue` est choisie à l'impression (#3338) : l'habillage s'y écrit. Les consignes et
    l'accueil arrivent déjà dans la langue que `utils/consignes_anglais` sert, qui la dit
    (`langue_consignes`) — le français tant que le conseil n'a pas validé leur anglais.

    `pour_pdf` ajoute la mise en page du rendu PDF du serveur (`CSS_PDF`, qui dit
    pourquoi) : la fiche servie en PDF tient sur une feuille A4.
    """
    #  La liste fermée, à l'entrée du document : `lang` et le catalogue ne lisent que
    #  ses constantes, jamais la valeur reçue de la requête (#3338).
    langue = langue_admise(langue)
    langue_consignes = langue_admise(langue_consignes or langue)
    site_qr = _qr_data_uri(site_url)
    adresse = adresse_lisible(site_url)
    nom = escape(site_nom)
    #  La phrase d'accueil est du TEXTE saisi par le CS : échappée ici, comme les consignes.
    accueil_html = texte_en_html(accueil or ACCUEIL_GABARIT, "", adresse, langue_consignes)
    attribut_accueil = "" if langue_consignes == langue else f' lang="{langue_consignes}"'
    wa_qr = _qr_data_uri(whatsapp_url) if whatsapp_url else ""
    globe_svg = icone_svg("globe")
    colonnes_cs, conseil = _cartes_du_conseil(_civilites(cs_data.get("membres", []), langue))
    syndic_data = {**syndic_data, "membres": _civilites(syndic_data.get("membres", []), langue)}
    colonnes_sy, qr_syndic, syndic = _cartes_du_syndic(syndic_data, langue)
    taille, taille_page = _taille_des_noms(conseil, syndic)
    wa_svg = icone_svg("whatsapp")

    wa_qr_html = (
        f'<img class="qr-code" src="{wa_qr}" alt="QR WhatsApp">' if whatsapp_url and wa_qr else ""
    )
    wa_cta = (
        '<div class="cta whatsapp">\n'
        '  <div class="cta-texte">\n'
        f'    <div class="cta-label">{formuler_document("WhatsApp de la Copro", langue)}</div>\n'
        f'    <div class="cta-titre">{wa_svg}{formuler_document("Infos en temps réel", langue)}</div>\n'
        f'    <div class="cta-aide">{formuler_document("Demandez le lien au CS de votre bâtiment.", langue)}</div>\n'
        "  </div>\n"
        f"  {wa_qr_html}\n"
        "</div>\n"
    )

    html = f"""\
<!DOCTYPE html>
<html lang="{langue}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{formuler_document("Bienvenue — {nom}", langue, nom=nom)}</title>
<style>
{police_lisible_css()}{CSS}
</style>
{noms.feuille_des_navigateurs(taille_page)}
{f"<style>{CSS_PDF}</style>" if pour_pdf else ""}
</head>
<body>
<div class="page">
  <div class="header">
    {logo_html(logo_png, size=48, sombre=True)}
    <div class="header-text">
      <div class="header-title">{formuler_document("Bienvenue dans votre résidence !", langue)}</div>
      <div class="header-sub">{formuler_document(TITRE_CONSIGNES, langue)}</div>
    </div>
    <div class="header-site">{escape(adresse)}</div>
  </div>
  <div class="content" style="--taille-nom: {taille:g}px">
    <div class="intro">
      <div>
        <h2>{formuler_document("Bonjour et bienvenue&nbsp;!", langue)}</h2>
        <p class="accueil"{attribut_accueil}>{accueil_html}</p>
      </div>
      <div class="cta">
        <div class="cta-texte">
          <div class="cta-label">{formuler_document("Votre espace en ligne", langue)}</div>
          <div class="cta-titre">{globe_svg}{escape(adresse)}</div>
          <div class="cta-aide">{formuler_document("Inscription → Validation par le CS → C'est prêt !", langue)}</div>
        </div>
        <img class="qr-code" src="{site_qr}" alt="QR {escape(adresse)}">
      </div>
      {wa_cta}
    </div>
    {_build_cs_section(cs_data, colonnes_cs, conseil, taille, langue)}
    {_build_syndic_section(syndic_data, colonnes_sy, qr_syndic, syndic, taille, langue)}
    {consignes_html(adresse, consignes, langue, langue_consignes)}
  </div>
  <div class="footer">
    <span>© {annee} • {nom} • <strong>{escape(adresse)}</strong></span>
    <span>{formuler_document("Bienvenue chez vous", langue)}</span>
  </div>
</div>
</body>
</html>"""
    return recolorer(html, palette)


def fiche_en_pdf(html: str) -> bytes:
    """La fiche composée par `generer_fiche_arrivant(..., pour_pdf=True)` — déjà recolorée
    à la palette de la copropriété — rendue en PDF A4. Ici, à côté de `recolorer`, et non
    chez le routeur : 🔒 `test_palettes.test_tout_pdf_passe_par_la_palette_ou_se_declare`."""
    from app.utils.pdf_theme import html_to_pdf  # import différé : lib lourde

    return html_to_pdf(html)
