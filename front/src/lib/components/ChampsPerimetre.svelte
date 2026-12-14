<!--
  Les champs d'un nœud de périmètre — libellé, description, icône, et les
  drapeaux qui disent ce que ce nœud EST.

  Extrait d'`OngletPerimetres` le 31/08/2026, quand le contrôle de modularité a
  refusé que l'onglet franchisse les 500 lignes pour recevoir « Espace privatif ».
  Ce n'est pas un découpage de confort : les sept autres entités du site ont
  chacune leur `Formulaire<Entité>` ou `Champs<Entité>`, et l'administration des
  périmètres écrivait les siens à même l'onglet.

  ⚠️ Il porte les CHAMPS, pas le cadre ni les boutons : l'onglet ouvre une boîte
  à la création et une modale à l'édition (`ux-patterns` §14 bis), et c'est lui
  qui sait ce qu'enregistrer veut dire.
-->
<script lang="ts">
	import GrilleIcones from '#lib/components/GrilleIcones.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import PhraseBalisee from '#lib/components/PhraseBalisee.svelte';
	import { ICONES_PERIMETRE } from '#lib/perimetres/index.ts';
	import { TYPES_ACCES } from '#lib/types-acces.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/** L'objet de saisie, lié dans les deux sens : l'onglet porte son cycle de vie. */
	export let form: {
		libelle: string;
		libelle_court: string;
		description: string;
		icone: string;
		portee_globale: boolean;
		selectionnable: boolean;
		privatif: boolean;
		hors_copropriete: boolean;
		ordre: number;
		actif: boolean;
		acces_fixes: string[];
	};
	/**  Le code du nœud — **immuable** : il est enregistré dans les contenus déjà
	 *   publiés. C'est pourquoi ce composant ne sert QUE l'édition ; la création
	 *   demande le code, et pose donc d'autres champs. */
	export let code: string;
	/** Le libellé long, proposé en filigrane du libellé court. */
	export let libelleParDefaut = '';
	/**  Ce nœud concerne-t-il déjà tous les résidents **par héritage** ? La case
	 *   ci-dessous ne dit que ce qui est décidé ICI ; sans cette distinction, un
	 *   nœud hérité affichait une case décochée qui semblait le contredire. */
	export let concerneTousHerite = false;

	function basculerAcces(type: string, coche: boolean) {
		form.acces_fixes = coche
			? [...form.acces_fixes, type]
			: form.acces_fixes.filter((x) => x !== type);
	}
</script>

<p class="modal-code">
	<PhraseBalisee phrase={$t('Code {code}')} code={{ code }} />{SEPARATEUR.tiret}{$t(
		'non modifiable : il est enregistré dans les contenus déjà publiés.',
	)}
</p>

<label class="field">
	<span>{$t('Libellé')}<EtoileRequis vide={!form.libelle.trim()} /></span>
	<input bind:value={form.libelle} required />
</label>
<label class="field">
	{$t('Libellé court')}
	<input bind:value={form.libelle_court} placeholder={libelleParDefaut} />
	<span class="aide">{$t('Employé sur les pastilles étroites du calendrier.')}</span>
</label>
<div class="field">
	{$t('Icône')}
	<GrilleIcones icones={ICONES_PERIMETRE} bind:valeur={form.icone} aucune libelle={$t('Icône')} />
	<span class="aide">{$t('Affichée sur la pastille du sélecteur, devant le libellé.')}</span>
</div>

<label class="field">
	{$t('Description')}
	<textarea bind:value={form.description} rows="4"></textarea>
	<span class="aide">
		{$t('Affichée sous le sélecteur, au moment où l’on choisit ce périmètre.')}
	</span>
</label>
<label class="field">
	{$t('Ordre')}
	<input type="number" bind:value={form.ordre} />
</label>

<label class="field-check">
	<input type="checkbox" bind:checked={form.selectionnable} />
	{$t('Proposé à la saisie')}
	<span class="aide">
		{$t(
			'Décochez pour un regroupement, ou pour retirer un périmètre des formulaires sans toucher aux contenus qui le citent déjà.',
		)}
	</span>
</label>

<label class="field-check">
	<input type="checkbox" bind:checked={form.privatif} />
	{$t('Espace privatif')}
	<span class="aide">
		{$t("Un logement, une cave, une place attribuée. La pastille s'en distingue à la saisie.")}
	</span>
</label>

<!--  🔴 Deux questions distinctes, et l'AFUL répond différemment à chacune :
      « concerne tous les résidents » (qui VOIT) et « appartient à la
      copropriété » (ce qui la COUVRE). L'aide le dit, parce que cocher la
      mauvaise case ici fait disparaître des lignes d'un filtre. -->
<label class="field-check">
	<input type="checkbox" bind:checked={form.hors_copropriete} />
	{$t("N'appartient pas à la copropriété")}
	<span class="aide">
		{$t('Un espace géré par un tiers')}{SEPARATEUR.tiret}{$t(
			"l'AFUL, une voie communale. Ce qui couvre « toute la copropriété » ne le couvre alors pas : un contrat d'entretien de la résidence n'apparaîtra pas dans son filtre. Sans effet sur qui le voit.",
		)}
	</span>
</label>

<!--  🔴 Réglés ICI depuis le 17/10/2026 (#2060) : ces accès étaient lus par le
      serveur (`utils/acces_choix`) sans qu'aucun écran ne les écrive. Un portillon
      se coche là où il est décrit ; la liste se compose sur le serveur. -->
<div class="field" role="group" aria-label={$t('Accès fixes')}>
	{$t('Accès fixes')}
	{#each TYPES_ACCES as ta (ta.val)}
		<label class="field-check">
			<input
				type="checkbox"
				checked={form.acces_fixes.includes(ta.val)}
				on:change={(e) => basculerAcces(ta.val, e.currentTarget.checked)}
			/>
			{$t(ta.label)}
		</label>
	{/each}
	<span class="aide">
		{$t(
			'Ce périmètre s’ouvre avec tout accès du type coché, sans dépendre d’aucun lot',
		)}{SEPARATEUR.tiret}{$t(
			'un portillon, un portail. Il est alors proposé, et accepté, pour chacun.',
		)}
	</span>
</div>

<label class="field-check">
	<input type="checkbox" bind:checked={form.actif} />
	{$t('Actif')}
</label>

<label class="field-check danger">
	<input type="checkbox" bind:checked={form.portee_globale} />
	{$t('Visible de tous')}
	{#if concerneTousHerite && !form.portee_globale}
		<span class="aide herite">
			<PhraseBalisee
				phrase={$t('ℹ️ Ce périmètre est {deja} visible de tous, par héritage de son parent')}
				gras={{ deja: $t('déjà') }}
			/>{SEPARATEUR.tiret}{$t(
				'la case ci-dessus est décochée, et c’est normal. La cocher n’ajouterait rien ; la laisser décochée ne retire rien. Pour changer cela, il faut décocher la case du périmètre parent.',
			)}
		</span>
	{/if}
	<span class="aide">
		⚠️ {$t('Un contenu ciblé sur ce périmètre')}{SEPARATEUR.tiret}{$t(
			'ou sur l’un de ses sous-périmètres',
		)}{SEPARATEUR.tiret}<PhraseBalisee
			phrase={$t('sera visible de {tous} et notifiera {conseil}, quel que soit leur bâtiment.')}
			gras={{ tous: $t('tous'), conseil: $t('l’ensemble du conseil syndical') }}
		/>
	</span>
</label>

<style>
	.modal-code {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin: -0.4rem 0 1rem;
	}
	.field-check {
		display: block;
		font-size: var(--fs-md);
		margin-bottom: 0.8rem;
	}
	.field-check.danger {
		border-left: 3px solid var(--color-warning);
		padding-left: 0.6rem;
	}
	.herite {
		border-left: 2px solid var(--color-border);
		padding-left: 0.5rem;
		margin-top: 0.4rem;
	}
</style>
