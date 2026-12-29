<!--
  Les questions sur l'arrivée ou l'achat (#4130), posées à l'inscription, au profil et par le
  conseil. Aucune n'est obligatoire, aucune n'est cochée d'avance, et une question ne paraît que
  si la réponse d'avant la rend utile. Quelles questions pour quel profil : `questionsDe`.
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import {
		concerneUnBien,
		NATURES,
		nomDuBien,
		questionsDe,
		type ArriveeEnSaisie,
	} from '#lib/arrivee-declaree.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Racine des identifiants : l'hôte la fournit. */
	export let uid: string;
	export let statut: string;
	export let saisie: ArriveeEnSaisie;
	/** Faux au profil : la société s'y modifie avec les informations personnelles. */
	export let avecSociete = true;
	/** Un lot est déjà rattaché : l'ancien copropriétaire ne se demande plus. */
	export let ancienInutile = false;
	/** La démarche d'arrivée est envoyée : le nom de l'interphone est dans son dossier. */
	export let interphoneInutile = false;
	/** Le conseil répond à la place de la personne. */
	export let parLeConseil = false;
	/** À l'inscription, « Oui » dit ce qu'il déclenchera ; au profil, la démarche le dit elle-même. */
	export let aLInscription = false;

	$: q = questionsDe(statut);
	$: bien = concerneUnBien(saisie, statut);
	$: ouiNon = [
		{ val: 'oui', label: $t('Oui') },
		{ val: 'non', label: $t('Non') },
	];
	$: questionEmmenage = parLeConseil
		? $t('A-t-elle emménagé récemment ?')
		: $t('Emménagez-vous dans la résidence ?');
	$: questionAchat = parLeConseil
		? $t('A-t-elle acheté récemment ?')
		: $t('Avez-vous acheté récemment ?');
</script>

{#if q.emmenage}
	<ChoixPastilles
		options={ouiNon}
		bind:valeur={saisie.emmenage}
		tous={false}
		radio="{uid}-emmenage"
		libelle={questionEmmenage}
		libelleVisible
		defilante={false}
	/>
	{#if !parLeConseil}
		<p class="aide suite-emmenage">
			{$t(
				'« Oui » si vous arrivez ou venez d’arriver. « Non » si vous y habitez déjà et créez seulement votre compte.',
			)}
		</p>
	{/if}
	{#if aLInscription && saisie.emmenage === 'oui'}
		<p class="aide suite-emmenage" role="status">
			{$t(
				'Bienvenue ! Une fois votre compte validé, le conseil syndical vous transmet les consignes et fait mettre votre nom sur l’interphone et la boîte aux lettres. Il annonce votre arrivée dans l’application et, s’il y en a un, sur le groupe WhatsApp de la résidence (nom et bâtiment seulement) : dites-lui si vous ne voulez pas y être annoncé.',
			)}
		</p>
	{/if}
{/if}
{#if q.achat}
	<ChoixPastilles
		options={ouiNon}
		bind:valeur={saisie.achat}
		tous={false}
		radio="{uid}-achat"
		libelle={questionAchat}
		libelleVisible
		defilante={false}
	/>
{/if}

{#if bien}
	<div class="field">
		<label for="{uid}-date">{q.achat ? $t('Date de l’achat') : $t('Début du bail')}</label>
		<input id="{uid}-date" type="date" bind:value={saisie.date} />
	</div>
	<div class="biens" role="group" aria-labelledby="{uid}-biens">
		<span class="libelle-groupe" id="{uid}-biens">{$t('Biens concernés')}</span>
		{#each NATURES as nature (nature)}
			<label class="case">
				<input type="checkbox" bind:checked={saisie.biens[nature].coche} />
				{nomDuBien(nature, $t)}
			</label>
			{#if saisie.biens[nature].coche}
				<label class="field numero">
					{$t('Numéro, si vous le connaissez')}
					<input
						type="text"
						maxlength="20"
						bind:value={saisie.biens[nature].numero}
						placeholder={$t('Ex. 12, ou 12, 13 s’il y en a deux')}
					/>
				</label>
			{/if}
		{/each}
	</div>
{/if}

{#if q.achat && saisie.achat === 'oui'}
	{#if !ancienInutile}
		<div class="field">
			<label for="{uid}-ancien">{$t('Ancien copropriétaire')}</label>
			<input id="{uid}-ancien" type="text" maxlength="120" bind:value={saisie.ancien} />
			<p class="aide">{$t('Laissez vide si vous ne savez pas.')}</p>
		</div>
	{/if}
	<ChoixPastilles
		options={ouiNon}
		bind:valeur={saisie.plusieurs}
		tous={false}
		radio="{uid}-plusieurs"
		libelle={$t('Est-ce un achat à plusieurs ?')}
		libelleVisible
		defilante={false}
	/>
{/if}

{#if q.achat && avecSociete}
	<ChoixPastilles
		options={ouiNon}
		bind:valeur={saisie.enSociete}
		tous={false}
		radio="{uid}-societe"
		libelle={$t('Le bien appartient-il à une société (SCI…) ?')}
		libelleVisible
		defilante={false}
	/>
	{#if saisie.enSociete === 'oui'}
		<div class="field">
			<label for="{uid}-nom-societe">{$t('Nom de la société')}</label>
			<input id="{uid}-nom-societe" type="text" maxlength="255" bind:value={saisie.societe} />
		</div>
	{/if}
{/if}

{#if q.emmenage && saisie.emmenage === 'oui' && !interphoneInutile}
	<div class="field">
		<label for="{uid}-interphone">{$t('Nom pour l’interphone et la boîte aux lettres')}</label>
		<input id="{uid}-interphone" type="text" maxlength="120" bind:value={saisie.interphone} />
		<p class="aide">{$t('Seulement s’il diffère du nom du compte.')}</p>
	</div>
{/if}

<style>
	.suite-emmenage {
		margin-bottom: 1rem;
	}
	.biens {
		display: grid;
		gap: 0.5rem;
		margin-bottom: 1rem;
	}
	.numero {
		margin: 0 0 0.25rem 1.6rem;
	}
</style>
