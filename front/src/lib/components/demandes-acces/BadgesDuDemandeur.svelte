<!--
  Ce que le demandeur a déjà (#4370) : ses badges et ceux de son lot, avant d'en donner un de
  plus. Le conseil peut lui envoyer cette liste à relire, s'il a un compte ; sa réponse se lit
  ici. Rien de tout cela ne retient la demande.
-->
<script lang="ts">
	import { demandesAcces, type DemandeDetail } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import SectionRepliee from '#lib/components/SectionRepliee.svelte';
	import { fmtDate } from '#lib/date.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';

	export let demande: DemandeDetail;
	export let enCours = false;
	export let faire: (action: () => Promise<DemandeDetail>, annonce: string) => Promise<boolean>;

	//  Ouverte tant que rien n'est fait : c'est la première chose à regarder.
	let ouvert = demande.rang <= 1 && !!demande.etape;

	$: etat = demande.liste_verifiee_le
		? $t('Relue par le demandeur le {date}', { date: fmtDate(demande.liste_verifiee_le) })
		: demande.liste_envoyee_le
			? $t('Envoyée au demandeur le {date}', { date: fmtDate(demande.liste_envoyee_le) })
			: '';

	const envoyer = () =>
		faire(() => demandesAcces.envoyerSaListe(demande.id), $t('Liste envoyée au demandeur'));
</script>

<SectionRepliee
	titre={$t('Déjà enregistrés')}
	compte={demande.badges.length}
	precision={etat}
	bind:ouvert
	enSerie
>
	{#if demande.badges.length}
		<ul class="liste-bordee">
			{#each demande.badges as b (`${b.type}-${b.id}`)}
				<li class="ligne">
					<span class="quoi">
						{b.type_libelle}{SEPARATEUR.point}<strong>{b.code}</strong>
						{#if b.lot}<span class="text-muted-sm">{b.lot}</span>{/if}
					</span>
					<Badge teinte={statutAccesBadge(b.statut)}>{$t(statutAccesLabel(b.statut))}</Badge>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="aide">{$t('Aucun badge n’est enregistré au nom du demandeur, ni pour son lot.')}</p>
	{/if}
	{#if demande.etape && !demande.sans_compte}
		<p class="envoi">
			<button type="button" class="btn btn-outline btn-sm" disabled={enCours} on:click={envoyer}>
				{demande.liste_envoyee_le
					? $t('Lui renvoyer sa liste')
					: $t('Lui envoyer sa liste à vérifier')}
			</button>
			<span class="aide">{$t('Facultatif : la demande n’attend pas sa réponse.')}</span>
		</p>
	{/if}
</SectionRepliee>

<style>
	.ligne {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		padding: 0.4rem 0.6rem;
		font-size: var(--fs-md);
	}
	.quoi {
		min-width: 0;
		overflow-wrap: anywhere;
	}
	.envoi {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.5rem;
		margin: 0.6rem 0;
	}
</style>
