"""Version anglaise des modèles de `seed/emails/vie_collective.py` (#3298).

La vie collective, ce qui est publié et partagé : publications, calendrier, documents,
boîte à idées, annonces de hall et comptes rendus des points CS / Syndic. Mêmes codes, mêmes
variables Jinja, même mise en forme : seul le texte lisible change. Les termes de copropriété
suivent le glossaire (`utils/glossaire`).
"""

from app.seed.emails.fragments import (
    BLEU,
    CREME,
    GRIS,
    MARGE_BOUTON_SELON_COMMENTAIRE,
    MARGE_SELON_COMMENTAIRE,
    OR,
    PIED_OUVRE,
    SEPARATEUR,
    TEXTE,
    bouton,
    cadre_commentaire,
    contenu_riche,
    encart,
    historique_discret,
    historique_sobre,
    signature_cs,
    titre,
)

#  Les briques sans texte se reprennent du français : les recopier en ferait deux.
from app.seed.emails.vie_collective import _ENCART_EVENEMENT, _FIL_EVOLUTIONS

_BOUTON_CALENDRIER = bouton("{{ app.url }}/calendrier", "View the calendar")


def _encart_publication(*, initiale_conditionnelle: bool) -> str:
    initiale = f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">Original post — {{{{ date_publication }}}}</p>'
    if initiale_conditionnelle:
        return encart(
            "{% if is_commentaire %}"
            + initiale
            + "{% endif %}"
            + '<p style="margin:0 0 {% if is_commentaire %}8{% else %}12{% endif %}px;'
            f'font-weight:700;font-size:16px;color:{BLEU}">{{{{ publication.titre }}}}</p>'
            + contenu_riche("publication.contenu"),
            marge=MARGE_SELON_COMMENTAIRE,
        )
    return encart(
        initiale
        + f'<p style="margin:0 0 8px;font-weight:700;font-size:16px;color:{BLEU}">{{{{ publication.titre }}}}</p>'
        + contenu_riche("publication.contenu"),
        marge=MARGE_SELON_COMMENTAIRE,
    )


def _publication_transmise(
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
        + cadre_commentaire(langue="en")
        + historique_discret("en")
        + "{% endif %}"
        + _encart_publication(initiale_conditionnelle=True)
        + _FIL_EVOLUTIONS
        + bouton(
            "{{ app.url }}{{ publication.lien }}",
            "View the post",
            marge=MARGE_BOUTON_SELON_COMMENTAIRE,
        ),
    )


#: code → (objet, corps HTML), en anglais.
MODELES: dict[str, tuple[str, str]] = {
    "publication_syndic": _publication_transmise(
        "{% if is_commentaire %}{{ prefixe_copro }}💬 Comment on “{{ publication.titre }}”{% else %}{{ prefixe_copro }}New post — {{ publication.titre }}{% endif %} — {{ residence.nom }}",
        "📢 Post from the co-owners’ council",
        "A post has been sent for your attention by the co-owners’ council of <strong>{{ residence.nom }}</strong>{% if reference_copro %} — ref. {{ reference_copro }}{% endif %}.",
        "A new comment has been added to the post <strong>{{ publication.titre }}</strong> by {{ auteur.affiche }}{% if reference_copro %} — ref. {{ reference_copro }}{% endif %}.",
    ),
    "publication_copie_auteur": _publication_transmise(
        "{% if is_commentaire %}💬 Comment on “{{ publication.titre }}”{% else %}Copy of your post — {{ publication.titre }}{% endif %} — {{ residence.nom }}",
        "📢 Copy of your post",
        "Here is a copy of the post <strong>{{ publication.titre }}</strong> that concerns you, published on the <strong>{{ residence.nom }}</strong> website.",
        "A new comment has been added to the post <strong>{{ publication.titre }}</strong> that concerns you, by {{ auteur.affiche }}.",
    ),
    "publication_externe": (
        "{% if is_commentaire %}{{ prefixe_copro }}Follow-up: {{ publication.titre }}{% else %}{{ prefixe_copro }}{{ publication.titre }} — {{ residence.nom }}{% endif %}",
        titre(
            "{% if is_commentaire %}💬 New comment{% else %}📢 Post{% endif %}: {{ publication.titre }}"
        )
        + "{% if is_commentaire %}"
        + cadre_commentaire(voir_pj=True, langue="en")
        + historique_sobre("en")
        + "{% endif %}"
        + _encart_publication(initiale_conditionnelle=False)
        + _FIL_EVOLUTIONS
        + SEPARATEUR
        + PIED_OUVRE
        + signature_cs("en"),
    ),
    "calendrier_evenement_cree": (
        "New event: {{ evenement.titre }} — {{ residence.nom }}",
        titre("📅 New event") + _ENCART_EVENEMENT + _BOUTON_CALENDRIER,
    ),
    "calendrier_evenement_suivi": (
        "Update: {{ evenement.titre }} — {{ residence.nom }}",
        titre("🔄 Event update")
        + _ENCART_EVENEMENT
        + '{% if suivi.etat %}<p style="margin:0 0 12px"><strong>Status:</strong> {{ suivi.etat }}</p>{% endif %}'
        '{% if suivi.commentaire %}<div style="margin:0 0 20px">{{ suivi.commentaire|safe }}</div>{% endif %}'
        + f'{{% if fichiers %}}<p style="margin:0 0 16px;font-size:13px;color:{GRIS}">📎 Attachments below.</p>{{% endif %}}'
        + _BOUTON_CALENDRIER,
    ),
    "document_publie": (
        "New document available — {{ residence.nom }}",
        titre("📄 New document")
        + '<p style="margin:0 0 16px">A new document has been published in your residence’s space:</p>'
        + encart(
            f'<p style="margin:0;font-weight:700;font-size:16px;color:{BLEU}">{{{{ document.titre }}}}</p>'
            "{% if document.description %}"
            f'<p style="margin:8px 0 0;font-size:14px;color:{GRIS}">{{{{ document.description }}}}</p>'
            "{% endif %}"
        )
        + "{% if document.lien %}"
        + bouton("{{ app.url }}{{ document.lien }}", "View the document", fond="#3D6B4F")
        + "{% endif %}",
    ),
    "reponse_communaute": (
        "💬 New reply on {{ reponse.rubrique_label }} — {{ residence.nom }}",
        titre("💬 New reply")
        + '<p style="margin:0 0 16px">{{ reponse.auteur }} replied to {{ reponse.rubrique_label }} <strong>“{{ reponse.sujet }}”</strong>:</p>'
        + encart(f'<p style="margin:0;font-size:14px;color:{TEXTE}">{{{{ reponse.extrait }}}}</p>')
        + bouton("{{ reponse.lien }}", "View and reply"),
    ),
    "idee_statut": (
        "💡 The idea “{{ idee.titre }}” is {{ idee.statut_label }} — {{ residence.nom }}",
        titre("💡 An idea you supported is moving forward")
        + '<p style="margin:0 0 16px">Good news: the idea <strong>“{{ idee.titre }}”</strong>, which you supported, is now <strong>{{ idee.statut_label }}</strong>.</p>'
        + bouton("{{ idee.lien }}", "View the ideas box"),
    ),
    #  « Annonce à afficher dans le hall » : le glossaire dit « lobby notice ».
    "annonce_hall": (
        "📄 Lobby notice — {{ annonce.titre }} — {{ residence.nom }}",
        titre("📄 Notice to display in the lobby")
        + '<p style="margin:0 0 16px">{{ auteur.affiche }} has prepared a notice for <strong>{{ annonce.perimetre }}</strong>. '
        "The PDF is attached, ready to print in <strong>{{ annonce.format }}</strong> format and display.</p>"
        + encart(
            f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">{{{{ annonce.perimetre }}}} · {{{{ annonce.format }}}} format · {{{{ annonce.date }}}}</p>'
            f'<p style="margin:0 0 8px;font-weight:700;font-size:17px;color:{BLEU}">{{{{ annonce.titre }}}}</p>'
            f'{{% if annonce.apercu %}}<p style="margin:0;font-size:14px;color:{GRIS}">{{{{ annonce.apercu }}}}</p>{{% endif %}}',
            fond=CREME,
            filet=OR,
        )
        + f'<p style="margin:0 0 20px;font-size:13px;color:{GRIS}">📎 Attachment: <strong>{{{{ annonce.fichier }}}}</strong> '
        "— print in colour, without scaling (100%).</p>"
        + "{% if annonce.lien %}"
        + bouton("{{ app.url }}{{ annonce.lien }}", "View the original news item")
        + "{% endif %}",
    ),
    #  « Point CS / Syndic » : council / managing agent meeting ; « valider » : approve.
    "point_conseil_validation": (
        "{{ prefixe_copro }}Minutes of the council / managing agent meeting of {{ point.date }} — for approval",
        titre("📝 Minutes for approval")
        + '<p style="margin:0 0 16px">Here are the minutes of the meeting between the co-owners’ council '
        "and the managing agent that you attended. Please read them through, then approve them — or "
        "send a comment if something needs correcting.</p>"
        + encart(
            f'<p style="margin:0 0 4px;font-size:13px;color:{GRIS}">{{{{ point.date }}}} · {{{{ point.lieu }}}}</p>'
            f'<p style="margin:0;font-size:14px;color:{TEXTE}">Present: {{{{ point.presents }}}}</p>'
        )
        + "{% for a in affaires %}"
        + f'<p style="margin:0 0 4px;font-weight:700;color:{BLEU}">{{{{ a.numero }}}} · {{{{ a.titre }}}}{{{{ a.marque | default('
        ") }}}}</p>"
        + f'<p style="margin:0 0 14px;color:{TEXTE}">{{{{ a.texte }}}}</p>'
        + "{% endfor %}"
        + "{% if non_traitees %}"
        + f'<p style="margin:0 0 20px;font-size:13px;color:{GRIS}">Not dealt with: {{{{ non_traitees }}}}</p>'
        + "{% endif %}"
        + bouton("{{ app.url }}/point-cs/{{ jeton }}", "Approve or comment", marge="0 0 16px")
        + f'<p style="margin:0;font-size:13px;color:{GRIS}">If you do not reply, the minutes '
        "will be approved automatically on <strong>{{ echeance }}</strong>. This link is "
        "personal to you.</p>",
    ),
    "point_conseil_valide": (
        "{{ prefixe_copro }}Approved minutes of the council / managing agent meeting of {{ point.date }}",
        titre("✅ Minutes approved")
        + '<p style="margin:0 0 16px">The minutes of the meeting between the co-owners’ council and '
        "the managing agent that you attended have been approved. You will find them attached, "
        "in PDF format.</p>"
        + encart(
            f'<p style="margin:0;font-size:13px;color:{GRIS}">{{{{ point.date }}}} · {{{{ point.lieu }}}}</p>'
        ),
    ),
}
