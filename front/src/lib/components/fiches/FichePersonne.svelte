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
	import TableParticipationFiche from './TableParticipationFiche.svelte';

	export let fiche: FichePersonne;

	$: c = fiche.compte;
	$: p = fiche.participation;
	/** Un locataire, un occupant : à qui est le lot — la colonne ne paraît que pour lui. */
	$: avecCopro = fiche.lots.some((lot) => lot.coproprietaires.length > 0);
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
		{
			code: 'participation',
			titre: $t('Participation'),
			compte: p.sondages_votes + p.idees + p.annonces,
		},
		{ code: 'compte', titre: $t('Compte') },
	];
	$: habite = [c.batiment_nom, c.etage_libelle].filter(Boolean).join(SEPARATEUR.point);
	$: societe = [c.societe, c.fonction].filter(Boolean).join(SEPARATEUR.tiret);
	import TableFiche from './TableFiche.svelte';
</script>

<CadreFiche
	type="personne"
	id={c.id}
	titre={c.nom_affiche}
	urlPdf={fiches.urlPdfPersonne(c.id)}
	{sections}
	aVerifier={fiche.a_verifier}
>
	<svelte:fragment slot="pastilles">
		<BadgeStatutCompte statut={c.statut} />
		<Badge teinte={c.actif ? 'badge-green' : 'badge-gray'}>
			{c.actif ? $t('Compte actif') : $t('Compte inactif')}
		</Badge>
		{#each c.roles_libelles as role (role)}
			<Badge teinte="badge-blue">{role}</Badge>
		{/each}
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
		<TableFiche vide={fiche.lots.length === 0} messageVide={$t('Aucun lot rattaché.')}>
			<svelte:fragment slot="entetes">
				<th>{$t('Lot')}</th>
				<th>{$t('Nature')}</th>
				<th>{$t('Situation')}</th>
				<th>{$t('Lien')}</th>
				<th>{$t('Occupant')}</th>
				{#if avecCopro}<th>{$t('Copropriétaire')}</th>{/if}
			</svelte:fragment>
			{#each fiche.lots as lot (lot.id)}
				<tr>
					<td><a href={versFiche($lieu.url, 'lot', lot.id)}>{lot.nom_du_lot}</a></td>
					<td>{lot.libelle_type_complet}</td>
					<td>
						{[lot.batiment_nom, lot.etage_libelle_complet].filter(Boolean).join(SEPARATEUR.point)}
					</td>
					<td>{lot.type_lien_libelle}</td>
					<td>
						{#if lot.occupant}<PersonneFiche personne={lot.occupant} />{/if}
					</td>
					{#if avecCopro}
						<td>
							{#each lot.coproprietaires as copro, i (copro.id ?? copro.nom)}
								{#if i > 0}<br />{/if}<PersonneFiche personne={copro} />
							{/each}
						</td>
					{/if}
				</tr>
			{/each}
		</TableFiche>
	</SectionFiche>

	<SectionFiche {sections} code="baux">
		<TableBauxFiche baux={fiche.baux} />
	</SectionFiche>

	<SectionFiche {sections} code="mandats">
		<TableMandatsFiche mandats={fiche.mandats} />
		<TableFiche vide={fiche.delegations.length === 0} messageVide={$t('Aucune délégation.')} suite>
			<svelte:fragment slot="entetes">
				<th>{$t('Personne aidée')}</th>
				<th>{$t('Aidant')}</th>
				<th>{$t('Période')}</th>
				<th>{$t('État')}</th>
			</svelte:fragment>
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
		</TableFiche>
	</SectionFiche>

	<SectionFiche {sections} code="acces">
		<TableAccesFiche acces={fiche.acces} lecteurDe={c.id} />
	</SectionFiche>

	<SectionFiche {sections} code="dossiers">
		<TableAffairesFiche affaires={fiche.affaires} />
	</SectionFiche>

	<SectionFiche {sections} code="participation">
		<ChampsFiche>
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
		<TableParticipationFiche participation={p} />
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
</CadreFiche>

<style>
	.note {
		margin: 0.6rem 0 0;
		font-size: var(--fs-sm);
	}
</style>
