<!--
  Les préférences personnelles du profil : ce que je VOIS, ce que je REÇOIS.

  Extrait de `routes/(app)/profil/+page.svelte` le 14/08/2026 (#339). La page
  dépassait 838 lignes — le contrôle de modularité refuse qu'un fichier déjà
  au-dessus de 500 grossisse.

  Les notifications sont passées de HUIT cases (quatre rubriques × appli/e-mail)
  à DEUX. Le résident devait comprendre une matrice pour dire une chose simple :
  « je veux les e-mails de chez moi, pas ceux d'à côté ». Ce que la simplification
  coûte est assumé et documenté dans `api/app/utils/preferences_mail.py` — le
  réglage par rubrique disparaît.

  🔔 Depuis le 23/09/2026 (#1187), la cloche se règle comme le courriel — mêmes
  deux cases, cochées par défaut : « aucune notification autre que celles de la
  Diffusion ou du profil ». Seuls les envois qui concernent le COMPTE, ou une
  tâche du conseil, échappent au réglage (`api/app/utils/cloche.MOTIFS_SYSTEME`).

  ✉️ La case courriel « Des autres bâtiments » ne se montre qu'au compte où elle a un
  effet (#4133) : `autresParCourriel`, servi par l'API. Un document publié part à ceux qui
  peuvent le lire, d'où qu'il vienne : c'est la PREMIÈRE case qui le commande, et elle le dit.

  ⚠️ La case de visibilité est une préférence d'AFFICHAGE, jamais une mesure de
  confidentialité : le résident se restreint lui-même et peut se déverrouiller
  quand il veut. Ce qui protège reste le public cible d'une publication et les
  profils d'accès aux documents. L'interface ne doit pas laisser croire l'inverse.
-->
<script lang="ts">
	import { AUTRES_BATIMENTS, CANAUX_NOTIFS } from '#lib/preferences.ts';
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let valeurs: Record<string, boolean>;
	export let restreindre = false;
	export let onSave: (valeurs: Record<string, boolean>, restreindre: boolean) => void;

	/**  Les clés JAMAIS réglées par ce compte (#1147, 22/09/2026).
	 *
	 *   🔴 « De mon ou mes bâtiments » est cochée PAR DÉFAUT. Sans cette
	 *   distinction, l'écran montre une case cochée qui laisse croire que le
	 *   résident l'a cochée — et l'on parle alors de « ce qu'il a choisi » pour
	 *   décrire ce que personne n'a décidé.
	 *
	 *   Le défaut ne change pas : c'est lui qui garantit qu'un signalement
	 *   atteint quelqu'un. L'écran le dit, voilà tout. */
	export let heritees: Set<string> = new Set();

	/**  La case courriel « Des autres bâtiments » a-t-elle un effet pour ce compte ? SERVI. */
	export let autresParCourriel = false;

	//  Une case tue garde sa valeur dans `valeurs` : l'enregistrement la renvoie intacte.
	$: montree = (cle: string) => cle !== AUTRES_BATIMENTS || autresParCourriel;
	$: heriteesMontrees = [...heritees].filter(montree);
</script>

<section class="card carte-affichage">
	<h2 class="section-title">{$t("Ce que j'affiche")}</h2>
	<label class="checkbox-field">
		<input type="checkbox" bind:checked={restreindre} />
		<span>{$t("N'afficher que les contenus de mon ou mes bâtiments")}</span>
	</label>
	<!--  L'exception n'est pas un détail : sans elle, ce texte promet de voir « toute
	      la copropriété » alors qu'une actualité confidentielle restera invisible
	      (v2.64.0). Un réglage qui annonce plus que ce qu'il fait se lit comme une
	      panne. -->
	<p class="aide sous-case">
		{$t(
			'Décochée, vous voyez les actualités de toute la copropriété, sauf celles marquées confidentielles ; cochée, vous ne voyez que celles de votre bâtiment.',
		)}
	</p>

	{#each CANAUX_NOTIFS as canal (canal.mon)}
		<h2 class="section-title titre-canal">{$t(canal.titre)}</h2>
		{#each [{ cle: canal.mon, libelle: $t('De mon ou mes bâtiments, et tous les documents publiés') }, { cle: canal.autres, libelle: $t('Des autres bâtiments') }].filter( (c) => montree(c.cle) ) as c, i (c.cle)}
			<label class="checkbox-field" style:margin-top={i ? '.5rem' : null}>
				<input type="checkbox" bind:checked={valeurs[c.cle]} />
				<span>
					{c.libelle}{#if heritees.has(c.cle)}<span class="herite">
							{$t('réglage par défaut')}
						</span>{/if}
				</span>
			</label>
		{/each}
	{/each}
	<p class="aide sous-case">
		{$t(
			'Ce qui concerne votre compte{tiret}validation, rôle{tiret}vous parvient toujours. La réponse à une demande de badge arrive toujours dans l’application ; son e-mail suit la première case des notifications par e-mail.',
			{ tiret: SEPARATEUR.tiret },
		)}
		{#if heriteesMontrees.length > 0}
			{$t(
				"Les réglages marqués « par défaut » n'ont jamais été modifiés : enregistrez pour en faire votre choix.",
			)}
		{/if}
	</p>

	<div class="form-actions">
		<button type="button" class="btn btn-primary" on:click={() => onSave(valeurs, restreindre)}>
			{$t('Enregistrer')}
		</button>
	</div>
</section>

<style>
	/*  `.section-title` : la charte porte tout (composants.css). Retiree le 28/08/2026 (#607). */
	/*  `.form-actions` : `flex-wrap` est passé dans la charte (normes.css, #779). */

	/*  Une étiquette, pas un badge d'état : elle dit d'où vient la valeur, ce qui
	    est une information de second plan. Plus petite que le libellé, en gris de
	    la charte, et jamais colorée — un réglage hérité n'est ni une alerte ni
	    une réussite. */
	.herite {
		margin-left: 0.4rem;
		font-size: var(--fs-2xs);
		color: var(--color-text-muted);
		white-space: nowrap;
	}

	.checkbox-field input {
		margin: 0;
		flex-shrink: 0;
	}
	/*  L'aide s'aligne sur le LIBELLÉ, pas sur le bord de la carte : largeur de la
	    case (~1rem) plus l'écart (.5rem). Seuls le décalage et la marge restent
	    ici — la typographie vient de la charte depuis le 09/09/2026. */
	.carte-affichage {
		margin-bottom: 1.5rem;
	}
	.titre-canal {
		margin-top: 1.5rem;
	}
</style>
