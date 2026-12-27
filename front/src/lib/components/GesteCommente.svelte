<!--
  **Un geste qui laisse un mot daté** (#4055) : rendre un lot, retirer un locataire, commenter
  un bail. Ce mot sert de preuve aux deux parties : l'écran dit, avant l'envoi, qui le lira
  et qu'il ne se modifie pas. Le cadre est celui de tout geste ouvert dans sa carte
  (`GesteEnPlace`).
-->
<script lang="ts">
	import ChoixPastilles from '#lib/components/ChoixPastilles.svelte';
	import EtoileRequis from '#lib/components/EtoileRequis.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { tenter } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	export let question = '';
	export let gras: Record<string, string> = {};
	/**  Les motifs proposés ; aucun : le geste n'en demande pas. */
	export let motifs: { val: string; label: string }[] = [];
	/**  Le commentaire est-il le geste lui-même ? Sinon, il est facultatif. */
	export let requis = false;
	/**  Ce que le champ demande, et ce qui manque s'il est vide, quand ce n'est pas un
	 *   « commentaire ». */
	export let champ: string | undefined = undefined;
	export let manque: string | undefined = undefined;
	/**  Qui lira ce mot : par défaut, les deux parties du bail et le conseil. */
	export let aide: string | undefined = undefined;
	export let danger = false;
	export let libelle: string;
	export let succes: string;
	export let onAnnuler: () => void;
	export let envoyer: (commentaire: string, motif: string) => Promise<unknown>;
	/**  Appelé une fois le geste enregistré. */
	export let onFait: () => void;

	let motif = '';
	let commentaire = '';
	let enCours = false;

	async function valider() {
		const texte = commentaire.trim();
		if (motifs.length && !motif) return toast('error', $t('Choisissez un motif'));
		if (requis && !texte) return toast('error', manque ?? $t('Écrivez un commentaire'));
		enCours = true;
		const fait = await tenter(() => envoyer(texte, motif), succes);
		enCours = false;
		if (fait) onFait();
	}
</script>

<GesteEnPlace {question} {gras} {danger} {libelle} {enCours} {onAnnuler} onValider={valider}>
	{#if motifs.length}
		<ChoixPastilles
			options={motifs}
			bind:valeur={motif}
			tous={false}
			radio="motif-du-geste"
			libelle={$t('Motif')}
			libelleVisible
			requis
			defilante={false}
		/>
	{/if}
	<label class="field">
		{#if requis}
			<span>{champ ?? $t('Commentaire')}<EtoileRequis vide={!commentaire.trim()} /></span>
		{:else}
			{$t('Commentaire (facultatif)')}
		{/if}
		<textarea bind:value={commentaire} rows="3" maxlength="500"></textarea>
	</label>
	<p class="aide">
		{aide ??
			$t(
				'Daté et signé, il est lu par le locataire, le bailleur et le conseil syndical. Il ne se modifie pas.',
			)}
	</p>
</GesteEnPlace>
