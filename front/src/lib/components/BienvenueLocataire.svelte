<!--
  **Le message de bienvenue d'un nouveau locataire** (#3935) : le geste ouvert sous
  l'en-tête de la personne, dans Espace CS › Baux. Il publie au fil d'actualité, et au
  groupe WhatsApp si la case est cochée — jamais d'office (arbitrage n° 99).

  Une fois par personne : le serveur refuse le second envoi (`utils/bienvenue_locataire`),
  et le bouton qui ouvre ce geste disparaît dès qu'il a servi (`bienvenue_publiee`, servi).
-->
<script lang="ts">
	import CanauxNotification from '#lib/components/CanauxNotification.svelte';
	import GesteEnPlace from '#lib/components/GesteEnPlace.svelte';
	import { toast } from '#lib/components/Toast.svelte';
	import { bailleur as bailApi, type Bail } from '#lib/api/index.ts';
	import { nomLocataire } from '#lib/bail.ts';
	import { messageErreur } from '#lib/erreurs.ts';
	import { t } from '#lib/i18n/index.ts';

	/**  Un bail de la personne : le serveur en déduit tous les siens. */
	export let bail: Bail;
	export let onFermer: () => void;
	export let onPublie: () => void;

	let whatsapp = false;
	let enCours = false;

	async function publier() {
		enCours = true;
		try {
			const rendu = await bailApi.publierBienvenue(bail.id, { partager_whatsapp: whatsapp });
			//  La case cochée n'est pas l'envoi : le serveur dit s'il est parti.
			if (whatsapp && !rendu.whatsapp)
				toast(
					'info',
					$t(
						"Message de bienvenue publié. La diffusion WhatsApp est désactivée : rien n'y est parti.",
					),
				);
			else toast('success', $t('Message de bienvenue publié'));
			onPublie();
		} catch (e) {
			toast('error', messageErreur(e));
		} finally {
			enCours = false;
		}
	}
</script>

<GesteEnPlace
	question={$t("Publier le message de bienvenue de {nom} dans le fil d'actualité ?")}
	gras={{ nom: nomLocataire(bail, $t) }}
	libelle={$t('Publier')}
	{enCours}
	onAnnuler={onFermer}
	onValider={publier}
>
	<p class="text-muted-md">
		{$t(
			"Il annonce son nom et son bâtiment à la résidence, sans courriel, téléphone ni numéro de lot. Il ne se publie qu'une fois.",
		)}
	</p>
	<CanauxNotification groupeSeul compact bind:whatsapp />
</GesteEnPlace>
