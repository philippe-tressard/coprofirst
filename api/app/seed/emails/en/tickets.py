"""Version anglaise des modèles de `seed/emails/tickets.py` (#3298).

Le circuit des affaires, du signalement à la relance du syndic, et les transmissions d'une
affaire ou d'un lien. Mêmes codes, mêmes variables Jinja, même mise en forme : seul le texte
lisible change. Les termes de copropriété suivent le glossaire (`utils/glossaire`).
"""

from app.seed.emails.fragments import (
    BLEU,
    BORD,
    CREME,
    GRIS,
    MARGE_BOUTON_SELON_COMMENTAIRE,
    MARGE_SELON_COMMENTAIRE,
    PIED_OUVRE,
    SEPARATEUR,
    TEXTE,
    bonjour,
    bouton,
    cadre_commentaire,
    contenu_riche,
    encart,
    historique_discret,
    historique_sobre,
    historique_titre,
    signature_cs,
    titre,
)

#  Les briques sans texte du fichier français se réemploient telles quelles : les recopier
#  ferait deux versions d'un même rendu à tenir d'accord.
from app.seed.emails.tickets import (
    _FIL_MESSAGES,
    _FIL_MESSAGES_EXTERNE,
    _TITRE_TICKET,
    ROUGE,
    _bouton_ticket,
    _tableau_historique,
)


def _bouton_affaire(libelle: str = "View the case", **kw) -> str:
    """Le lien vers l'affaire — libellé anglais par défaut, pour que le français ne fuie pas."""
    return _bouton_ticket(libelle, **kw)


def _meta_ticket(suffixe: str = "") -> str:
    return (
        f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">Case #{{{{ ticket.numero }}}}'
        "{% if ticket.categorie %} · {{ ticket.categorie }}{% endif %}"
        f"{suffixe}</p>"
    )


_AFFAIRES_LIEES = (
    "{% if affaires_liees %}"
    f'<h3 style="margin:12px 0 8px;font-size:15px;color:{BLEU}">Linked cases</h3>'
    "{% for a in affaires_liees %}"
    + encart(
        f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">Case #{{{{ a.numero }}}} · opened on {{{{ a.date_creation }}}}</p>'
        f'<p style="margin:0 0 8px;font-weight:700;font-size:15px;color:{BLEU}">{{{{ a.titre }}}}</p>'
        + _tableau_historique("a.historique", marge="0"),
        marge="0 0 12px",
    )
    + "{% endfor %}{% endif %}"
)


def _modele_ticket_transmis(
    objet: str, titre_creation: str, phrase_creation: str, phrase_commentaire: str
) -> tuple[str, str]:
    return (
        objet,
        titre("{% if is_commentaire %}💬 New comment{% else %}" + titre_creation + "{% endif %}")
        + '<p style="margin:0 0 16px">'
        + "{% if is_commentaire %}"
        + phrase_commentaire
        + "{% else %}"
        + phrase_creation
        + "{% endif %}"
        + "</p>"
        + "{% if is_commentaire %}"
        + cadre_commentaire(perimetre="commentaire_perimetre", langue="en")
        + historique_discret("en")
        + "{% endif %}"
        + encart(
            _meta_ticket(
                "{% if ticket.perimetre %} · 🔹 {{ ticket.perimetre }}{% endif %}"
                "{% if is_commentaire %} — Submitted on {{ date_creation }}{% endif %}"
            )
            + _TITRE_TICKET
            + "{% if ticket.description %}"
            + contenu_riche("ticket.description")
            + "{% endif %}"
            + f'{{% if not is_commentaire %}}<p style="margin:8px 0 0;font-size:14px;color:{GRIS}">Submitted by {{{{ auteur.affiche }}}}</p>{{% endif %}}',
            marge=MARGE_SELON_COMMENTAIRE,
        )
        + _FIL_MESSAGES
        + "{% if not is_commentaire and historique and historique|length > 1 %}"
        + historique_titre("en")
        + _tableau_historique("historique")
        + "{% endif %}"
        + _AFFAIRES_LIEES
        + _bouton_affaire(marge=MARGE_BOUTON_SELON_COMMENTAIRE),
    )


#: code → (objet, corps HTML), en anglais.
MODELES: dict[str, tuple[str, str]] = {
    "ticket_bug_admin": (
        "Bug reported via Cases — {{ ticket.titre }} — {{ residence.nom }}",
        titre("⚠ Bug reported", couleur=ROUGE)
        + '<p style="margin:0 0 12px">A case of type <strong style="color:#c0392b">Bug</strong> has been submitted by <strong>{{ auteur.affiche }}</strong>{% if auteur.email %} (<a href="mailto:{{ auteur.email }}" style="color:#1E3A5F">{{ auteur.email }}</a>){% endif %}.</p>'
        + encart(
            f'<p style="margin:0 0 4px;font-weight:700;font-size:16px;color:{TEXTE}">{{{{ ticket.titre }}}}</p>'
            f'<p style="margin:0;font-size:14px;color:{GRIS}">{{{{ ticket.description }}}}</p>',
            fond="#FDF0F0",
            filet=ROUGE,
        )
        + _bouton_affaire("Handle the bug", fond=ROUGE),
    ),
    "ticket_syndic": _modele_ticket_transmis(
        "{% if is_commentaire %}{{ prefixe_copro }}💬 Comment — Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}{% else %}{{ prefixe_copro }}Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}{% endif %}",
        "📋 Case forwarded by the co-owners' council",
        "A case has been forwarded for your attention by the co-owners' council of <strong>{{ residence.nom }}</strong>{% if reference_copro %} — ref. {{ reference_copro }}{% endif %}.",
        "A new comment has been added to case <strong>#{{ ticket.numero }} — {{ ticket.titre }}</strong> by {{ auteur.affiche }}{% if reference_copro %} — ref. {{ reference_copro }}{% endif %}.",
    ),
    "ticket_copie_auteur": _modele_ticket_transmis(
        "{% if is_commentaire %}💬 Comment — Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}{% else %}Copy of your case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}{% endif %}",
        "📋 Copy of your case",
        "Here is a copy of case <strong>#{{ ticket.numero }} — {{ ticket.titre }}</strong>, which concerns you, submitted on the <strong>{{ residence.nom }}</strong> website.",
        "A new comment has been added to case <strong>#{{ ticket.numero }} — {{ ticket.titre }}</strong>, which concerns you, by {{ auteur.affiche }}.",
    ),
    #  « Bonjour … » était écrit à la main dans le français : `bonjour("en")` rend le même HTML.
    "ticket_statut_change": (
        "Case #{{ ticket.numero }} updated — {{ ticket.titre }} — {{ residence.nom }}",
        titre("Update on your case")
        + bonjour("en")
        + '<p style="margin:0 0 16px">The status of your case has been updated:</p>'
        + encart(
            f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">Case #{{{{ ticket.numero }}}}</p>'
            + _TITRE_TICKET
            + '<p style="margin:0"><span style="display:inline-block;background:#3D6B4F;color:#fff;padding:4px 12px;border-radius:4px;font-size:13px;font-weight:600">{{ ticket.statut }}</span></p>'
        ),
    ),
    "ticket_nouveau_cs": (
        "🎫 Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}",
        titre("🎫 New case")
        + '<p style="margin:0 0 16px">A case has just been submitted by <strong>{{ auteur.affiche }}</strong>.</p>'
        + encart(
            _meta_ticket(
                "{% if ticket.perimetre %} · 🔹 {{ ticket.perimetre }}{% endif %}"
                '{% if urgent %} · <strong style="color:#c0392b">URGENT</strong>{% endif %}'
            )
            + _TITRE_TICKET
            + "{% if ticket.description %}"
            + contenu_riche("ticket.description")
            + "{% endif %}",
            style_cellule="{% if urgent %};border-left:4px solid #c0392b{% endif %}",
        )
        + _bouton_affaire(),
    ),
    "ticket_nouveau_message": (
        "New message — Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}",
        titre("💬 New message on your case")
        + '<p style="margin:0 0 16px">A new message has been added to case <strong>#{{ ticket.numero }} — {{ ticket.titre }}</strong> by {{ auteur_action.affiche }}:</p>'
        + encart(f'<p style="margin:0;font-size:14px;color:{TEXTE}">{{{{ message.contenu }}}}</p>')
        + _bouton_affaire(),
    ),
    "relance_syndic": (
        "{{ prefixe_copro }}Follow-up on case(s) with no progress for {{ anciennete }}",
        titre("🔔 Follow-up on case(s) with no progress for {{ anciennete }}")
        + '<p style="margin:0 0 20px">{{ interlocuteurs }},</p>'
        + '<p style="margin:0 0 16px">The co-owners\' council of the co-owned building <strong>{{ residence.nom }}</strong> '
        "would like to follow up with you on the cases below, forwarded to the managing agent "
        "and still <strong>without progress after {{ anciennete }}</strong>.</p>"
        '<p style="margin:0 0 16px">We appreciate the workload involved in managing a '
        "portfolio of co-owned buildings. It is precisely to spare you repeated "
        "requests that we have gathered all the pending files here. Their age, "
        "however, is beginning to cause a dissatisfaction "
        "that we would rather defuse together.</p>"
        '<p style="margin:0 0 20px">A brief progress update, however short, on each '
        "of them would allow us to reassure the residents.</p>"
        + "{% for item in tickets %}"
        #  Le `<tr><td …>` en deux balises du français est gardé à l'identique.
        + f'<table role="presentation" style="width:100%;margin:0 0 24px;border:1px solid {BORD};border-radius:8px;overflow:hidden">'
        f'<tr><td style="background:{CREME};padding:16px">'
        f'<p style="margin:0 0 8px;font-weight:700;font-size:15px;color:{BLEU}">'
        "{{ item.numero }} — {{ item.titre }}"
        "{% if item.relance_count > 0 %}"
        ' <span style="background:#DC2626;color:#fff;font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;margin-left:8px">'
        "Follow-up no. {{ item.relance_count + 1 }}</span>"
        "{% else %}"
        ' <span style="background:#F59E0B;color:#fff;font-size:11px;font-weight:700;padding:2px 8px;border-radius:99px;margin-left:8px">'
        "1st follow-up</span>"
        "{% endif %}"
        "</p>"
        '<p style="margin:0 0 6px;font-size:12px;color:#4B5563">'
        "Category: {{ item.categorie | capitalize }} · Priority: {{ item.priorite | capitalize }}"
        "{% if item.perimetre %} · Scope: {{ item.perimetre }}{% endif %}"
        "</p>"
        "{% if item.resume %}"
        '<p style="margin:0 0 10px;font-size:13px;font-weight:600;color:#374151">Progress summary:</p>'
        '<div style="font-size:13px;color:#1A1A2E;white-space:pre-line">{{ item.resume | e }}</div>'
        "{% else %}"
        '<p style="margin:0 0 10px;font-size:13px;font-weight:600;color:#374151">Description:</p>'
        '<div style="font-size:13px;color:#1A1A2E;white-space:pre-line">{{ item.description }}</div>'
        "{% endif %}"
        '<p style="margin:12px 0 6px;font-size:13px;font-weight:600;color:#374151">History:</p>'
        '<ul style="margin:0;padding-left:1.2em;font-size:12px;color:#374151">'
        "{% for h in item.historique %}"
        '<li style="margin-bottom:3px">{{ h.date }} — {{ h.label }}</li>'
        "{% endfor %}"
        "</ul>"
        "</td></tr></table>"
        "{% endfor %}"
        '<p style="margin:24px 0 0">Thank you for keeping us informed of the action taken '
        "on these files.</p>" + '<p style="margin:8px 0 0">Kind regards,<br>'
        "<strong>The co-owners' council</strong></p>",
    ),
    "ticket_externe": (
        "{% if is_commentaire %}{{ prefixe_copro }}Follow-up — Case #{{ ticket.numero }} — {{ ticket.titre }}{% else %}{{ prefixe_copro }}Case #{{ ticket.numero }} — {{ ticket.titre }}{% endif %}",
        titre(
            "{% if is_commentaire %}💬 New comment{% else %}🔧 Case{% endif %}: {{ ticket.titre }}"
        )
        + "{% if is_commentaire %}"
        + cadre_commentaire(voir_pj=True, langue="en")
        + historique_sobre("en")
        + "{% endif %}"
        + encart(
            _meta_ticket(" — {{ date_creation }}")
            + _TITRE_TICKET
            + contenu_riche("ticket.description"),
            marge=MARGE_SELON_COMMENTAIRE,
        )
        + _FIL_MESSAGES_EXTERNE
        + SEPARATEUR
        + PIED_OUVRE
        + signature_cs("en"),
    ),
    "ticket_partage": (
        "{{ auteur_action.affiche }} is sending you case #{{ ticket.numero }} — {{ ticket.titre }}",
        titre("🔗 A case has been sent to you")
        + '<p style="margin:0 0 16px">{{ auteur_action.affiche }} is sending you case '
        "<strong>#{{ ticket.numero }} — {{ ticket.titre }}</strong> from the "
        "{{ residence.nom }} residence.</p>"
        + f'<p style="margin:0 0 20px;font-size:13px;color:{GRIS}">The link will ask you to '
        "sign in: you will only see the case if your account is allowed to read it.</p>"
        + _bouton_affaire(),
    ),
    "lien_partage": (
        "{{ auteur_action.affiche }} is sending you {{ objet.quoi }} — {{ residence.nom }}",
        titre("🔗 A link has been sent to you")
        + '<p style="margin:0 0 16px">{{ auteur_action.affiche }} is sending you '
        "{{ objet.quoi }} from the {{ residence.nom }} residence.</p>"
        + f'<p style="margin:0 0 20px;font-size:13px;color:{GRIS}">The link will ask you to '
        "sign in: you will only see the page if your account is allowed to read it.</p>"
        + bouton("{{ app.url }}{{ objet.lien }}", "Open"),
    ),
    "synthese_a_valider": (
        "Summary to approve — Case #{{ ticket.numero }} — {{ ticket.titre }} — {{ residence.nom }}",
        titre("🧾 Summary to approve")
        + '<p style="margin:0 0 16px">The case below is {{ issue }}. '
        "{% if synthese.vide %}The assistant could not draft its summary: it needs to be "
        "written from the “Case summary” section.{% else %}Its summary was "
        "drafted by the assistant: review it, edit it or regenerate it, then approve it "
        "so that co-owners can read it and it is added to the maintenance log."
        "{% endif %}</p>"
        + encart(
            f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">Case #{{{{ ticket.numero }}}}</p>'
            + _TITRE_TICKET
        )
        + _bouton_affaire("Review the summary"),
    ),
}
