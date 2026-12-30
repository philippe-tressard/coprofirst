<!--
  Le commentaire du conseil sur une demande de badge (#4370) : lu par lui seul, modifiable à tout
  moment, demande close comprise. Il ne part dans aucun courriel.
-->
<script lang="ts">
	import { demandesAcces, type DemandeDetail } from '#lib/api/index.ts';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { COMMENTAIRE_DEMANDE_MAX } from '#lib/demandes-acces.ts';
	import { t } from '#lib/i18n/index.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let faire: (action: () => Promise<DemandeDetail>, annonce: string) => Promise<boolean>;

	let ouvert = false;
	let texte = '';

	function ouvrir() {
		texte = demande.commentaire_cs ?? '';
		ouvert = true;
	}

	async function enregistrer() {
		const fait = await faire(
			() => demandesAcces.commenter(demande.id, texte.trim() || null),
			$t('Commentaire enregistré'),
		);
		if (fait) ouvert = false;
	}
</script>

{#if ouvert}
	<GesteEnPlace {enCours} onAnnuler={() => (ouvert = false)} onValider={enregistrer}>
		<label class="field">
			{$t('Commentaire du conseil')}
			<textarea
				rows="3"
				bind:value={texte}
				maxlength={COMMENTAIRE_DEMANDE_MAX}
				placeholder={$t('Syndic relancé, badge à récupérer…')}></textarea>
			<span class="aide">
				{$t('Lu par le conseil syndical seul : le demandeur ne le voit pas.')}
			</span>
		</label>
	</GesteEnPlace>
{:else if demande.commentaire_cs}
	<div class="note">
		<div>
			<p class="text-muted-sm">{$t('Commentaire du conseil, lu par le conseil seul')}</p>
			<p class="texte">{demande.commentaire_cs}</p>
		</div>
		<button
			type="button"
			class="btn-icon-edit"
			aria-label={$t('Modifier le commentaire du conseil')}
			title={$t('Modifier')}
			on:click={ouvrir}
		>
			<IconeAction icone="pencil" />
		</button>
	</div>
{:else}
	<p>
		<button type="button" class="btn btn-outline btn-sm" on:click={ouvrir}>
			{$t('+ Commentaire du conseil')}
		</button>
	</p>
{/if}

<style>
	.note {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 0.5rem;
		margin-bottom: 0.6rem;
	}
	.note p {
		margin: 0;
	}
	.texte {
		white-space: pre-line;
		overflow-wrap: anywhere;
	}
</style>
