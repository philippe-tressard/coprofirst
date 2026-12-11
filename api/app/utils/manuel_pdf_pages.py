"""Les deux pages que le manuel PDF ajoute au manuel servi : la garde et les mentions.

Extraites de `manuel_pdf` (08/10/2026) quand le sous-titre réglé dans
Admin › Présentation › Connexion et pied de page est entré dans la garde : le module passait les 500 lignes. Elles
ne lisent rien — ni base, ni réseau — et se composent à partir de ce qu'on leur
passe ; `manuel_pdf.identite_du_manuel` dit d'où cela vient.

Leurs textes sont dans la langue du manuel composé (#3339) : la section `documents` du
catalogue (`utils/messages_api.json`), par `formuler`, le français tel qu'il était.
"""

from __future__ import annotations

from datetime import date
from html import escape

from app.utils.dates_fr import date_longue
from app.utils.langue import LANGUE_PAR_DEFAUT
from app.utils.messages_api import formuler
from app.utils.pdf_theme import FONT_SERIF, logo_html, qr_data_uri
from app.utils.plateforme import APPLI_IOS, LICENCE_NOM, LICENCE_SPDX, NOM_PLATEFORME
from app.utils.sous_titre_connexion import affiche


def _bloc_appli_mobile(langue: str) -> str:
    """L'application mobile, sur la garde : iPhone à gauche, Android (à venir) à droite.

    Le feuillet s'imprime : l'adresse de l'App Store s'y lit aussi en QR code, et
    elle vient de `plateforme.APPLI_IOS` — la même que celle du manuel en ligne.
    """
    qr = qr_data_uri(APPLI_IOS)
    image = f'<img src="{qr}" alt="">' if qr else ""
    return f"""<div class="garde-appli">
    <div class="garde-appli-col">
      {image}
      <p><strong>iPhone</strong><br>{formuler("Télécharger sur l'App Store", langue, "documents")}<br>{escape(APPLI_IOS)}</p>
    </div>
    <div class="garde-appli-col garde-appli-avenir">
      <p><strong>Android</strong><br>{formuler("Version à venir", langue, "documents")}</p>
    </div>
  </div>"""


def garde(
    site_nom: str,
    site_url: str,
    edite_le: date,
    logo_png: bytes | None,
    sous_titre: str,
    langue: str = LANGUE_PAR_DEFAUT,
) -> str:
    #  Le défaut du produit dans la langue du manuel ; un sous-titre réécrit reste dans la
    #  sienne, et le dit (#3354).
    sous_titre, sa_langue = affiche(sous_titre, langue)
    ligne_sous_titre = escape(sous_titre)
    if sa_langue != langue:
        ligne_sous_titre = f'<span lang="{sa_langue}">{ligne_sous_titre}</span>'
    qr = qr_data_uri(site_url)
    bloc_qr = (
        f'<div class="garde-qr"><img src="{qr}" alt="">'
        f"<p>{formuler('Ouvrez le site en photographiant ce code', langue, 'documents')}<br>"
        f"<strong>{escape(site_url)}</strong></p></div>"
        if qr
        else f'<div class="garde-qr"><p><strong>{escape(site_url)}</strong></p></div>'
    )
    return f"""
<section class="garde">
  <div class="garde-logo"><div class="garde-medaillon">{logo_html(logo_png, 64, sombre=True)}</div></div>
  <p class="garde-surtitre">{escape(site_nom)}</p>
  <h1 class="garde-titre">{formuler("Manuel<br>utilisateur", langue, "documents")}</h1>
  <p class="garde-sous">{f"{ligne_sous_titre}<br>" if sous_titre else ""}
     {formuler("Trouver vite ce dont vous avez besoin.", langue, "documents")}</p>
  <div class="garde-filet"></div>
  {bloc_qr}
  {_bloc_appli_mobile(langue)}
  <p class="garde-pied">{formuler("Édition du {date}", langue, "documents", date=date_longue(edite_le, langue))}</p>
</section>
"""


def mentions(site_nom: str, site_url: str, edite_le: date, langue: str = LANGUE_PAR_DEFAUT) -> str:
    """Les mentions du feuillet — ce qu'un document imprimé doit porter.

    ⚠️ La LICENCE y figure (04/09/2026, à la demande). Le corps du manuel la
    mentionne déjà, mais un feuillet imprimé se lit par sa fin quand on cherche
    « qui a fait ça, et sous quelles conditions » : c'est là qu'on regarde, pas
    au milieu d'une section « À quoi sert ce site ? ».
    """
    editeur = formuler(
        "Le conseil syndical de la copropriété. Mentions légales complètes et politique de "
        "confidentialité sur {adresse}/mentions-legales.",
        langue,
        "documents",
        adresse=escape(site_url),
    )
    diffusion = formuler(
        "Document public : il décrit les écrans, sans aucune donnée de la copropriété. "
        "Le site lui-même est réservé aux personnes inscrites.",
        langue,
        "documents",
    )
    licence = formuler(
        "Ce site est servi par {plateforme}, un logiciel libre distribué sous la {licence} "
        "(<strong>{spdx}</strong>) : chacun peut l'utiliser, le modifier et le redistribuer, "
        "y compris à titre commercial, à condition de publier ses modifications sous la même "
        "licence. Le présent document et les contenus publiés dans l'application restent la "
        "propriété de leurs auteurs.",
        langue,
        "documents",
        plateforme=NOM_PLATEFORME,
        licence=LICENCE_NOM,
        spdx=LICENCE_SPDX,
    )
    hebergement = formuler(
        "Cette instance est <strong>auto-hébergée</strong> : les données restent sur une "
        "machine de la copropriété, elles ne sont ni vendues ni confiées à un prestataire.",
        langue,
        "documents",
    )
    return f"""
<section class="mentions">
  <h2>{formuler("À propos de ce document", langue, "documents")}</h2>
  <dl>
    <dt>{formuler("Document", langue, "documents")}</dt>
    <dd>{formuler("Manuel utilisateur de {site}.", langue, "documents", site=escape(site_nom))}</dd>
    <dt>{formuler("Édité le", langue, "documents")}</dt><dd>{date_longue(edite_le, langue)}</dd>
    <dt>{formuler("Éditeur", langue, "documents")}</dt>
    <dd>{editeur}</dd>
    <dt>{formuler("Diffusion", langue, "documents")}</dt>
    <dd>{diffusion}</dd>
    <dt>{formuler("Licence", langue, "documents")}</dt>
    <dd>{licence}</dd>
    <dt>{formuler("Hébergement", langue, "documents")}</dt>
    <dd>{hebergement}</dd>
  </dl>
</section>
"""


def css_des_pages_ajoutees() -> str:
    """Le style des pages que le PDF ajoute au manuel : garde, sommaire, mentions.

    Il vit à côté de leur balisage (sorti de `manuel_pdf_css` le 23/10/2026, qui
    passait les 500 lignes) : une classe renommée ici se renomme dans la même vue.
    """
    return f"""
/* ── Page de garde ────────────────────────────────────────────────────── */
.garde {{
  page: garde;
  page-break-after: always;
  height: 297mm;
  position: relative;
  background: var(--navy);
  color: #fff;
  text-align: center;
}}
/*  Le bandeau doré : la seule ligne de couleur chaude de la charte, employée
    ici comme sur les affiches de hall — un rappel, pas une décoration. */
.garde::after {{
  content: "";
  position: absolute; left: 0; right: 0; bottom: 0;
  height: 14mm;
  background: var(--gold);
}}
/*  Un liseré doré en haut répond à celui du pied : la page est tenue par ses
    deux bords, pas posée sur un fond. */
.garde::before {{
  content: "";
  position: absolute; left: 0; right: 0; top: 0;
  height: 4mm;
  background: var(--gold);
}}
.garde-logo {{ padding-top: 34mm; }}
/*  Médaillon : le logo est blanc sur bleu, il se perdrait sans un fond clair. */
.garde-medaillon {{
  width: 30mm; height: 30mm;
  margin: 0 auto;
  border-radius: 50%;
  background: rgba(255, 255, 255, .08);
  border: 1px solid rgba(255, 255, 255, .18);
  display: flex;
  align-items: center;
  justify-content: center;
}}
.garde-surtitre {{
  font-size: 9.5pt;
  letter-spacing: .22em;
  text-transform: uppercase;
  color: var(--gold);
  margin-top: 10mm;
}}
.garde-titre {{
  font-family: {FONT_SERIF};
  font-size: 34pt;
  line-height: 1.1;
  margin: 4mm 22mm 0;
  letter-spacing: .01em;
}}
.garde-sous {{
  font-size: 12pt;
  color: #C7D2E0;
  margin: 6mm 28mm 0;
  line-height: 1.6;
}}
.garde-filet {{
  width: 26mm; height: 2px;
  background: var(--gold);
  margin: 10mm auto;
}}
.garde-qr {{ margin-top: 12mm; }}
.garde-qr img {{
  width: 34mm; height: 34mm;
  background: #fff;
  padding: 3mm;
  border-radius: 3mm;
}}
.garde-qr p {{
  font-size: 9.5pt;
  color: #C7D2E0;
  margin-top: 4mm;
}}
.garde-qr strong {{ color: #fff; }}
/*  L'application mobile : deux colonnes, iPhone (QR et adresse) à gauche, Android
    (à venir, atténué) à droite — posées au-dessus de la date d'édition. */
.garde-appli {{
  position: absolute;
  left: 22mm; right: 22mm; bottom: 34mm;
  display: flex;
  gap: 8mm;
  text-align: left;
}}
.garde-appli-col {{
  flex: 1;
  display: flex;
  align-items: center;
  gap: 4mm;
  padding: 3mm 4mm;
  border: 1px solid rgba(255, 255, 255, .18);
  border-radius: 3mm;
  font-size: 8pt;
  color: #C7D2E0;
  line-height: 1.45;
  overflow-wrap: anywhere;
}}
.garde-appli-col img {{
  width: 20mm; height: 20mm;
  flex: none;
  background: #fff;
  padding: 1.5mm;
  border-radius: 2mm;
}}
.garde-appli-col strong {{ color: #fff; font-size: 10pt; }}
.garde-appli-avenir {{ opacity: .6; border-style: dashed; }}
.garde-pied {{
  position: absolute;
  left: 0; right: 0; bottom: 20mm;
  font-size: 9pt;
  color: #A8B6C8;
}}

/* ── Sommaire ─────────────────────────────────────────────────────────── */
.sommaire {{ page-break-after: always; }}
.sommaire h2 {{ margin-bottom: 6mm; }}
.sommaire ol {{ list-style: none; padding: 0; counter-reset: som; }}
.sommaire li {{ padding: 1.2mm 0; }}
.sommaire a {{
  display: block;
  color: var(--ink);
  text-decoration: none;
}}
/*  🔴 Le numéro de page est RÉSOLU À LA MISE EN PAGE (`target-counter`), jamais
    écrit : on ne sait pas encore combien de pages fera le document, et un
    numéro saisi serait faux dès la première phrase ajoutée au manuel. */
.sommaire a::after {{
  content: target-counter(attr(href), page);
  float: right;
  color: var(--gold);
  font-weight: 700;
}}
/*  Les points de conduite : c'est ce qui rend une ligne de sommaire lisible
    quand le titre est court et le numéro loin. */
.sommaire a::before {{
  content: "";
  float: right;
  width: 0;
}}
.sommaire .som-n2 {{
  counter-increment: som;
  border-bottom: 1px solid var(--border);
  margin-top: 3mm;
}}
.sommaire .som-n2 a {{
  font-family: {FONT_SERIF};
  font-size: 12pt;
  color: var(--navy);
}}
.sommaire .som-n2 a::before {{
  content: counter(som) ". ";
  float: none;
  color: var(--gold);
  font-weight: 700;
}}
/*  Les quinze écrans sont des sous-entrées : décalées, plus discrètes, mais
    présentes — c'est par elles qu'on cherche « Accès & badges ». */
.sommaire .som-n3 {{
  padding: .8mm 0 .8mm 7mm;
  font-size: 9.5pt;
  border-bottom: 1px dotted var(--border);
}}
.sommaire .som-n3 a {{ color: var(--muted); }}

/* ── Mentions ─────────────────────────────────────────────────────────── */
.mentions {{
  page-break-before: always;
  border-top: 3px solid var(--gold);
  padding-top: 6mm;
  font-size: 9pt;
  color: var(--muted);
}}
.mentions h2 {{ font-size: 13pt; }}
.mentions dt {{ font-weight: 700; color: var(--ink); margin-top: 3mm; }}
.mentions dd {{ margin: 0 0 1mm; }}
.mentions .avert {{
  margin-top: 6mm;
  padding: 3mm 4mm;
  background: var(--bg);
  border-left: 3px solid var(--gold);
}}
"""
