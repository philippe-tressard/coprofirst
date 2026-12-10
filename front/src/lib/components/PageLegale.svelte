<!--
  Le SQUELETTE d'une page légale — écrit une fois (18/09/2026, #779).

  Les mentions légales et la politique de confidentialité portaient trente-deux
  lignes identiques : le même bloc de script, le même chargement du texte
  personnalisé, le même en-tête, le même repli « Contenu en cours de rédaction »,
  le même pied de page. Seuls le titre et la clé de configuration changeaient.

  ⚠️ Et elles avaient commencé à diverger, sur ce qui se voit le moins : le
  commentaire du `catch`. L'une expliquait pourquoi l'échec est silencieux,
  l'autre renvoyait à la première. C'est le signe qu'on lit — la raison n'a plus
  qu'un exemplaire, ici.

  Ce qui reste PROPRE à chaque page passe par les deux emplacements :
    - le contenu par défaut, après le texte personnalisé (slot par défaut) ;
    - un complément de pied de page (slot « pied »).

  🌐 La LANGUE (#3303) : le texte vient de `GET /config/legal/{cle}`, qui le sert dans
  la langue du lecteur si sa traduction est publiée — relue par un juriste —, sinon en
  français, la version qui fait foi. L'avis qui le dit et le libellé du lien sont SERVIS
  dans la langue de l'interface : la règle vit dans l'API (`textes_legaux/publication`),
  pour le site et les apps. Une interface française ne reçoit aucun avis : la page est
  celle d'avant. `?langue=fr` dans l'adresse demande la version qui fait foi.

  🔴 Les styles d'un complément restent chez la page qui l'écrit, et ne peuvent
  pas s'accrocher à `.legal-page` : cette classe appartient à CE composant, donc
  un sélecteur `.legal-page … ` écrit dans la page ne correspondrait à rien —
  Svelte ne pose sa marque de portée que sur les éléments du fichier où ils sont
  écrits. Viser directement l'élément du complément.

  🇫🇷 Le cadre de la page (titre, retour, texte par défaut, pied) reste en français (décision
  3 du chantier bilingue, #3291) : il le DIT par `lang="fr"`, pour qu'un lecteur d'écran
  réglé en anglais le prononce en français (#3299). Le texte servi et son avis portent
  leur propre langue (`servi.langue`, `servi.langue_interface`, #3303), qui l'emporte.
-->
<script lang="ts">
	import { SEPARATEUR } from '#lib/separateurs.ts';
	import { anneeDe } from '#lib/date.ts';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { config as configApi, type TexteLegalServi } from '#lib/api/index.ts';
	import { loadSiteConfig, getSiteNom, siteNomStore, configStore } from '#lib/stores/pageConfig.ts';
	import { safeHtml } from '#lib/sanitize.ts';

	/** Le titre affiché, et repris dans l'onglet du navigateur. */
	export let titre: string;
	/** La clé du texte : `GET /config/legal/{cle}`. */
	export let cle: string;

	const _siteNom = getSiteNom();
	$: siteNom = $siteNomStore;
	$: siteUrl = $configStore['site_url'] ?? '/';
	const year = anneeDe();

	let servi: TexteLegalServi | null = null;
	onMount(async () => {
		loadSiteConfig();
		try {
			servi = await configApi.texteLegal(cle, page.url.searchParams.get('langue') ?? undefined);
		} catch {
			//  Silencieux, et c'est voulu : la page a son texte par défaut, et
			//  afficher une erreur sur une page légale serait pire que le texte
			//  générique — un visiteur y cherche une information, pas un incident.
		}
	});
</script>

<svelte:head><title>{titre} — {_siteNom}</title></svelte:head>

<main class="legal-page" lang="fr">
	<a href="/" class="back-link">← Retour</a>
	<h1>{titre}</h1>

	{#if servi?.avis}
		<p class="avis-langue" lang={servi.langue_interface}>
			{servi.avis}
			{#if servi.lien_version_qui_fait_foi}
				<a href="?langue={servi.fait_foi}" data-sveltekit-reload>
					{servi.lien_version_qui_fait_foi}
				</a>
			{/if}
		</p>
	{/if}

	{#if servi?.html}
		<div class="custom-content" lang={servi.langue}>{@html safeHtml(servi.html)}</div>
	{:else}
		<p class="muted">Contenu en cours de rédaction.</p>
	{/if}

	<slot />
</main>

<footer class="legal-footer" lang="fr">
	© {year}{SEPARATEUR.point}<a href={siteUrl} target="_blank" rel="noopener noreferrer">
		{siteNom}
	</a>
	<slot name="pied" />
</footer>
