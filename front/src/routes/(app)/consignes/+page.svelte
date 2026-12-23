<!--
  `/consignes` — l'ADRESSE à envoyer des consignes de la copropriété (#3969).

  La fiche est un PDF servi par l'API, qui répond un refus en JSON à qui n'a pas de
  session : son adresse ne se donne pas à un groupe. Celle-ci passe par la garde du
  layout — connexion, puis retour ici —, et ouvre la fiche à la place de la page.

  Le lien reste offert dessous : un navigateur qui TÉLÉCHARGE les PDF au lieu de les
  montrer laisserait sinon le lecteur devant une attente sans fin.
-->
<script lang="ts">
	import { tick } from 'svelte';
	import { get } from 'svelte/store';
	import EtatListe from '#lib/components/EtatListe.svelte';
	import LienConsignes from '#lib/components/LienConsignes.svelte';
	import { admin as adminApi } from '#lib/api/index.ts';
	import { currentUser, quandAuthResolue } from '#lib/stores/auth.ts';
	import { langue, t } from '#lib/i18n/index.ts';

	quandAuthResolue(async () => {
		const compte = get(currentUser);
		//  Sans session, ou avec un accès encore à régler, le layout mène ailleurs :
		//  l'API refuserait la fiche.
		if (!compte || compte.mot_de_passe_a_changer || compte.passkey_a_enregistrer) return;
		//  Le layout applique la langue du compte juste après l'avoir reçu.
		await tick();
		window.location.replace(adminApi.ficheArrivantUrl(get(langue)));
	});
</script>

<EtatListe chargement messageChargement={$t('Ouverture des consignes de la copropriété…')} />
<LienConsignes />
