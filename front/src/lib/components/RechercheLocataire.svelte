<!--
  ASSOCIER UN COMPTE DU SITE à une saisie libre — recherche, suggestions, dissociation.

  ## Pourquoi c'est un objet à part (01/09/2026, #672)

  Extrait de `FormulaireBail` sur refus du contrôle de modularité, qui a rendu le
  fichier neuf à 553 lignes. Comme les neuf refus précédents, il désignait un
  **placement** : « qui est le locataire » est une question autonome — elle a son
  état, ses trois gestes (chercher, retenir, dissocier) et ses styles, et elle ne
  parle ni de lots, ni de dates, ni de notes.

  ⚠️ **Elle était écrite DEUX fois** avant ce lot — une dans le formulaire de
  création d'un bail, une dans celui d'édition —, avec six variables d'état en
  double et trois fonctions recopiées. Les deux copies avaient déjà divergé : les
  **suggestions** n'existaient que du côté édition. Ici, elles servent les deux.

  ## La recherche part pendant la frappe (26/12/2026, « je préfère le direct »)

  Plus de bouton : un nom dès 3 lettres, une adresse une fois entière (elle se
  compare à l'exact, et le serveur limite le nombre de recherches). La frappe ne
  RETIENT personne — on choisit dans la liste ; Entrée cherche tout de suite et
  retient le seul résultat. Sous 3 lettres, le SERVEUR ne répond qu'à un nom ou un
  prénom entier : la règle qui protège est la sienne.

  Elle ne DÉTACHE personne non plus : taper puis enregistrer garde le compte du
  bail. Il n'est lâché que si, après une recherche, l'identité est réécrite.

  ## Le contrat

  Le composant renseigne l'identifiant du compte, le nom et le prénom, et prévient
  l'hôte par `associe` — qui verrouille alors ces deux champs : ils décrivent une
  personne enregistrée, que ce formulaire n'a pas à renommer.

  🔴 L'ADRESSE n'est plus recopiée du compte (#2153) : le serveur la rend masquée,
  pour que la recherche ne soit pas l'annuaire de la résidence. Elle est reprise
  de la saisie quand on a cherché par adresse exacte — on la connaissait —, et
  sinon laissée au bailleur, qui la saisit s'il la connaît.
-->
<script lang="ts">
	import { onDestroy, onMount } from 'svelte';

	import { ApiError, bailleur as bailApi, type LocataireTrouve } from '#lib/api/index.ts';
	import ChampRecherche from '#lib/components/ChampRecherche.svelte';
	import { DELAI_FRAPPE_MS, dernierAppel } from '#lib/dernier-appel.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/** Racine des identifiants — l'hôte la fournit, il en a déjà une. */
	export let uid: string;

	/** Le compte retenu, ou `null` si l'identité est saisie à la main. */
	export let locataireId: number | null = null;
	export let nom = '';
	export let prenom = '';
	export let email = '';
	/**  Un compte est-il associé ? Lié, parce que l'hôte en dépend : il verrouille
	 *   ses champs d'identité tant que c'est vrai. */
	export let associe = false;

	//  🔴 Les SUGGESTIONS — les locataires ayant déclaré ce bailleur, proposés
	//  avant même de chercher. Elles n'existaient que dans le formulaire d'édition ;
	//  la création obligeait à taper un nom pour retrouver quelqu'un que le site
	//  connaissait déjà. Une seule écriture, donc les deux gestes en profitent — et
	//  c'est à la création qu'elles servent le plus.
	let suggestions: LocataireTrouve[] = [];
	let suggestionsChargees = false;
	let recherche = '';
	let trouve: LocataireTrouve | null = null;
	let resultats: LocataireTrouve[] = [];
	let cherchant = false;
	let rechercheFaite = false;
	/** La recherche lancée, si c'était une adresse : la seule qu'on connaisse en entier. */
	let adresseCherchee = '';
	let erreur = '';
	/** Le compte lié à la première réponse, et l'identité qui allait avec. */
	let lieAvant: { id: number | null; identite: string } | undefined;

	/** En dessous, la frappe n'interroge pas. */
	const LETTRES_MINIMUM = 3;
	const ADRESSE_ENTIERE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
	const dernier = dernierAppel();
	onDestroy(dernier.annuler);

	//  Sur le texte ÉPURÉ : une espace en plus n'est pas une nouvelle recherche.
	$: terme = recherche.trim();
	$: frappe(terme);
	$: identite = JSON.stringify([nom, prenom, email]);
	//  Identité réécrite après une recherche : le compte d'avant n'est plus le sien.
	$: if (lieAvant) locataireId = identite === lieAvant.identite ? lieAvant.id : null;

	$: associe = trouve !== null;

	onMount(async () => {
		//  Silencieux en cas d'échec : une suggestion absente n'empêche pas de
		//  chercher, et un message d'erreur pour une aide facultative serait du
		//  bruit sur un formulaire qu'on vient d'ouvrir.
		try {
			suggestions = await bailApi.locatairesSuggeres();
		} catch {
			suggestions = [];
		} finally {
			suggestionsChargees = true;
		}
	});

	function selectionner(l: LocataireTrouve, adresse = '') {
		dernier.annuler();
		cherchant = false;
		lieAvant = undefined;
		trouve = l;
		locataireId = l.id;
		email = adresse;
		nom = l.nom;
		prenom = l.prenom;
		resultats = [];
	}

	function reinitialiser() {
		lieAvant = undefined;
		trouve = null;
		locataireId = null;
		recherche = '';
		repos();
		email = '';
		nom = '';
		prenom = '';
	}

	/** Plus de recherche : rien à montrer, et le compte lié d'avant revient. */
	function repos() {
		dernier.annuler();
		cherchant = false;
		rechercheFaite = false;
		resultats = [];
		erreur = '';
	}

	function repondu() {
		cherchant = false;
		rechercheFaite = true;
		lieAvant ??= { id: locataireId, identite };
	}

	function frappe(terme: string) {
		const prete = terme.includes('@')
			? ADRESSE_ENTIERE.test(terme)
			: terme.length >= LETTRES_MINIMUM;
		if (prete) chercher(terme, DELAI_FRAPPE_MS, false);
		else repos();
	}

	function chercher(terme: string, delai: number, retenirLeSeul: boolean) {
		if (!terme) return;
		cherchant = true;
		erreur = '';
		//  L'ancienne liste ne reste pas sous une nouvelle recherche.
		resultats = [];
		const adresse = terme.includes('@') ? terme : '';
		dernier.lancer(
			() => bailApi.searchLocataire(terme),
			(rs) => {
				repondu();
				adresseCherchee = adresse;
				//  Entrée et un seul résultat : on le retient. Jamais pendant la frappe,
				//  qui changerait de personne sous le doigt.
				if (retenirLeSeul && rs.length === 1) selectionner(rs[0], adresse);
				else resultats = rs;
			},
			//  L'échec n'empêche PAS de continuer : l'identité se saisit à la main. On le
			//  dit — « aucun compte » serait faux, la limite de recherches se rencontre.
			(e) => {
				repondu();
				resultats = [];
				erreur =
					e instanceof ApiError && e.status === 429
						? $t('Trop de recherches, réessayez dans une minute')
						: $t("La recherche n'a pas abouti : {erreur}", { erreur: messageErreur(e) });
			},
			delai,
		);
	}
</script>

<fieldset class="search-locataire-box">
	<!--  🔴 « (optionnel) » EST légitime ici, et c'est déclaré dans
	      `check-champs.mjs`. La règle « l'absence de `*` suffit » vaut pour un
	      CHAMP, qui peut porter un astérisque ; un GROUPE entier facultatif n'a
	      pas cette marque, et rien d'autre ne dirait qu'on peut le laisser vide.
	      L'arbitrage est écrit — ne pas le refaire à l'envers en passant. -->
	<legend>
		{$t('Associer un compte existant')}
		<span class="optional-hint">{$t('(optionnel)')}</span>
	</legend>
	{#if trouve}
		<div class="locataire-selected">
			<div class="locataire-selected-info">
				<span class="locataire-selected-name">✓ {trouve.nom_affiche}</span>
				<span class="locataire-selected-email">{trouve.email_masque}</span>
				{#if !trouve.actif}
					<span class="badge badge-yellow en-attente">{$t("En attente d'activation")}</span>
				{/if}
			</div>
			<button
				class="btn btn-xs btn-outline"
				on:click={reinitialiser}
				title={$t('Changer de locataire')}
			>
				✕ {$t('Changer')}
			</button>
		</div>
	{:else}
		{#if suggestionsChargees && suggestions.length > 0}
			<p class="suggestion-intro">{$t('Locataires ayant déclaré votre nom :')}</p>
			<ul class="locataire-resultats suggestion-liste">
				{#each suggestions as sug (sug.id)}
					<li>
						<button class="locataire-resultat-btn" on:click={() => selectionner(sug)}>
							<span class="lr-name">{sug.nom_affiche}</span>
							<span class="lr-email">{sug.email_masque}</span>
							{#if !sug.actif}<span class="badge badge-yellow en-attente">
									{$t('En attente')}
								</span>{/if}
						</button>
					</li>
				{/each}
			</ul>
			<p class="suggestion-intro">{$t('Ou recherchez un autre compte :')}</p>
		{/if}
		<!--  Le champ standard (#2308). La règle est au SERVEUR (`search-locataire`) :
		      l'adresse exacte, ou un morceau du nom OU du prénom, sans les majuscules
		      — mais AVEC les accents : l'aide le dit (`sansAccents={false}`). -->
		<div class="search-locataire-row">
			<ChampRecherche
				id="{uid}-recherche"
				bind:valeur={recherche}
				placeholder={$t('Nom, prénom ou email…')}
				dans={$t("adresse e-mail exacte, nom ou prénom d'un compte locataire")}
				sansAccents={false}
				on:keydown={(e) => e.key === 'Enter' && chercher(recherche.trim(), 0, true)}
			/>
		</div>
		{#if terme && terme.length < LETTRES_MINIMUM && !cherchant && !rechercheFaite}
			<p class="suggestion-intro">
				{$t('Moins de {n} lettres : Entrée cherche ce nom exact.', { n: LETTRES_MINIMUM })}
			</p>
		{:else if cherchant && resultats.length === 0}
			<p class="suggestion-intro" role="status">{$t('Recherche…')}</p>
		{:else if rechercheFaite && resultats.length === 0}
			<p class="search-no-result" role="status">
				{erreur || $t('Aucun compte trouvé')}{SEPARATEUR.tiret}{$t(
					'renseignez manuellement ci-dessous.',
				)}
			</p>
		{:else if resultats.length > 0}
			<ul class="locataire-resultats">
				{#each resultats as r (r.id)}
					<li>
						<button
							class="locataire-resultat-btn"
							on:click={() => selectionner(r, adresseCherchee)}
						>
							<span class="lr-name">{r.nom_affiche}</span>
							<span class="lr-email">{r.email_masque}</span>
							{#if !r.actif}<span class="badge badge-yellow en-attente">
									{$t('En attente')}
								</span>{/if}
						</button>
					</li>
				{/each}
			</ul>
		{/if}
	{/if}
</fieldset>

<style>
	.search-locataire-box {
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		padding: 0.75rem 0.85rem;
		background: var(--color-neutre-fond);
		margin: 0;
	}
	.optional-hint {
		font-weight: 400;
		color: var(--color-text-muted);
	}
	.search-locataire-box legend {
		font-size: var(--fs-md);
		font-weight: 600;
		padding: 0 0.3rem;
		color: var(--color-text);
	}
	.search-locataire-row {
		display: flex;
		margin-top: 0.4rem;
	}
	/*  Les deux intitulés des suggestions. Ils étaient en `style=` en ligne dans la
	    page : nommés ici, ils cessent d'être à réécrire à chaque reprise. */
	.suggestion-intro {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
		margin: 0.4rem 0 0.35rem;
	}
	.suggestion-liste {
		margin-bottom: 0.65rem;
	}
	.search-no-result {
		font-size: var(--fs-md);
		color: var(--color-danger);
		margin-top: 0.45rem;
	}
	.locataire-resultats {
		list-style: none;
		margin: 0.5rem 0 0;
		padding: 0;
		border: 1px solid var(--color-border);
		border-radius: var(--radius);
		overflow: hidden;
	}
	.locataire-resultats li + li {
		border-top: 1px solid var(--color-border);
	}
	.locataire-resultat-btn {
		width: 100%;
		text-align: left;
		background: var(--color-bg);
		border: none;
		padding: 0.5rem 0.75rem;
		cursor: pointer;
		display: flex;
		align-items: center;
		gap: 0.75rem;
		flex-wrap: wrap;
		transition: background var(--duree-geste);
	}
	@media (hover: hover) and (pointer: fine) {
		.locataire-resultat-btn:hover {
			background: color-mix(in srgb, var(--color-primary) 6%, var(--color-bg));
		}
	}
	.lr-name {
		font-weight: 600;
		font-size: var(--fs-base);
	}
	.lr-email {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.locataire-selected {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.5rem;
		flex-wrap: wrap;
		margin-top: 0.4rem;
		padding: 0.45rem 0.6rem;
		background: color-mix(in srgb, var(--color-success) 8%, var(--color-bg));
		border: 1px solid color-mix(in srgb, var(--color-success) 35%, transparent);
		border-radius: var(--radius);
	}
	.locataire-selected-info {
		display: flex;
		flex-direction: column;
		gap: 0.1rem;
	}
	.locataire-selected-name {
		font-weight: 600;
		font-size: var(--fs-base);
	}
	.locataire-selected-email {
		font-size: var(--fs-sm);
		color: var(--color-text-muted);
	}
	.en-attente {
		font-size: var(--fs-2xs);
	}
</style>
