<!--
  L'en-tête d'un **sous-sol** dans le schéma en coupe, et ses photos (#3856) : le bouton qui les
  ouvre, celui qui en dépose. Une photo montre le niveau entier ou une de ses places ; celle
  d'une place s'ouvre depuis sa case (`RangeeLots`).

  Chaque photo part à son dépôt, une par une, et chaque retrait aussi : l'écran n'envoie jamais
  la liste entière, qui effacerait ce qu'un autre vient d'ajouter. Il prévient avant l'envoi :
  une plaque d'immatriculation est une donnée personnelle, et rien ne la floute.
-->
<script lang="ts">
	import {
		fichiersApi,
		plan as planApi,
		type CaseLotCoupe,
		type SousSolCoupe,
	} from '#lib/api/index.ts';
	import FichiersUpload from '#lib/components/FichiersUpload.svelte';
	import IconeAction from '#lib/components/IconeAction.svelte';
	import { confirmer, SUPPRESSION } from '#lib/confirmation.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { nombreOuNull } from '#lib/utils.ts';

	export let niveau: SousSolCoupe;
	/** Ouvre la visionneuse. */
	export let onVoir: (photos: string[]) => void;
	/** Une cible a changé de photos : `null` pour le niveau, sinon la place. */
	export let onChange: (place: CaseLotCoupe | null, photos: string[]) => void;

	let saisie = false;
	//  Le menu rend du texte : vide pour le niveau, sinon l'identifiant de la place.
	let choix = '';
	//  Un envoi en cours fige le menu : la photo suivante du lot partirait sinon ailleurs.
	let occupe = false;

	$: places = niveau.circulations.flatMap((g) => g.lots);
	$: place = places.find((l) => l.id === nombreOuNull(choix)) ?? null;
	$: photos = place ? place.photos : niveau.photos;
	$: prefixe = `photos-ss${-niveau.etage}`;

	async function retoucher(geste: { ajouter?: string[]; retirer?: string[] }) {
		const visee = place;
		const cible = visee ? { lot_id: visee.id } : { etage: niveau.etage };
		const maj = await planApi.retoucherPhotos({ ...cible, ...geste });
		onChange(visee, maj.photos);
		return maj.photos;
	}

	async function envoyer(fichier: File): Promise<string> {
		occupe = true;
		try {
			const { url } = await fichiersApi.upload(fichier);
			await retoucher({ ajouter: [url] });
			return url;
		} finally {
			occupe = false;
		}
	}

	async function retirer(url: string): Promise<string[]> {
		if (!(await confirmer(SUPPRESSION($t('Cette photo'))))) return photos;
		return retoucher({ retirer: [url] });
	}
</script>

<div class="entete">
	<h2>{niveau.libelle}</h2>
	{#if niveau.photos.length}
		<button
			type="button"
			class="btn btn-sm btn-outline"
			on:click={() => onVoir(niveau.photos)}
			aria-label={$t('Voir les photos de {lieu}', { lieu: niveau.libelle })}
		>
			<IconeAction icone="camera" />
			{$tn('{n} photo', '{n} photos', niveau.photos.length)}
		</button>
	{/if}
	<button
		type="button"
		class="btn btn-sm btn-outline"
		aria-expanded={saisie}
		aria-controls={saisie ? `${prefixe}-saisie` : undefined}
		aria-label={$t('Déposer ou retirer des photos de {lieu}', { lieu: niveau.libelle })}
		on:click={() => (saisie = !saisie)}
	>
		<IconeAction icone="plus" />
		{$t('Photos')}
	</button>
</div>

{#if saisie}
	<div class="saisie" id="{prefixe}-saisie">
		<div class="field">
			<label for="{prefixe}-cible">{$t('Ce que montre la photo')}</label>
			<select id="{prefixe}-cible" bind:value={choix} disabled={occupe}>
				<option value="">{$t('Le sous-sol entier')}</option>
				{#each places as p (p.id)}
					<option value={String(p.id)}>{p.nom_du_lot}</option>
				{/each}
			</select>
		</div>
		<p class="aide">
			{$t(
				'Cadrez sans plaque d’immatriculation ni personne : rien n’est flouté. Seuls le conseil syndical et l’administration voient ces photos.',
			)}
		</p>
		{#key choix}
			<FichiersUpload
				id="{prefixe}-fichiers"
				urls={photos}
				mode="photos"
				titre=""
				upload={envoyer}
				remove={retirer}
			/>
		{/key}
	</div>
{/if}

<style>
	.entete {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.25rem;
	}
	.entete h2 {
		margin: 0 auto 0 0;
		font-size: var(--fs-lg);
	}
	.entete .btn {
		display: inline-flex;
		align-items: center;
		gap: 0.35rem;
	}
	.saisie {
		padding: 0.75rem 0;
		border-top: 1px solid var(--color-border);
	}
	.saisie .aide {
		margin-bottom: 0.6rem;
	}
</style>
