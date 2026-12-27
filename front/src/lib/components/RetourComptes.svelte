<script lang="ts">
	/**
	 * **Comptes dormants et retour des arrivants** (#1629) — les deux signaux qui
	 * disent si le site s'installe dans les habitudes : qui a cessé de venir, et
	 * quel nouvel arrivant n'est jamais revenu après sa validation.
	 *
	 * Seuils fixes (60 et 90 jours, retour sous 7 jours) : la section ne suit pas
	 * la vue. La liste est NOMINATIVE — l'onglet est réservé à l'administrateur
	 * (`require_admin` sur le tableau de bord). Les règles de calcul :
	 * `api/app/utils/retour_comptes.py`.
	 */
	import { fmtNombre, fmtPourcent } from '#lib/utils.ts';
	import PanneauTelemetrie from '#lib/components/PanneauTelemetrie.svelte';
	import { fmtDate } from '#lib/date.ts';
	import type { RetourComptes } from '#lib/api/index.ts';
	import { t, tn } from '#lib/i18n/index.ts';

	export let retour: RetourComptes;
	/** Section dépliée ? L'onglet décide, et reçoit `basculer` (`PanneauTelemetrie`). */
	export let ouvert = false;

	$: arrivants = retour.arrivants;
</script>

<PanneauTelemetrie
	titre={$t('💤 Comptes dormants et arrivants')}
	{ouvert}
	vide={retour.comptes_mesures === 0}
	videLibelle={$t('aucun compte mesuré')}
	on:basculer
>
	<PanneauTelemetrie titre={$t('Comptes dormants')} niveau="bloc">
		<div class="table-wrap">
			<table class="table">
				<thead>
					<tr><th>{$t('Sans visite depuis')}</th><th class="nombre">{$t('Comptes')}</th></tr>
				</thead>
				<tbody>
					{#each retour.dormants as d (d.seuil)}
						<tr>
							<td>{$t('{n} jours ou plus', { n: fmtNombre(d.seuil) })}</td>
							<td class="nombre">{fmtNombre(d.nombre)} / {fmtNombre(retour.comptes_mesures)}</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		{#if retour.liste_dormants.length}
			<div class="table-wrap">
				<table class="table">
					<thead>
						<tr>
							<th>{$t('Compte')}</th><th>{$t('Type')}</th><th>{$t('Dernière visite')}</th>
							<th class="nombre">{$t('Jours')}</th>
						</tr>
					</thead>
					<tbody>
						{#each retour.liste_dormants as c (c.user_id)}
							<tr>
								<td>{c.nom}</td>
								<td class="text-muted-sm">{c.type}</td>
								<td class="text-muted-sm">
									{c.derniere_visite
										? fmtDate(c.derniere_visite)
										: $t('aucune depuis la validation')}
								</td>
								<td class="nombre">{fmtNombre(c.jours)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</PanneauTelemetrie>

	<PanneauTelemetrie titre={$t('Retour des arrivants')} periode={arrivants.periode} niveau="bloc">
		<div class="table-wrap">
			<table class="table">
				<tbody>
					<tr>
						<td>{$t('Comptes validés')}</td>
						<td class="nombre">{fmtNombre(arrivants.valides)}</td>
					</tr>
					<tr>
						<td>{$t('Revenus sous {n} jours', { n: fmtNombre(arrivants.fenetre_jours) })}</td>
						<td class="nombre">{fmtNombre(arrivants.revenus)}</td>
					</tr>
					<tr>
						<td>{$t('Jamais revenus')}</td>
						<td class="nombre">{fmtNombre(arrivants.jamais_revenus)}</td>
					</tr>
					<tr>
						<td>{$t('Délai pas encore écoulé')}</td>
						<td class="nombre">{fmtNombre(arrivants.en_attente)}</td>
					</tr>
					<tr class="taux">
						<td>{$t('Taux de retour')}</td>
						<td class="nombre">
							{fmtPourcent(arrivants.taux)}
						</td>
					</tr>
				</tbody>
			</table>
		</div>
	</PanneauTelemetrie>

	<svelte:fragment slot="pied">
		<p>
			{$t(
				'Un compte est dormant quand ni sa dernière visite ni sa validation n’ont moins de 60 (ou 90) jours : un arrivant de la semaine ne l’est pas. Un arrivant est revenu s’il a ouvert une page dans les {n} jours suivant sa validation ; le taux ne compte que ceux dont le délai est écoulé ou qui sont déjà revenus.',
				{ n: fmtNombre(arrivants.fenetre_jours) },
			)}
			{#if retour.refus}
				{$tn(
					'{n} compte n’a pas donné son accord à la mesure d’audience : exclu du calcul.',
					'{n} comptes n’ont pas donné leur accord à la mesure d’audience : exclus du calcul.',
					retour.refus,
					{ n: fmtNombre(retour.refus) },
				)}
			{/if}
		</p>
	</svelte:fragment>
</PanneauTelemetrie>

<style>
	.taux > td {
		font-weight: 700;
	}
</style>
