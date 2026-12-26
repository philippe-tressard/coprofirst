<!--
  Les ACHETEURS d'une vente (#4129) : un compte du site, ou un nom quand la personne n'est pas
  encore inscrite. Les comptes viennent de la recherche des Fiches, lue une fois ; la frappe
  filtre la liste reçue. Une société n'a pas de prénom : il reste vide.
-->
<script lang="ts">
	import { onMount } from 'svelte';
	import { fiches, type LigneRecherche } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import CompteRetenu from '#lib/components/CompteRetenu.svelte';
	import ComptesTrouves from '#lib/components/ComptesTrouves.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { acheteurVide, estRempli, type AcheteurEnSaisie } from '#lib/vente.ts';

	export let uid: string;
	export let acheteurs: AcheteurEnSaisie[];

	/** Au-delà, préciser la recherche vaut mieux que dérouler la liste. */
	const RESULTATS_AFFICHES = 6;

	let comptes: LigneRecherche[] = [];
	let erreur = '';
	let recherches: Record<number, string> = {};
	let suivante = 1;

	onMount(async () => {
		try {
			const recus = await fiches.rechercher({ objet: 'personnes' });
			comptes = recus.lignes.filter((l) => !l.sans_compte);
		} catch (e) {
			erreur = messageErreur(e, $t('Les comptes n’ont pas pu être lus : saisissez le nom.'));
		}
	});

	$: trouves = Object.fromEntries(
		acheteurs.map((a) => {
			const cherche = recherches[a.cle]?.trim() ?? '';
			const pris = new Set(acheteurs.map((x) => x.compteId));
			return [
				a.cle,
				cherche
					? comptes.filter((c) => !pris.has(c.id) && contientTousLesMots([c.titre], cherche))
					: [],
			];
		}),
	) as Record<number, LigneRecherche[]>;

	function changer(cle: number, valeurs: Partial<AcheteurEnSaisie>) {
		acheteurs = acheteurs.map((a) => (a.cle === cle ? { ...a, ...valeurs } : a));
	}

	function retenir(cle: number, id: number) {
		const compte = comptes.find((c) => c.id === id);
		if (!compte) return;
		recherches[cle] = '';
		changer(cle, {
			...acheteurVide(cle),
			compteId: id,
			compteNom: compte.titre,
			compteDetail: compte.sous_titre,
		});
	}
</script>

<EtatListe compact {erreur} />
{#each acheteurs as a, i (a.cle)}
	<fieldset class="acheteur" aria-label={acheteurs.length > 1 ? undefined : $t('Acheteur')}>
		{#if acheteurs.length > 1}
			<legend>
				{$t('Acheteur {n}', { n: i + 1 })}<EtoileRequis vide={!estRempli(a)} />
			</legend>
		{/if}
		{#if a.compteId !== null}
			<CompteRetenu
				nom={a.compteNom}
				detail={a.compteDetail}
				titreChanger={$t('Changer d’acheteur')}
				on:changer={() => changer(a.cle, acheteurVide(a.cle))}
			/>
		{:else}
			<ChampRecherche
				id="{uid}-acheteur-{a.cle}"
				bind:valeur={recherches[a.cle]}
				placeholder={$t('Nom ou prénom…')}
				dans={$t('comptes du site')}
			/>
			{#if trouves[a.cle].length}
				<ComptesTrouves
					comptes={trouves[a.cle]
						.slice(0, RESULTATS_AFFICHES)
						.map((c) => ({ id: c.id, nom: c.titre, detail: c.sous_titre }))}
					on:choisir={(e) => retenir(a.cle, e.detail)}
				/>
			{:else if recherches[a.cle]?.trim()}
				<p class="muted" role="status">{$t('Aucun compte trouvé')}</p>
			{/if}
			<p class="muted">{$t('Pas encore inscrit ? Saisissez son nom.')}</p>
			<div class="form-grid form-grid-2">
				<label class="field">
					{$t('Prénom')}
					<input
						type="text"
						maxlength="120"
						value={a.prenom}
						on:input={(e) => changer(a.cle, { prenom: e.currentTarget.value })}
					/>
				</label>
				<label class="field">
					{$t('Nom ou société')}
					<input
						type="text"
						maxlength="120"
						value={a.nom}
						on:input={(e) => changer(a.cle, { nom: e.currentTarget.value })}
					/>
				</label>
			</div>
		{/if}
		{#if acheteurs.length > 1}
			<button
				type="button"
				class="btn btn-xs btn-outline"
				on:click={() => (acheteurs = acheteurs.filter((x) => x.cle !== a.cle))}
			>
				{$t('Retirer cet acheteur')}
			</button>
		{/if}
	</fieldset>
{/each}
<button
	type="button"
	class="btn btn-sm btn-outline"
	on:click={() => (acheteurs = [...acheteurs, acheteurVide(suivante++)])}
>
	{$t('Ajouter un acheteur')}
</button>

<style>
	.acheteur {
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		padding: 0.75rem 0.85rem;
		margin: 0 0 0.75rem;
	}
	.acheteur legend {
		font-weight: 600;
		padding: 0 0.3rem;
	}
	.acheteur p {
		font-size: var(--fs-sm);
		margin: 0.5rem 0;
	}
</style>
