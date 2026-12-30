<!--
  **La fiche d'une personne**, telle que le conseil syndical la lit (#3780, maquette A) :
  neuf sections, du plus stable (qui elle est, ses lots) à ce qui demande un geste (« À
  vérifier »). Rendu PUR : la fiche arrive assemblée par le serveur
  (`routers/admin/fiches_assemblage.fiche_personne`), libellés compris.

  Ce qu'elle ne montre JAMAIS, parce que le serveur ne le sert pas : le sens d'un vote,
  un mot de passe, une session, une préférence d'affichage, la télémétrie.

  La même, lue par la personne elle-même (`MaFiche`, « Mes lots & accès › Ma fiche », #4026) :
  le serveur en a ôté « À vérifier », ce que le conseil se dit et les coordonnées des autres ;
  l'écran, les liens vers des fiches qui ne lui sont pas ouvertes (`soi`).
-->
<script lang="ts">
	import {
		fiches,
		type DelegationDeMaFiche,
		type DelegationFiche,
		type FichePersonne,
		type MaFiche,
	} from '#lib/api/index.ts';
	import Badge from '#lib/components/Badge.svelte';
	import BadgeStatutCompte from '#lib/components/BadgeStatutCompte.svelte';
	import { fmtDate, fmtDatetime } from '#lib/date.ts';
	import { adresseDemande } from '#lib/demandes-acces.ts';
	import { sectionsDeLaPersonne, type SectionDeFiche } from '#lib/fiches.ts';
	import { t } from '#lib/i18n/index.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { fmtNombre } from '#lib/utils.ts';
	import { questionsDe } from '#lib/arrivee-declaree.ts';
	import CadreFiche from './CadreFiche.svelte';
	import ChampsFiche from './ChampsFiche.svelte';
	import LotsDuNomARattacher from './LotsDuNomARattacher.svelte';
	import PersonneFiche from './PersonneFiche.svelte';
	import SectionArrivee from './SectionArrivee.svelte';
	import SectionFiche from './SectionFiche.svelte';
	import SectionsLotsEtBaux from './SectionsLotsEtBaux.svelte';
	import TableAccesFiche from './TableAccesFiche.svelte';
	import TableAffairesFiche from './TableAffairesFiche.svelte';
	import TableMandatsFiche from './TableMandatsFiche.svelte';
	import TableParticipationFiche from './TableParticipationFiche.svelte';

	export let fiche: FichePersonne | MaFiche;
	/** Un geste du conseil a changé les lots : relire la fiche. */
	export let onChange: () => void = () => {};

	$: aVerifier = 'a_verifier' in fiche ? fiche.a_verifier : null;
	$: soi = aVerifier === null;
	let delegations: (DelegationDeMaFiche &
		Partial<Pick<DelegationFiche, 'mandant_id' | 'aidant_id'>>)[];
	$: delegations = fiche.delegations;
	$: c = fiche.compte;
	$: p = fiche.participation;
	//  Ce qu'elle a déclaré se lit du conseil seul ; elle-même l'a dans son profil (#4130).
	$: avecArrivee = !soi && !questionsDe(c.statut).aucune;
	let sections: SectionDeFiche[];
	$: sections = [
		...sectionsDeLaPersonne(fiche, $t),
		...(avecArrivee ? [{ code: 'arrivee', titre: $t('Arrivée ou achat') }] : []),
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
	urlPdf={soi ? fiches.urlPdfMaFiche() : fiches.urlPdfPersonne(c.id)}
	{sections}
	{aVerifier}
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

	<SectionsLotsEtBaux {fiche} {sections} {soi}>
		{#if !soi && c.actif}
			{#key c.id}<LotsDuNomARattacher compteId={c.id} onRattaches={onChange} />{/key}
		{/if}
	</SectionsLotsEtBaux>

	{#if avecArrivee}
		<SectionFiche {sections} code="arrivee">
			{#key c.id}<SectionArrivee compteId={c.id} statut={c.statut} actif={c.actif} />{/key}
		</SectionFiche>
	{/if}

	<SectionFiche {sections} code="mandats">
		<TableMandatsFiche mandats={fiche.mandats} {soi} />
		<TableFiche vide={delegations.length === 0} messageVide={$t('Aucune délégation.')} suite>
			<svelte:fragment slot="entetes">
				<th>{$t('Personne aidée')}</th>
				<th>{$t('Aidant')}</th>
				<th>{$t('Période')}</th>
				<th>{$t('État')}</th>
			</svelte:fragment>
			{#each delegations as d (d.id)}
				<tr>
					<td><PersonneFiche personne={{ id: d.mandant_id, nom: d.mandant_nom }} /></td>
					<td><PersonneFiche personne={{ id: d.aidant_id, nom: d.aidant_nom }} /></td>
					<td>{fmtDate(d.date_debut)}{SEPARATEUR.fleche}{fmtDate(d.date_fin)}</td>
					<td>{d.statut_libelle}</td>
				</tr>
			{/each}
		</TableFiche>
	</SectionFiche>

	<SectionFiche {sections} code="acces">
		<TableAccesFiche acces={fiche.acces} {soi} />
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
				<dt>{$t('Demandes de badge')}</dt>
				<dd>
					{#each fiche.commandes as cmd (cmd.id)}
						<div>
							{fmtNombre(cmd.quantite)} × {cmd.type_libelle}{SEPARATEUR.tiret}{cmd.lot_nom}
							<span class="muted">({fmtDate(cmd.cree_le)})</span>
							{#if cmd.etape}
								<div>
									{$t('Étape {rang} sur {total}', {
										rang: fmtNombre(cmd.rang),
										total: fmtNombre(cmd.total),
									})}
									{#if !soi}
										<a class="btn btn-sm btn-outline" href={adresseDemande(cmd.id)}>
											{$t('Traiter')}
										</a>
									{/if}
								</div>
							{/if}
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
