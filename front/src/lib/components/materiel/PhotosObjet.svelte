<!--
  Les photos d'une clé ou d'un matériel (#4362), au dépôt comme à la correction : le même avis,
  la même limite.

  Sur une fiche qui existe, chaque photo part à son dépôt et chaque retrait aussi : l'écran
  n'envoie jamais la liste entière, qui effacerait celle qu'un autre vient d'ajouter.
-->
<script lang="ts">
	import { fichiersApi, materiel as materielApi, type ObjetCommun } from '#lib/api/index.ts';
	import FichiersUpload from '#lib/components/FichiersUpload.svelte';
	import { confirmer, SUPPRESSION } from '#lib/confirmation.ts';
	import { t } from '#lib/i18n/index.ts';
	import { PHOTOS_OBJET_MAX } from '#lib/materiel.ts';

	export let id: string;
	export let urls: string[] = [];
	/** La fiche corrigée ; `null` à la création, où les photos partent avec elle. */
	export let objetId: number | null = null;
	/** Une photo part : enregistrer maintenant la perdrait. */
	export let envoi = false;
	export let onChange: (maj: ObjetCommun) => void = () => {};

	async function retoucher(objet: number, geste: { ajouter?: string[]; retirer?: string[] }) {
		const maj = await materielApi.retoucherPhotos(objet, geste);
		urls = maj.photos_urls;
		onChange(maj);
		return maj.photos_urls;
	}

	async function envoyer(fichier: File): Promise<string> {
		const { url } = await fichiersApi.upload(fichier);
		if (objetId !== null) await retoucher(objetId, { ajouter: [url] });
		return url;
	}

	async function retirer(url: string): Promise<string[]> {
		if (objetId === null) return urls.filter((u) => u !== url);
		if (!(await confirmer(SUPPRESSION($t('Cette photo'))))) return urls;
		return retoucher(objetId, { retirer: [url] });
	}
</script>

<p class="aide">
	{$t(
		'Photographiez le trousseau ou le matériel, jamais le profil d’une clé ni son numéro de fabricant : ils suffisent à la refaire.',
	)}
</p>
<FichiersUpload
	{id}
	bind:urls
	bind:envoi
	mode="photos"
	titre=""
	max={PHOTOS_OBJET_MAX}
	upload={envoyer}
	remove={retirer}
/>

<style>
	.aide {
		margin-bottom: 0.6rem;
	}
</style>
