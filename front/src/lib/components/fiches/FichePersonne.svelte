<!--
  **La fiche d'une personne**, telle que le conseil syndical la lit (#3780, maquette A) :
  neuf sections, du plus stable (qui elle est, ses lots) à ce qui demande un geste (« À
  vérifier »). Rendu PUR : la fiche arrive assemblée par le serveur
  (`routers/admin/fiches_assemblage.fiche_personne`), libellés compris.

  Ce qu'elle ne montre JAMAIS, parce que le serveur ne le sert pas : le sens d'un vote,
  un mot de passe, une session, une préférence d'affichage, la télémétrie.
-->
<script lang="ts">
	import { fiches, type FichePersonne } from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BadgeStatutCompte from '#lib/components/BadgeStatutCompte.svelte';
	import ConstatsLots from '#lib/components/ConstatsLots.svelte';
	import { fmtDate, fmtDatetime } from '#lib/date.ts';
	import { versFiche, type SectionDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import CadreFiche from './CadreFiche.svelte';
	import ChampsFiche from './ChampsFiche.svelte';
	import PersonneFiche from './PersonneFiche.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import TableAccesFiche from './TableAccesFiche.svelte';
	import TableAffairesFiche from './TableAffairesFiche.svelte';
	import TableBauxFiche from './TableBauxFiche.svelte';
	import TableMandatsFiche from './TableMandatsFiche.svelte';

	export let fiche: FichePersonne;

	$: c = fiche.compte;
	$: p = fiche.participation;
	let sections: SectionDeFiche[];
	$: sections = [
		{ code: 'identite', titre: $t('Identité et contact') },
		{ code: 'lots', titre: $t('Lots et liens'), compte: fiche.lots.length },
		{ code: 'baux', titre: $t('Baux'), compte: fiche.baux.length },
		{
			code: 'mandats',
			titre: $t('Mandats et délégations'),
			compte: fiche.mandats.length + fiche.delegations.length,
		},
		{ code: 'acces', titre: $t('Badges et télécommandes'), compte: fiche.acces.length },
		{ code: 'dossiers', titre: $t('Dossiers'), compte: fiche.affaires.length },
		{ code: 'participation', titre: $t('Participation') },
		{ code: 'compte', titre: $t('Compte') },
		{ code: 'a-verifier', titre: $t('À vérifier'), compte: fiche.a_verifier.length },
	];
	$: habite = [c.batiment_nom, c.etage_libelle].filter(Boolean).join(SEPARATEUR.point);
	$: societe = [c.societe, c.fonction].filter(Boolean).join(SEPARATEUR.tiret);
</script>

<CadreFiche
	type="personne"
	id={c.id}
	titre={c.nom_affiche}
	urlPdf={fiches.urlPdfPersonne(c.id)}
	{sections}
>
	<svelte:fragment slot="pastilles">
		<BadgeStatutCompte statut={c.statut} />
		<Badge teinte={c.actif ? 'badge-green' : 'badge-gray'}>
			{c.actif ? $t('Compte actif') : $t('Compte inactif')}
		</Badge>
		{#each c.roles_libelles as role (role)}
			<Badge teinte="badge-blue">{role}</Badge>
		{/each}
		{#if fiche.a_verifier.length}
			<Badge teinte="badge-orange">
				{$t('{n} à vérifier', { n: fiche.a_verifier.length })}
			</Badge>
		{/if}
	</svelte:fragment>

	<SectionFiche {sections} code="identite">
		<ChampsFiche>
			<dt>{$t('Profil')}</dt>
			<dd>{c.statut_libelle}</dd>
			<dt>{$t('Courriel')}</dt>
			<dd><a href="mailto:{c.email}">{c.email}</a></dd>
			{#if c.telephone}
				<dt>{$t('Téléphone')}</dt>
				<dd><a href="tel:{c.telephone}">{c.telephone}</a></dd>
			{/if}
			{#if societe}
				<dt>{$t('Société')}</dt>
				<dd>{societe}</dd>
			{/if}
			{#if habite}
				<dt>{$t('Habite')}</dt>
				<dd>{habite}</dd>
			{/if}
			{#if c.nom_proprietaire}
				<dt>{$t('Propriétaire déclaré')}</dt>
				<dd>{c.nom_proprietaire}</dd>
			{/if}
		</ChampsFiche>
	</SectionFiche>

	<SectionFiche {sections} code="lots">
		{#if fiche.lots.length === 0}
			<p class="muted">{$t('Aucun lot rattaché.')}</p>
		{:else}
			<div class="table-wrap">
				<table class="table">
					<thead>
						<tr>
							<th>{$t('Lot')}</th>
							<th>{$t('Nature')}</th>
							<th>{$t('Situation')}</th>
							<th>{$t('Lien')}</th>
							<th>{$t('Occupant')}</th>
						</tr>
					</thead>
					<tbody>
						{#each fiche.lots as lot (lot.id)}
							<tr>
								<td><a href={versFiche($lieu.url, 'lot', lot.id)}>{lot.nom_du_lot}</a></td>
								<td>{lot.libelle_type_complet}</td>
								<td>
									{[lot.batiment_nom, lot.etage_libelle_complet]
										.filter(Boolean)
										.join(SEPARATEUR.point)}
								</td>
								<td>{lot.type_lien_libelle}</td>
								<td>
									{#if lot.occupant}<PersonneFiche personne={lot.occupant} />{/if}
								</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</SectionFiche>

	<SectionFiche {sections} code="baux">
		<TableBauxFiche baux={fiche.baux} />
	</SectionFiche>

	<SectionFiche {sections} code="mandats">
		<TableMandatsFiche mandats={fiche.mandats} />
		{#if fiche.delegations.length === 0}
			<p class="muted suite">{$t('Aucune délégation.')}</p>
		{:else}
			<div class="table-wrap suite">
				<table class="table">
					<thead>
						<tr>
							<th>{$t('Personne aidée')}</th>
							<th>{$t('Aidant')}</th>
							<th>{$t('Période')}</th>
							<th>{$t('État')}</th>
						</tr>
					</thead>
					<tbody>
						{#each fiche.delegations as d (d.id)}
							<tr>
								<td>
									{#if d.mandant_id === c.id}
										{d.mandant_nom}
									{:else}
										<a href={versFiche($lieu.url, 'personne', d.mandant_id)}>{d.mandant_nom}</a>
									{/if}
								</td>
								<td>
									{#if d.aidant_id === c.id}
										{d.aidant_nom}
									{:else}
										<a href={versFiche($lieu.url, 'personne', d.aidant_id)}>{d.aidant_nom}</a>
									{/if}
								</td>
								<td>{fmtDate(d.date_debut)}{SEPARATEUR.fleche}{fmtDate(d.date_fin)}</td>
								<td>{d.statut_libelle}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</SectionFiche>

	<SectionFiche {sections} code="acces">
		<TableAccesFiche acces={fiche.acces} lecteurDe={c.id} />
	</SectionFiche>

	<SectionFiche {sections} code="dossiers">
		<TableAffairesFiche affaires={fiche.affaires} />
	</SectionFiche>

	<SectionFiche {sections} code="participation">
		<ChampsFiche>
			<dt>{$t('Sondages auxquels la personne a voté')}</dt>
			<dd>{fmtNombre(p.sondages_votes)}</dd>
			<dt>{$t('Idées proposées')}</dt>
			<dd>{fmtNombre(p.idees)}</dd>
			<dt>{$t('Petites annonces')}</dt>
			<dd>{fmtNombre(p.annonces)}</dd>
			<dt>{$t('Communauté')}</dt>
			<dd>
				{#if c.communaute_exclusion === 'definitif'}
					{$t('Exclusion définitive')}
				{:else if c.communaute_exclusion === 'probatoire'}
					{$t('Suspension jusqu’au {date}', { date: fmtDate(c.communaute_exclu_jusqu_au) })}
				{:else}
					{$t('Accès ouvert')}
				{/if}
			</dd>
		</ChampsFiche>
		<p class="muted note">{$t('Le sens des votes n’est jamais consulté.')}</p>
	</SectionFiche>

	<SectionFiche {sections} code="compte">
		<ChampsFiche>
			<dt>{$t('Créé le')}</dt>
			<dd>{fmtDate(c.cree_le)}</dd>
			<dt>{$t('Dernière connexion')}</dt>
			<dd>{c.derniere_connexion ? fmtDatetime(c.derniere_connexion) : $t('Jamais')}</dd>
			<dt>{$t('Adresse vérifiée')}</dt>
			<dd>{c.email_verifie ? $t('Oui') : $t('Non')}</dd>
			{#if c.compte_ferme_le}
				<dt>{$t('Compte fermé le')}</dt>
				<dd>{fmtDate(c.compte_ferme_le)}</dd>
			{/if}
			{#if fiche.commandes.length}
				<dt>{$t('Commandes en attente')}</dt>
				<dd>
					{#each fiche.commandes as cmd (cmd.id)}
						<div>
							{fmtNombre(cmd.quantite)} × {cmd.type_libelle}{SEPARATEUR.tiret}{cmd.lot_nom}
							<span class="muted">({fmtDate(cmd.cree_le)})</span>
						</div>
					{/each}
				</dd>
			{/if}
			{#if fiche.demande_profil_en_attente}
				<dt>{$t('Changement de profil')}</dt>
				<dd>{$t('Une demande attend le conseil syndical')}</dd>
			{/if}
		</ChampsFiche>
	</SectionFiche>

	<SectionFiche {sections} code="a-verifier">
		<ConstatsLots constats={fiche.a_verifier} videTexte={$t('Rien à vérifier.')} />
	</SectionFiche>
</CadreFiche>

<style>
	.suite {
		margin-top: 0.75rem;
	}
	.note {
		margin: 0.6rem 0 0;
		font-size: var(--fs-sm);
	}
</style>
