<!--
  **L'en-tête d'une personne dans l'écran des baux** : son nom, de quoi la joindre, l'état
  de son bail, et ses gestes — corriger la personne, gérer ses accès. Sorti
  d'`OngletGestionLocative` (23/12/2026) quand le regroupement par personne
  (`parPersonne`, `#lib/bail`) l'a fait passer au-dessus du seuil de saturation : c'est le
  bloc qui dit la PERSONNE, au-dessus des baux de ses lots.
-->
<script lang="ts">
	import BienvenueLocataire from '#lib/components/BienvenueLocataire.svelte';
	import BadgeStatutBail from '#lib/components/BadgeStatutBail.svelte';
	import { nomLocataire } from '#lib/bail.ts';
	import type { Bail } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Le premier bail de la personne : il porte son nom et ses coordonnées. */
	export let bail: Bail;
	export let ouvrirEditionLocataire: (bail: Bail) => void;
	/**  Les accès de la personne : le bailleur les ouvre d'ici ; le conseil, bail par bail
	 *   (les badges du lot de chacun, #3934) — `null`, et le bouton se tait. */
	export let ouvrirAccesBail: ((bail: Bail) => void) | null;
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

<!-- En-tête locataire -->
<div class="entete-locataire">
	<div>
		<div class="nom-locataire">{nomLocataire(bail, $t)}</div>
		{#if bail.locataire_email}
			<div class="text-muted-md">
				{bail.locataire_email}
			</div>
		{/if}
		{#if bail.locataire_telephone}
			<div class="text-muted-md">
				{bail.locataire_telephone}
			</div>
		{/if}
	</div>
	<div class="form-actions">
		<BadgeStatutBail statut={bail.statut} />
	</div>
</div>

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
		{#if ouvrirAccesBail && bail.bailleur_id !== null}
			{@const ouvrir = ouvrirAccesBail}
			<button class="btn btn-sm" on:click={() => ouvrir(bail)}>
				🔑 {$t('Accès')}
			</button>
		{/if}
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
	.entete-locataire {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		margin-bottom: 1rem;
	}
	.nom-locataire {
		font-weight: 700;
		font-size: var(--fs-xl);
	}
	.gestes {
		display: flex;
		gap: 0.5rem;
		margin-bottom: 1.25rem;
		flex-wrap: wrap;
	}
</style>
