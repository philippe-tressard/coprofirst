<!--
  Les BADGES ET TÉLÉCOMMANDES d'une fiche du conseil (#3780) — la vue du parc
  (`AccesAdminOut`), sans ses gestes : qui l'a en main (`PorteurAcces`, la cellule du
  parc), ce qu'il ouvre, son état, et la note que le conseil y a laissée. Sur sa propre
  fiche (`soi`, #4026), la note est celle que le conseil ADRESSE à l'occupant.
-->
<script lang="ts">
	import type { AccesDeMaFiche, AccesFiche } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import PorteurAcces from '#lib/components/PorteurAcces.svelte';
	import { t } from '#lib/i18n/index.ts';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';

	type DuConseil = 'commentaire' | 'exception_cs' | 'porteur_sans_compte' | 'prestataire_id';
	export let acces: (AccesDeMaFiche & Partial<Pick<AccesFiche, DuConseil>>)[];
	export let soi = false;
	import LienLot from './LienLot.svelte';
	import PersonnesFiche from './PersonnesFiche.svelte';
	import TableFiche from './TableFiche.svelte';
</script>

<TableFiche vide={acces.length === 0} messageVide={$t('Aucun badge ni télécommande.')}>
	<svelte:fragment slot="entetes">
		<th>{$t('Type')}</th>
		<th>{$t('Code')}</th>
		<th>{$t('Lot')}</th>
		<th>{$t('Porteur')}</th>
		<th>{$t('Accès')}</th>
		<th>{$t('Statut')}</th>
		<th>{$t('Note du conseil syndical')}</th>
	</svelte:fragment>
	{#each acces as a (`${a.type_acces}-${a.id}`)}
		<tr>
			<td>{a.type_libelle}</td>
			<td class="code">{a.code}</td>
			<td><LienLot id={a.lot_id} nom={a.lot_libelle} {soi} /></td>
			<td>
				<PorteurAcces acces={a}>
					{#if a.porteurs.length}
						<PersonnesFiche personnes={a.porteurs} />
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
			<td class="note">{(soi ? a.note_occupant : a.commentaire) ?? ''}</td>
		</tr>
	{/each}
</TableFiche>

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
