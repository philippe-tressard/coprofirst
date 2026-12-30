<!--
  **L'en-tête d'une personne dans l'écran des baux** : de quoi la joindre, et ses gestes —
  corriger la personne, l'accueillir. Son nom et l'état de son bail sont sur le bandeau qui
  plie la section (`SectionPersonneBaux`, #4364). Ses accès se gèrent bail par
  bail (`BlocBail`) : ouverts d'ici, ils ne montraient que ceux du premier. Sorti
  d'`OngletGestionLocative` (23/12/2026) quand le regroupement par personne
  (`parPersonne`, `#lib/bail`) l'a fait passer au-dessus du seuil de saturation : c'est le
  bloc qui dit la PERSONNE, au-dessus des baux de ses lots.
-->
<script lang="ts">
	import BienvenueLocataire from '#lib/components/BienvenueLocataire.svelte';
	import type { Bail } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Le premier bail de la personne : il porte son nom et ses coordonnées. */
	export let bail: Bail;
	export let ouvrirEditionLocataire: (bail: Bail) => void;
	/**  Le conseil accueille le locataire (#3935) : appelé quand le message est publié.
	 *   `null` chez le bailleur, et le bouton se tait. */
	export let bienvenuePubliee: (() => void) | null = null;

	let accueil = false;
	//  Une fois par personne, et pas sans nom : ce que le serveur refuserait ne s'offre pas.
	//  Ni à qui est entré depuis deux mois ou plus (`arrivee_ancienne`, servi).
	$: aAccueillir =
		!!bienvenuePubliee &&
		!bail.bienvenue_publiee &&
		!bail.arrivee_ancienne &&
		!!bail.locataire_nom_affiche;
</script>

{#if bail.locataire_email || bail.locataire_telephone}
	<div class="joindre">
		{#if bail.locataire_email}
			<div class="text-muted-md">{bail.locataire_email}</div>
		{/if}
		{#if bail.locataire_telephone}
			<div class="text-muted-md">{bail.locataire_telephone}</div>
		{/if}
	</div>
{/if}

<!-- Actions globales locataire -->
{#if bail.statut !== 'termine'}
	<div class="gestes">
		<button
			class="btn-icon-edit"
			aria-label={$t('Modifier')}
			title={$t('Modifier')}
			on:click={() => ouvrirEditionLocataire(bail)}
		>
			&#x270F;&#xFE0F;
		</button>
		{#if aAccueillir}
			<button class="btn btn-sm" aria-pressed={accueil} on:click={() => (accueil = !accueil)}>
				👋 {$t('Message de bienvenue')}
			</button>
		{/if}
	</div>
	{#if aAccueillir && accueil}
		<BienvenueLocataire
			{bail}
			onFermer={() => (accueil = false)}
			onPublie={() => {
				accueil = false;
				bienvenuePubliee?.();
			}}
		/>
	{/if}
{/if}

<style>
	.joindre {
		margin-bottom: 1rem;
		overflow-wrap: anywhere;
	}
	.gestes {
		display: flex;
		gap: 0.5rem;
		margin-bottom: 1.25rem;
		flex-wrap: wrap;
	}
</style>
