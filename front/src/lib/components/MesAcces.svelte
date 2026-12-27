<!--
  **Mes badges** — une section de l'écran Accès & sécurité, rendue deux fois :
  une pour les vigiks, une pour les télécommandes.

  ## 🔴 Pourquoi ce composant (#805, 06/09/2026)

  Les deux sections étaient écrites **à l'identique**, à quatre mots près : le
  titre, le nom du tableau, le libellé du vide, et le `'vigik'` / `'tc'` passé
  aux deux gestes. Quarante lignes en double — table, colonnes, en-têtes, bouton
  « Signaler perdu » conditionné au statut, bouton de suppression conditionné au
  droit.

  ⚠️ Elles n'avaient PAS encore divergé, et c'est justement le moment où l'on
  factorise : après, il faut d'abord décider laquelle des deux a raison. C'est ce
  qui a coûté deux jours sur les libellés de rôles, le matin même (#801).

  ## Ce qui reste chez le parent, et pourquoi

  Le geste — signaler perdu — parle à l'API et recharge la liste. Il reste un
  callback : un seul endroit parle au serveur, et le composant ne connaît ni les
  routes ni le type d'objet qu'il rend. C'est le même contrat que
  `ListeAnnonces` et `ListeIdees`.

  ## 🔴 La poubelle est partie le 15/09/2026, et c'est de fond

  > « sur la page Mes lots & accès : enlève la poubelle. Un résident ne peut pas
  >   supprimer un accès, il peut juste signaler qu'il a perdu. »

  Le geste détruisait la ligne. Or **le badge existe toujours** — il est dans une
  poche, un tiroir, ou perdu : le parc cessait de pouvoir dire qu'il circule.
  C'est la règle déjà déployée partout (`ux-patterns` §8) : archiver sur la vue
  principale, supprimer réservé à l'admin — qui le fait, lui, sur l'écran du parc.

  ⚠️ Les **routes** ont été retirées avec le bouton (`routers/acces/resident`) :
  masquer un geste sans le fermer le laisse accessible à qui appelle l'API.

  ## La colonne « Accès », demandée le même jour

  > « ajouter la colonne Accès, de celle du CS / Badges & télécommandes »

  Le même `BadgePerimetre` que l'écran du conseil syndical, sur la même donnée :
  un porteur voit désormais ce que son badge ouvre. Une seconde mise en forme du
  même objet aurait été la divergence de demain.

  ## La condition d'affichage vient du parent, elle aussi

  `{#if vigiks.length > 0 || statut !== 'locataire'}` — un locataire qui n'a
  aucun badge ne voit pas la section vide, un copropriétaire si (il peut en
  déclarer un). Cette règle est écrite **une fois** dans le parent, pour les deux
  sections : la porter ici obligerait à lui passer le statut, alors qu'elle ne
  parle pas du tableau mais de la place qu'il occupe dans l'écran.

  ## Le lot, la note du conseil, « Chez le locataire », la date (21/12/2026)

  > « pour les vigiks, peux tu afficher aussi le champ commentaire coté utilisateur »

  Le commentaire du conseil reste à lui seul — ce qui y est écrit l'a été pour lui. La
  demande est servie par un SECOND texte, la note pour l'occupant (`note_occupant`), sur
  sa ligne, par le composant qui rend le commentaire chez le conseil (`LigneNoteAcces`).
  La colonne « Lot » est celle du parc ; la date de la dernière modification se montre
  sans son auteur, qui reste au conseil. « Chez le locataire » ne se dit qu'à qui n'est
  pas ce locataire : le parent le décide (`montrerRemise`), le composant ne lit aucun rôle.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import ConfierBadge from '#lib/components/ConfierBadge.svelte';
	import LigneNoteAcces from '#lib/components/LigneNoteAcces.svelte';
	import MentionPersonneExterieure from '#lib/components/MentionPersonneExterieure.svelte';
	import type { AccesPorteur } from '#lib/api/acces.ts';
	import { statutAccesBadge, statutAccesLabel } from '#lib/types-acces.ts';
	import { t } from '#lib/i18n/index.ts';
	import { fmtDateShort, fmtDatetime } from '#lib/date.ts';

	/** « Badges d'accès (Vigik) » ou « Télécommandes de parking ». */
	export let titre: string;
	/** Ce qu'on affiche quand la personne n'en a aucun. */
	export let messageVide: string;
	export let items: AccesPorteur[] = [];
	/** `vigik` ou `telecommande` : la route du geste « Confier » (#3777) le lit. */
	export let typeCle: string;
	/** Dire « Chez le locataire » sur un badge remis : vrai pour le copropriétaire, faux
	 *  pour le locataire lui-même, chez qui tous ses badges le sont. */
	export let montrerRemise = false;

	export let onSignalerPerdu: (id: number) => void;
	/** Après un geste qui change le badge (le confier, le reprendre) : la liste se relit. */
	export let onModifie: () => Promise<void>;

	//  Un seul formulaire « Confier » ouvert à la fois, sous la ligne de son badge.
	let ouvertId: number | null = null;
	const NB_COLONNES = 5;
	//  Confier : le serveur le permet (`peut_confier`) à un badge qu'on a en main.
	const confiable = (a: AccesPorteur) =>
		a.peut_confier && a.statut !== 'perdu' && !a.chez_locataire;
</script>

<section class="card mes-acces-carte">
	<div class="section-header">
		<h2 class="section-title">{titre}</h2>
	</div>
	{#if items.length === 0}
		<p class="mes-acces-vide">{messageVide}</p>
	{:else}
		<div class="table-wrap">
			<table class="table table-acces">
				<colgroup>
					<col class="col-1" /><col class="col-lot" /><col class="col-2" /><col /><col
						class="col-4"
					/>
				</colgroup>
				<thead>
					<tr>
						<th>{$t('Code')}</th><th>{$t('Lot')}</th><th>{$t('Statut')}</th><th>
							{$t('Accès')}
						</th><th>
							{$t('Actions')}
						</th>
					</tr>
				</thead>
				<tbody>
					{#each items as item (item.id)}
						{@const note = item.note_occupant?.trim() ?? ''}
						<tr class:mes-acces-suivie={!!note}>
							<td>
								<span class="mes-acces-code">{item.code}</span>
								{#if montrerRemise && item.chez_locataire}
									<span class="badge badge-blue mes-acces-pastille">
										{$t('Chez le locataire')}
									</span>
								{/if}
								<MentionPersonneExterieure personne={item.personne_exterieure} />
							</td>
							<td>{item.lot_libelle ?? '—'}</td>
							<td>
								<Badge teinte={statutAccesBadge(item.statut)}>
									{$t(statutAccesLabel(item.statut))}
								</Badge>
								<!--  La dernière modification, sans son auteur : il reste au conseil. -->
								{#if item.modifie_le}
									<time
										class="mes-acces-date"
										datetime={item.modifie_le}
										title={fmtDatetime(item.modifie_le)}
									>
										{$t('Modifié le {date}', { date: fmtDateShort(item.modifie_le) })}
									</time>
								{/if}
							</td>
							<!--  🔹 Le MÊME composant que l'écran du conseil syndical : ce que
							      le badge ouvre se lit d'une seule façon sur tout le site. -->
							<td>
								<BadgePerimetre libelle={item.perimetre_libelle}>
									<span class="mes-acces-vide">—</span>
								</BadgePerimetre>
							</td>
							<td>
								<div class="mes-acces-actions">
									{#if item.statut === 'actif'}
										<button
											class="btn btn-sm btn-outline"
											title={$t('Passer cet accès au statut « Perdu »')}
											on:click={() => onSignalerPerdu(item.id)}
										>
											{$t('Signaler perdu')}
										</button>
									{/if}
									{#if confiable(item) && ouvertId !== item.id}
										<ConfierBadge
											{typeCle}
											{item}
											{onModifie}
											onOuvrir={() => (ouvertId = item.id)}
										/>
									{/if}
								</div>
							</td>
						</tr>
						{#if note}
							<LigneNoteAcces
								colonnes={NB_COLONNES}
								symbole="📝"
								libelle={$t('Note du conseil syndical :')}
								libelleVisible
								texte={note}
							/>
						{/if}
						{#if ouvertId === item.id}
							<tr>
								<td colspan={NB_COLONNES}>
									<ConfierBadge
										{typeCle}
										{item}
										{onModifie}
										formulaire
										onFermer={() => (ouvertId = null)}
									/>
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</section>

<style>
	/*  `.section` n'est pas globale : elle vit dans l'écran hôte, scopée à lui.
	    L'employer ici aurait rendu la carte sans son cadre (`standards/02` §4 ter,
	    et `lint:classes-nues` le refuse). */
	.mes-acces-carte {
		padding: 1.25rem;
	}
	.mes-acces-carte + :global(.mes-acces-carte) {
		margin-top: 1rem;
	}
	.mes-acces-vide {
		color: var(--color-text-muted);
		font-size: var(--fs-base);
	}
	.mes-acces-code {
		font-family: monospace;
	}
	.mes-acces-actions {
		display: flex;
		gap: 0.35rem;
		flex-wrap: wrap;
	}
	/*  Une largeur minimale : sur un téléphone, les cellules ne reviennent pas à la ligne
	    (`normes.css`), et cinq colonnes tenues à la largeur de l'écran se chevauchaient.
	    Le tableau DÉFILE dans son cadre, comme celui du parc ; la note, elle, se tient à
	    la largeur visible (`LigneNoteAcces`). */
	.table-acces {
		table-layout: fixed;
		width: 100%;
		min-width: 42rem;
	}
	/*  Le conteneur que `LigneNoteAcces` mesure (`100cqi`) : sur un téléphone, le
	    tableau défile, et la note se tient à la largeur visible. */
	.table-wrap {
		container-type: inline-size;
	}
	/*  Le badge suivi de sa note perd son filet : les deux lignes font un bloc. */
	.mes-acces-suivie > td {
		border-bottom: 0;
	}
	/*  Sous le code, sur sa ligne : collée à lui, elle débordait sur la colonne du lot
	    dès que la cellule ne revient pas à la ligne (téléphone). */
	.mes-acces-pastille {
		display: block;
		width: fit-content;
		margin-top: 0.2rem;
		font-size: var(--fs-2xs);
	}
	.mes-acces-date {
		display: block;
		margin-top: 0.2rem;
		color: var(--color-text-muted);
		font-size: var(--fs-xs);
	}
	.col-1 {
		width: 22%;
	}
	.col-lot {
		width: 18%;
	}
	.col-2 {
		width: 8rem;
	}
	.col-4 {
		width: 9rem;
	}
</style>
