<!--
  Prendre dans le stock (#4370) : les codes libres, les plus anciens d'abord — ou un code qui
  n'y est pas, reçu aujourd'hui. Autant de codes que de badges demandés.
-->
<script lang="ts">
	import type { DemandeDetail } from '#lib/api/index.ts';
	import EncartAvertissement from '#lib/components/EncartAvertissement.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import Pastille from '#lib/components/Pastille.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { decouperCodes } from '#lib/demandes-acces.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let onValider: (codes: string[]) => void;
	export let onAnnuler: () => void;
	export let libelleAnnuler: string | undefined = undefined;
	/** « J'ai reçu des Vigik, les ajouter » : l'écran du stock, au-dessus. */
	export let onAjouter: () => void;

	/** Au-delà, un bouton montre la suite : on prend presque toujours le plus ancien. */
	const MONTRES = 6;

	let tout = false;
	let autre = '';
	let choisis: string[] = demande.codes.length
		? demande.codes.filter((c) => demande.disponibles.includes(c))
		: demande.disponibles.slice(0, demande.quantite);

	$: libres = decouperCodes(autre);
	$: retenus = [...choisis, ...libres];
	$: visibles = tout ? demande.disponibles : demande.disponibles.slice(0, MONTRES);

	function basculer(code: string) {
		if (choisis.includes(code)) {
			choisis = choisis.filter((c) => c !== code);
			return;
		}
		//  Un de plus chasse le premier choisi : on ne décoche pas avant de changer d'avis.
		const place = Math.max(demande.quantite - libres.length - 1, 0);
		choisis = [...choisis.slice(choisis.length - Math.min(place, choisis.length)), code];
	}

	/** Un code écrit prend la place d'un code du stock. */
	function ecrire() {
		const place = Math.max(demande.quantite - decouperCodes(autre).length, 0);
		choisis = choisis.slice(0, place);
	}
</script>

<GesteEnPlace
	libelle={retenus.length === demande.quantite
		? $t('Prendre {codes}', { codes: retenus.join(', ') })
		: $tn('Choisir un code', 'Choisir {n} codes', demande.quantite)}
	{enCours}
	desactive={retenus.length !== demande.quantite}
	{onAnnuler}
	{libelleAnnuler}
	onValider={() => onValider(retenus)}
>
	{#if demande.disponibles.length}
		<p class="aide">
			{$tn(
				'{stock} : {n} disponible.',
				'{stock} : {n} disponibles, les plus anciens d’abord.',
				demande.disponibles.length,
				{ stock: demande.stock_libelle },
			)}
		</p>
		<div class="codes" role="group" aria-label={$t('Codes en stock')}>
			{#each visibles as code (code)}
				<Pastille bascule active={choisis.includes(code)} on:click={() => basculer(code)}>
					{code}
				</Pastille>
			{/each}
			{#if demande.disponibles.length > visibles.length}
				<button type="button" class="btn btn-outline btn-sm" on:click={() => (tout = true)}>
					{$tn(
						'Voir le {n} autre',
						'Voir les {n} autres',
						demande.disponibles.length - visibles.length,
					)}
				</button>
			{/if}
		</div>
	{:else}
		<div class="vide">
			<EncartAvertissement role="note">
				<p class="titre-stock">
					{demande.stock_compte
						? $t('Rien en stock : {stock}.', { stock: demande.stock_libelle })
						: $t('Stock à initialiser : {stock}.', { stock: demande.stock_libelle })}
				</p>
				{$t('La demande attend depuis le {date}.', { date: fmtDate(demande.cree_le) })}
				<div class="ajout">
					<button type="button" class="btn btn-outline btn-sm" on:click={onAjouter}>
						{demande.type === 'vigik'
							? $t('J’ai reçu des Vigik, les ajouter')
							: $t('J’ai reçu des télécommandes, les ajouter')}
					</button>
				</div>
			</EncartAvertissement>
		</div>
	{/if}
	<label class="field champ-moyen">
		{$t('Ou un code qui n’est pas dans le stock')}
		<input
			type="text"
			bind:value={autre}
			on:input={ecrire}
			placeholder={demande.type === 'vigik' ? 'V-2101' : '417D5927'}
		/>
		{#if demande.quantite > 1}
			<span class="aide">{$t('Plusieurs codes : séparez-les par une virgule.')}</span>
		{/if}
	</label>
</GesteEnPlace>

<style>
	.codes {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem;
		margin: 0.4rem 0 0.8rem;
	}
	.vide {
		margin-bottom: 0.8rem;
	}
	.titre-stock {
		margin: 0;
		font-weight: 600;
	}
	.ajout {
		margin-top: 0.5rem;
	}
</style>
