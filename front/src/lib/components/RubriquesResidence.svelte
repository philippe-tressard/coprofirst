<!--
  **Les rubriques de la Fiche de la résidence** — règles, plans, règlement, comptes-rendus
  d'AG, diagnostics — en bandeaux pliés à l'arrivée, un seul ouvert à la fois (arbitrages
  n° 17 et n° 143). La page n'est plus qu'un sommaire sous l'identité de la résidence.

  Sorti de `residence/+page.svelte` avec ce pliage : un seul état dit quelle rubrique est
  ouverte, et c'est lui que le lien vers un document doit régler.

  ## Le lien vers un document ouvre sa rubrique

  `/residence#doc-<id>` et `#diag-<id>` arrivent du fil d'activité, d'une notification, d'un
  courriel, de l'onglet Règlement ou du bouton 🔗. Replié, l'élément visé n'est pas rendu :
  on cherche donc QUI le porte dans les listes lues, on l'ouvre, puis on le révèle.

  Les listes se lisent dans la page, en une seule vague (#1841) ; elles arrivent par `lues`.
-->
<script context="module" lang="ts">
	import type { DiagnosticType, Document } from '#lib/api/index.ts';

	/**  Une erreur PAR rubrique, et non une pour la page (#522) : elles se chargent
	 *   indépendamment, et dire « rien n'a marché » quand seuls les diagnostics ont échoué
	 *   serait aussi faux que de ne rien dire. `categorieId` : où ranger un dépôt. */
	interface RubriqueLue {
		liste: Document[];
		erreur: string;
		categorieId: number | null;
	}
	export interface RubriquesLues {
		plans: RubriqueLue;
		reglements: RubriqueLue;
		crAg: RubriqueLue;
		diagnostics: { liste: DiagnosticType[]; erreur: string };
	}
</script>

<script lang="ts">
	import { basculer } from '#lib/accordeon.ts';
	import { documents as documentsApi, type Batiment } from '#lib/api/index.ts';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import RubriqueDocuments from '#lib/components/RubriqueDocuments.svelte';
	import SectionDiagnostics from '#lib/components/SectionDiagnostics.svelte';
	import SectionRegles, { type LectureRegles } from '#lib/components/SectionRegles.svelte';
	import { cibleDuHash, revelerCible } from '#lib/deepLink.ts';
	import { t, type Traduire } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { estModerateur, isLocataire } from '#lib/stores/auth.ts';

	export let lues: RubriquesLues;
	export let lecture: LectureRegles | null;
	export let batiments: Batiment[];

	type Rubrique = 'regles' | keyof RubriquesLues;
	let ouverte: Rubrique | null = null;
	const plier = (laquelle: Rubrique) => (ouverte = basculer(ouverte, laquelle));

	/** La rubrique qui porte l'élément visé par l'adresse, et son identifiant à l'écran. */
	function visee(): { rubrique: Rubrique; element: string } | null {
		const doc = cibleDuHash('doc');
		const diag = cibleDuHash('diag');
		for (const rubrique of ['plans', 'reglements', 'crAg'] as const)
			if (lues[rubrique].liste.some((d) => d.id === doc))
				return { rubrique, element: `doc-${doc}` };
		if (lues.diagnostics.liste.some((type) => type.rapports.some((r) => r.id === diag)))
			return { rubrique: 'diagnostics', element: `diag-${diag}` };
		return null;
	}

	function viser() {
		const cible = visee();
		if (!cible) return;
		ouverte = cible.rubrique;
		revelerCible(cible.element);
	}
	//  À l'arrivée, et pas seulement : un lien suivi depuis cette même page ne change que
	//  l'adresse, rien ne se remonte.
	$: if ($lieu.url.hash) viser();

	//  L'ORDRE des plans (copropriété, puis par bâtiment) et des CR d'AG (année,
	//  puis date d'assemblée) est servi par `GET /documents?categorie=…`
	//  (`utils/ordre_documents`, #2505) : l'app iOS le montre aussi. Après un
	//  dépôt, la rubrique redemande sa liste rangée.
	const recharger = (code: string) => () => documentsApi.listParCode(code);

	//  `t` : la traduction de l'écran, passée au rendu (`$t`, #3300).
	function batimentLabel(id: number | null | undefined, t: Traduire): string {
		if (!id) return t('Résidence');
		const b = batiments.find((x) => x.id === id);
		return b ? t('Bât. {numero}', { numero: b.numero }) : t('Bât. ?');
	}
</script>

<SectionRegles bind:lecture depliee={ouverte === 'regles'} surBascule={() => plier('regles')} />

<!-- ── Plans · Règlement · Comptes-rendus d'AG : une rubrique, trois usages ── -->
<RubriqueDocuments
	mode="plan"
	depliee={ouverte === 'plans'}
	surBascule={() => plier('plans')}
	titre={`🗺️ ${$t('Plans')}`}
	categorieId={lues.plans.categorieId}
	bind:documents={lues.plans.liste}
	erreur={lues.plans.erreur}
	recharger={recharger('plan_residence')}
	messageVide={$t('Aucun plan ajouté.')}
	peutModifier={$estModerateur}
	intitule={$t('Ajouter un plan')}
	placeholderTitre={$t('ex : Plan de masse résidence')}
	placeholderDescription={$t('Ce que ce plan montre, à quelle date il a été relevé…')}
	avecPerimetre
	quoi={$t('Ce plan')}
	messageAjout={$t('Plan ajouté')}
>
	<svelte:fragment slot="badges" let:doc>
		<!--  Une capsule NEUTRE : elle décrit, elle ne signale pas (la page
		      Affaires, standard du site depuis le 10/10/2026). -->
		<span class="badge badge-gray">
			{doc.batiment_id ? batimentLabel(doc.batiment_id, $t) : $t('Copropriété')}
		</span>
	</svelte:fragment>
</RubriqueDocuments>

<RubriqueDocuments
	mode="reglement"
	depliee={ouverte === 'reglements'}
	surBascule={() => plier('reglements')}
	titre={`📖 ${$t('Règlement de copropriété')}`}
	categorieId={lues.reglements.categorieId}
	bind:documents={lues.reglements.liste}
	erreur={lues.reglements.erreur}
	messageVide={$t('Aucun règlement ajouté.')}
	peutModifier={$estModerateur}
	intitule={$t('Ajouter un règlement')}
	placeholderTitre={$t('ex : Règlement de copropriété 2024')}
	placeholderDescription={$t("Ce qu'il remplace, ce qu'il ne couvre pas, où sont les annexes…")}
	quoi={$t('Ce règlement')}
	messageAjout={$t('Règlement ajouté')}
/>

{#if !$isLocataire}
	<RubriqueDocuments
		mode="ag"
		depliee={ouverte === 'crAg'}
		surBascule={() => plier('crAg')}
		titre={`📋 ${$t("Comptes-rendus d'AG")}`}
		categorieId={lues.crAg.categorieId}
		bind:documents={lues.crAg.liste}
		erreur={lues.crAg.erreur}
		recharger={recharger('pv_ag')}
		messageVide={$t('Aucun compte-rendu ajouté.')}
		peutModifier={$estModerateur}
		intitule={$t("Ajouter un CR d'AG")}
		placeholderTitre={$t('ex : PV AG ordinaire 2025')}
		placeholderDescription={$t(
			'Les points saillants, les résolutions votées, ce qui reste en suspens…',
		)}
		avecPerimetre
		quoi={$t("Ce compte-rendu d'AG")}
		messageAjout={$t("CR d'AG ajouté")}
	>
		<svelte:fragment slot="badges" let:doc>
			{#if doc.annee}<span class="badge badge-gray annee-ag">{doc.annee}</span>{/if}
			<!--  La date de l'assemblée est dans la GOUTTIÈRE, sous « AG »
			      (`RubriqueDocuments`) : une seule date par carte. -->
			<!--  🔴 `perimetreLabel` sur des CODES, plus `batimentLabel` sur des
		      identifiants (#470). Trois branches se sont réduites à une : le
		      libellé d'un périmètre se calcule, il ne se décide pas ici.
		      L'ancien rendu ne savait dire que « Bât. N » ou « Copropriété » ;
		      celui-ci nomme le parking, les caves, l'AFUL et les espaces —
		      et suit l'arbre quand un nœud est renommé. -->
			<!--  Neutre, comme tout ce qui DÉCRIT (10/10/2026) : la couleur propre
			      aux documents (`purple`) était l'écart que `BadgePerimetre`
			      rendait visible pour qu'on le tranche — la page Affaires l'a fait. -->
			<BadgePerimetre libelle={doc.perimetre_libelle}>
				<span class="badge badge-gray">{$t('Copropriété')}</span>
			</BadgePerimetre>
		</svelte:fragment>
	</RubriqueDocuments>
{/if}

<!-- ── Section : Diagnostics et Contrôles Réglementaires ────────────── -->
<!--  🔴 UN COMPOSANT depuis le 08/09/2026 (#852). C'était la dernière
      section de cet écran à vivre à même la page — onze variables d'état,
      six gestes, cent quatre-vingts lignes de balisage — alors que les
      trois autres partagent `SectionDocuments` depuis #522. Le garde-fou
      de modularité l'a refusée quand les formulaires y sont rentrés. -->
{#if !$isLocataire}
	<SectionDiagnostics
		depliee={ouverte === 'diagnostics'}
		surBascule={() => plier('diagnostics')}
		bind:types={lues.diagnostics.liste}
		erreur={lues.diagnostics.erreur}
		peutModifier={$estModerateur}
	/>
{/if}

<style>
	.annee-ag {
		font-variant-numeric: tabular-nums;
	}
</style>
