/**
 *  Les opacités partielles ADMISES de `check-opacite-texte.mjs`, et la DETTE.
 *
 *  Clé : `chemin::sélecteur`, jamais un fichier entier — une exception sur
 *  `composants.css` couvrirait toutes ses règles à venir.
 *
 *  Une entrée qui ne correspond plus à aucune règle fait ÉCHOUER le contrôle.
 */

const C = 'src/lib/components';

/**
 *  Ce que l'opacité n'empêche pas de lire : un contrôle réellement désactivé dont
 *  la classe est posée sur le LIBELLÉ (le `disabled` est sur l'`input` qu'il
 *  enveloppe, WCAG 1.4.3 « composants inactifs »), un pictogramme, un trait, un
 *  geste d'un instant — ou un texte dont le contraste reste au-dessus de 4,5.
 */
export const EXEMPTS = {
	[`${C}/BanniereResidence.svelte::.photo-change-btn.uploading`]:
		'le bouton est `disabled` pendant l’envoi',
	[`${C}/CanauxNotification.svelte::.canaux :global(.checkbox-field.interdite)`]:
		'libellé d’une case `disabled` ; le motif est écrit dessous, à pleine encre',
	[`${C}/CaseReservePerimetre.svelte::.desactivee`]:
		'libellé d’une case `disabled` ; le motif est écrit dessous, à pleine encre',
	[`${C}/DiffusionPublication.svelte::.bloc-hall .desactivee`]:
		'libellé d’une case `disabled` ; le motif est écrit dessous, à pleine encre',
	[`${C}/FichiersUpload.svelte::.fichiers-ajout.disabled`]: 'libellé d’un champ fichier `disabled`',
	[`${C}/FormulaireBail.svelte::.lot-check-item.disabled`]:
		'libellé d’une case `disabled` : le lot a déjà un bail actif',
	'src/styles/composants.css::.attenue':
		'libellés de cases `disabled` (fusion d’affaires) ; une carte archivée la remet à 1 (`normes.css`)',

	[`${C}/FilAriane.svelte::.fil-sep`]: 'séparateur, `aria-hidden`',
	[`${C}/FluxVignette.svelte::.flux-vignette-doc-icone`]: 'pictogramme, `aria-hidden`',
	[`${C}/ImageUpload.svelte::.placeholder`]: 'pictogramme d’une image absente',
	[`${C}/MarqueIA.svelte::.marque-ia`]: 'émoji ✨, dit par son `aria-label`',
	[`${C}/Pastille.svelte::.pastille-chevron`]: 'chevron',
	[`${C}/PastilleDeroulante.svelte::.icone-chevron`]: 'chevron',
	[`${C}/PastilleDeroulante.svelte::.pastille-deroulante.active .icone-chevron`]: 'chevron',
	[`${C}/FrequentationTelemetrie.svelte::.tl-chart-inner .tl-y-gridline`]: 'trait d’un graphique',
	[`${C}/plan-lots/ToileEditeur.svelte::.milieu`]: 'poignée d’un tracé',
	[`${C}/reporting/VueRenouvellementsContrats.svelte::.frise-preavis-zone`]: 'aplat d’une frise',
	'src/styles/ecrans.css::.frise-preavis-zone': 'aplat d’une frise',
	'src/styles/decor-fete.css::.decor-fete': 'décor de fête, derrière la page',

	[`${C}/VueKanbanAffaires.svelte::.kanban-card.kanban-card-saisie`]:
		'la carte tenue par la souris, le temps du glisser',

	[`${C}/ChargementPartiel.svelte::.cp-consequence`]: '4,7 au clair, 6,0 au sombre',
	[`${C}/ClasserCourriel.svelte::.titre-suggestion`]: '7,3 au clair, 5,8 au sombre au plus bas',
	[`${C}/MarqueResidence.svelte::.marque:hover`]: '6,3 au clair, 5,3 au sombre',
	[`${C}/Pastille.svelte::.active .pastille-detail`]: '8,8 au clair, 7,6 au sombre',
	[`${C}/PerimetrePicker.svelte::.perimetre-resume`]:
		'toujours sur une pastille retenue : 8,8 au clair, 7,6 au sombre',
};

/**
 *  Du texte (ou un geste actif) que l'opacité fait passer sous le seuil, connu et
 *  pas encore corrigé. Jamais une exemption : chaque entrée se retire avec son
 *  correctif, et le plafond baisse d'autant.
 */
export const DETTE = {
	[`${C}/ApercuDiffusion.svelte::.apercu-canal-inactif`]: '#4042',
	[`${C}/FilMessagesTicket.svelte::.message-bubble.interne`]: '#4042',
	[`${C}/Onglet.svelte::.eteint:not(.active)`]: '#4042',
	[`${C}/OngletDescriptifPages.svelte::.hors-menu`]: '#4042',
	[`${C}/Pastille.svelte::.pastille-detail`]: '#4042',
	[`${C}/PerimetrePicker.svelte::.perimetre-facultatif`]: '#4042',
	[`${C}/plan-lots/PanneauDecoupage.svelte::.perimee`]: '#4042',
	[`${C}/reporting/VueRenouvellementsContrats.svelte::.marqueur-fin`]: '#4042',
	'src/routes/(app)/faq/+page.svelte::.btn-edit-cat': '#4042',
};

/** Ne fait que baisser. */
export const PLAFOND_DETTE = 9;
