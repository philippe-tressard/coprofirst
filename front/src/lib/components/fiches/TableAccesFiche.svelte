<!--
  Les BADGES ET TÉLÉCOMMANDES d'une fiche du conseil (#3780) — la vue du parc
  (`AccesAdminOut`), sans ses gestes : qui l'a en main (`PorteurAcces`, la cellule du
  parc), ce qu'il ouvre, son état, et la note que le conseil y a laissée.
-->
<script lang="ts">
	import type { AccesFiche } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import PorteurAcces from '#lib/components/PorteurAcces.svelte';
	import { versFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';

	export let acces: AccesFiche[];
	/** Le compte dont on lit la fiche : son nom ne renvoie pas à lui-même. */
	export let lecteurDe: number | null = null;
</script>

{#if acces.length === 0}
	<p class="muted">{$t('Aucun badge ni télécommande.')}</p>
{:else}
	<div class="table-wrap">
		<table class="table">
			<thead>
				<tr>
					<th>{$t('Type')}</th>
					<th>{$t('Code')}</th>
					<th>{$t('Lot')}</th>
					<th>{$t('Porteur')}</th>
					<th>{$t('Accès')}</th>
					<th>{$t('Statut')}</th>
					<th>{$t('Note du conseil syndical')}</th>
				</tr>
			</thead>
			<tbody>
				{#each acces as a (`${a.type_acces}-${a.id}`)}
					<tr>
						<td>{a.type_libelle}</td>
						<td class="code">{a.code}</td>
						<td>
							{#if a.lot_id}
								<a href={versFiche($lieu.url, 'lot', a.lot_id)}>{a.lot_libelle ?? '—'}</a>
							{:else}
								{a.lot_libelle ?? '—'}
							{/if}
						</td>
						<td>
							<PorteurAcces acces={a}>
								{#if a.porteur_id && a.porteur_id !== lecteurDe}
									<a href={versFiche($lieu.url, 'personne', a.porteur_id)}>{a.porteur_nom}</a>
								{:else}
									{a.porteur_nom}
								{/if}
							</PorteurAcces>
						</td>
						<td class="acces">
							<BadgePerimetre libelle={a.perimetre_libelle}>
								<span class="muted">—</span>
							</BadgePerimetre>
							{#if a.exception_cs}
								<span class="badge badge-orange">{$t('Exception CS')}</span>
							{/if}
						</td>
						<td>
							<Badge teinte={statutAccesBadge(a.statut)} compact>
								{$t(statutAccesLabel(a.statut))}
							</Badge>
						</td>
						<td class="note">{a.commentaire ?? ''}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/if}

<style>
	.code {
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	/*  « 🔹 Bât. 1 » tient sur une ligne : coupé, le badge se lit comme deux. */
	.acces {
		white-space: nowrap;
	}
	.note {
		white-space: pre-line;
		overflow-wrap: anywhere;
	}
</style>
