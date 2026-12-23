<!--
  Espace CS › Fiches — **la recherche à filtres combinés** (#3780, arbitré le 20/12/2026).

  On cherche des PERSONNES ou des LOTS, et les filtres se cumulent (ET) : bâtiment, étage,
  nature du lot, lien, bail en cours, badge, « à vérifier ». Chaque ligne ouvre la fiche
  de la personne ou du lot. Une personne SANS compte (le locataire d'un bail, le
  copropriétaire que seul le fichier des lots nomme) se trouve aussi, une fois, ses lots
  réunis (#3921) : sa ligne mène à SA fiche (#3972).

  ## L'adresse fait foi

  Les filtres se lisent dans l'adresse (`?objet=lots&batiment=2&bail=true`) : une
  recherche se copie, se rejoue, et « Précédent » y ramène depuis une fiche. Une pastille
  choisie CHANGE l'adresse, jamais l'inverse en boucle — le motif d'`OngletImports`.

  Le texte tapé, lui, filtre la liste REÇUE (`contientTousLesMots`, sans accents) : le
  serveur ne lit pas ce qu'on tape, et aucune frappe ne part sur le réseau.

  ⚠️ Écart assumé avec la maquette : ses listes déroulantes natives sont ici les pastilles
  du site (`PastilleDeroulante`, `ChoixPastilles`), et son tableau une liste bordée, qui
  tient sans défilement sur un téléphone.
-->
<script lang="ts">
	import { goto } from '$app/navigation';
	import { fiches, type CriteresFiches, type ResultatRecherche } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import PastilleDeroulante from '#lib/components/PastilleDeroulante.svelte';
	import ReglagesListe from '#lib/components/ReglagesListe.svelte';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t, tn } from '#lib/i18n/index.ts';
	import { versFiche } from '#lib/fiches.ts';
	import { lieu } from '#lib/lieu.svelte.ts';
	import { TYPES_LIEN } from '#lib/liens-lot.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { contientTousLesMots } from '#lib/texte.ts';
	import { fmtNombre } from '#lib/utils.ts';

	/** Les filtres, dans l'ordre de l'écran — les noms des paramètres de la route. */
	const FILTRES = ['batiment', 'etage', 'nature', 'lien', 'bail', 'badge', 'a_verifier'] as const;
	type Filtre = (typeof FILTRES)[number];
	type Choix = Record<Filtre, string> & { objet: CriteresFiches['objet'] };

	function lire(params: Pick<URLSearchParams, 'get'>): Choix {
		const filtres = Object.fromEntries(FILTRES.map((f) => [f, params.get(f) ?? ''])) as Record<
			Filtre,
			string
		>;
		return { ...filtres, objet: params.get('objet') === 'lots' ? 'lots' : 'personnes' };
	}

	/** L'adresse d'une recherche — les filtres non vides, rien d'autre. */
	function adresseDe(c: Choix): string {
		const params = new URLSearchParams();
		if (c.objet === 'lots') params.set('objet', 'lots');
		for (const f of FILTRES) if (c[f]) params.set(f, c[f]);
		const suite = params.toString();
		return suite ? `${$lieu.url.pathname}?${suite}` : $lieu.url.pathname;
	}

	//  L'adresse fait foi : un Précédent la change, les pastilles suivent.
	$: demande = lire($lieu.url.searchParams);
	let choix: Choix = lire(new URLSearchParams());
	$: choix = { ...demande };
	$: cle = JSON.stringify(demande);
	//  Une pastille choisie change l'adresse — `demande` seul recharge la liste.
	$: if (JSON.stringify(choix) !== cle) goto(adresseDe(choix), { reset: false });

	let resultat: ResultatRecherche | null = null;
	let chargement = true;
	let erreur = '';
	let recherche = '';
	let rang = 0;

	async function charger(criteres: Choix) {
		//  Deux filtres changés coup sur coup : seule la dernière réponse s'affiche.
		const tour = ++rang;
		chargement = true;
		erreur = '';
		try {
			const recu = await fiches.rechercher(criteres);
			if (tour === rang) resultat = recu;
		} catch (e) {
			if (tour === rang) erreur = messageErreur(e, $t('Chargement impossible'));
		} finally {
			if (tour === rang) chargement = false;
		}
	}
	$: charger(JSON.parse(cle) as Choix);

	$: lignes = (resultat?.lignes ?? []).filter((l) =>
		contientTousLesMots([l.titre, l.sous_titre, ...l.liens], recherche),
	);
	$: filtre = FILTRES.some((f) => demande[f]);
	const versOptions = (liste: { valeur: string; libelle: string }[] = []) =>
		liste.map((c) => ({ val: c.valeur, label: c.libelle }));
	const OUI_NON = (oui: string, non: string) => [
		{ val: 'true', label: oui },
		{ val: 'false', label: non },
	];
</script>

<ReglagesListe>
	<ChampRecherche
		id="fiches-recherche"
		bind:valeur={recherche}
		placeholder={$t('Mercier, 214, bâtiment 2…')}
		dans={$t('nom, lot et situation')}
	/>
	<ChoixPastilles
		options={[
			{ val: 'personnes', label: $t('Personnes') },
			{ val: 'lots', label: $t('Lots') },
		]}
		bind:valeur={choix.objet}
		tous={false}
		compte={lignes.length}
		libelle={$t('Chercher')}
		libelleDevant
	/>
	<span class="libelle-groupe libelle-devant" aria-hidden="true">{$t('Où')}</span>
	<div class="rangee-filtres">
		<PastilleDeroulante
			options={versOptions(resultat?.filtres.batiments)}
			bind:valeur={choix.batiment}
			tous={$t('Tous les bâtiments')}
			libelle={$t('Filtrer par bâtiment')}
		/>
		<PastilleDeroulante
			options={versOptions(resultat?.filtres.etages)}
			bind:valeur={choix.etage}
			tous={$t('Tous les étages')}
			libelle={$t('Filtrer par étage')}
		/>
		<PastilleDeroulante
			options={versOptions(resultat?.filtres.natures)}
			bind:valeur={choix.nature}
			tous={$t('Toutes les natures de lot')}
			libelle={$t('Filtrer par nature de lot')}
		/>
	</div>
	<span class="libelle-groupe libelle-devant" aria-hidden="true">{$t('Situation')}</span>
	<div class="rangee-filtres">
		<PastilleDeroulante
			options={TYPES_LIEN.map((l) => ({ val: l.value, label: $t(l.libelle) }))}
			bind:valeur={choix.lien}
			tous={$t('Tous les liens')}
			libelle={$t('Filtrer par lien au lot')}
		/>
		<PastilleDeroulante
			options={OUI_NON($t('Bail en cours'), $t('Sans bail en cours'))}
			bind:valeur={choix.bail}
			tous={$t('Avec ou sans bail')}
			libelle={$t('Filtrer par bail')}
		/>
		<PastilleDeroulante
			options={OUI_NON($t('Avec badge ou télécommande'), $t('Sans badge ni télécommande'))}
			bind:valeur={choix.badge}
			tous={$t('Avec ou sans badge')}
			libelle={$t('Filtrer par badge ou télécommande')}
		/>
		<PastilleDeroulante
			options={[{ val: 'true', label: $t('À vérifier seulement') }]}
			bind:valeur={choix.a_verifier}
			tous={$t('À vérifier ou non')}
			libelle={$t('Filtrer ce qui est à vérifier')}
		/>
		{#if filtre}
			<a class="effacer" href={adresseDe({ ...lire(new URLSearchParams()), objet: demande.objet })}>
				{$t('Tout effacer')}
			</a>
		{/if}
	</div>
</ReglagesListe>

<EtatListe
	{chargement}
	{erreur}
	vide={lignes.length === 0}
	titreErreur={$t('Impossible d’afficher les fiches')}
	titreVide={demande.objet === 'lots' ? $t('Aucun lot') : $t('Aucune personne')}
	messageVide={$t('Rien ne correspond à ces filtres : élargissez la recherche.')}
>
	<ul class="resultats liste-bordee" aria-label={$t('Fiches trouvées')}>
		{#each lignes as l (`${l.type}-${l.id}-${l.titre}`)}
			<li>
				<a
					class="resultat"
					href={l.fiche_sans_compte
						? versFiche($lieu.url, 'sans-compte', l.fiche_sans_compte)
						: versFiche($lieu.url, l.type, l.id)}
				>
					<span class="titre">
						{l.titre}
						{#if l.sans_compte}
							<span class="badge badge-gray">{$t('Sans compte')}</span>
						{/if}
						{#if l.nb_a_verifier}
							<span class="badge badge-orange">
								{$t('{n} à vérifier', { n: fmtNombre(l.nb_a_verifier) })}
							</span>
						{/if}
					</span>
					{#if l.sous_titre && !l.sans_compte}
						<span class="precision">{l.sous_titre}</span>
					{/if}
					{#if l.liens.length}
						<span class="precision">{l.liens.join(SEPARATEUR.point)}</span>
					{/if}
				</a>
			</li>
		{/each}
	</ul>
	<p class="compte">
		{#if demande.objet === 'lots'}
			{$tn('{n} lot', '{n} lots', lignes.length)}
		{:else}
			{$tn('{n} personne', '{n} personnes', lignes.length)}
		{/if}
	</p>
</EtatListe>

<style>
	.rangee-filtres {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.4rem;
	}
	.effacer {
		font-size: var(--fs-sm);
		color: var(--color-primary);
	}
	.resultats {
		margin: 1rem 0 0;
	}
	/*  La ligne entière mène à la fiche, à hauteur de pouce (`standards/11` §10). */
	.resultat {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		min-height: 44px;
		padding: 0.55rem 0.75rem;
		color: inherit;
		text-decoration: none;
	}
	.resultat:focus-visible {
		outline: 2px solid var(--color-primary);
		outline-offset: -2px;
	}
	.titre {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.3rem 0.5rem;
		font-weight: 600;
		overflow-wrap: anywhere;
	}
	.precision {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		overflow-wrap: anywhere;
	}
	.compte {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin: 0.5rem 0 0;
		text-align: right;
	}
	@media (hover: hover) and (pointer: fine) {
		.resultat:hover {
			background: var(--color-bg);
		}
	}
</style>
