<!--
  La DERNIÈRE LIGNE d'une carte d'affaire — la même partout (27/09/2026).

  Arbitré à l'écran : la ligne de la carte d'AFFAIRE fait la norme, et le fil
  d'activité comme la carte d'actualité la rendent à l'identique — même
  pastilles, même couleur, même nom, même place. Elles différaient sur neuf
  points (catégorie en texte ou en emoji, état absent du fil, périmètre en tête
  ou après l'état, « urgent » rouge contre « ⚡ Urgente » orange, numéro en
  badge ou en texte, auteur avec ou sans ✍️, lecteurs et ✨ absents du fil…).

  L'ORDRE, qui ne se discute plus :
    catégorie (emoji, libellé au survol) · prestataires · 🔹 périmètre · qui la
    lit · ⚡ urgence · marqueurs · #numéro · ✍️ auteur · ✨ IA

  L'ÉTAT n'y est plus depuis le 25/12/2026 (maquette B) : il se lit
  au pied de la gouttière (`MainGouttiere`). À sa place, dans sa teinte, le nom du
  ou des prestataires quand le dossier est chez eux — servi, vide sinon.

  Une différence, et une seule, DÉCLARÉE : dans le FIL (`dansLeFil`), pas de 📌 —
  le fil a son bandeau « Épinglé » (arbitré le 27/09/2026).

  🔴 PAS DE BADGE 📍 DU DEMANDEUR — arbitré à l'écran le 30/08/2026 (#653) :
  *« se restreindre uniquement au périmètre »*. Il disait où habite la personne,
  pas où est le problème ; le 🔹 répond à la seule question du lecteur de liste.
  Ce qui manque vraiment est le LOT, suivi dans #653 — ne pas remettre de badge
  de bâtiment en attendant.

  🔒 `npm run lint:pastilles` exige que les trois cartes passent par ici.

  Le squelette (catégorie, numéro, fin) est `PiedCarte`, commun à ce composant
  et au carnet d'entretien (24/10/2026) : l'ordre ci-dessus s'y lit, il ne s'y
  écrit plus qu'une fois.
-->
<script lang="ts">
	import Badge from '#lib/components/Badge.svelte';
	import BadgeEtatAffaire from '#lib/components/BadgeEtatAffaire.svelte';
	import BadgePerimetre from '#lib/components/BadgePerimetre.svelte';
	import PastilleLecture from '#lib/components/PastilleLecture.svelte';
	import AuteurCarte from '#lib/components/AuteurCarte.svelte';
	import MarqueIA from '#lib/components/MarqueIA.svelte';
	import PiedCarte from '#lib/components/PiedCarte.svelte';
	import { BADGE_PRIORITE, PRIORITE_BREVE, estActualite, optionsEnBadge } from '#lib/tickets.ts';
	import type { Ticket } from '#lib/api/index.ts';
	import { t } from '#lib/i18n/index.ts';
	import { fmtDate } from '#lib/date.ts';

	/** L'affaire — une carte la passe entière, le fil ses seuls champs de ligne. */
	export let affaire: Ticket;
	/** Le PROPRIÉTAIRE à nommer (`nom_proprietaire`, ou le nom que le fil reçoit). */
	export let auteur: string | null | undefined = null;
	/** Le fil a son bandeau « Épinglé » : pas de 📌 sur la ligne. */
	export let dansLeFil = false;

	$: marqueurs = optionsEnBadge(affaire).filter((o) => !(dansLeFil && o.cle === 'epingle'));
</script>

<!--  Le squelette — catégorie, numéro, créneau de fin — est `PiedCarte` (24/10/2026),
      que le carnet d'entretien rend aussi : ici, seulement ce que dit une affaire. -->
<PiedCarte
	categorie={affaire.categorie}
	libelle={affaire.categorie_libelle}
	numero={affaire.numero}
>
	{#if affaire.prestataires_en_main && !affaire.fusionnee}
		<span class="badge-prestataires" title={affaire.statut_libelle}>
			<BadgeEtatAffaire statut={affaire.statut} libelle={affaire.prestataires_en_main} />
		</span>
	{/if}
	<BadgePerimetre libelle={affaire.perimetre_libelle} />
	<PastilleLecture lecture={affaire.lecture} masculin={!estActualite(affaire)} />
	{#if affaire.urgente}
		<Badge teinte={BADGE_PRIORITE[affaire.priorite] ?? 'badge-gray'}>
			{$t(PRIORITE_BREVE[affaire.priorite])}
		</Badge>
	{/if}
	{#if affaire.stand_by_reprise}
		<span class="badge badge-gray">
			⏸ {$t('Stand-by jusqu’au {jour}', { jour: fmtDate(affaire.stand_by_reprise) })}
		</span>
	{/if}
	{#each marqueurs as opt (opt.cle)}
		<span class="badge badge-gray" title={$t(opt.aide)}>{opt.glyphe} {$t(opt.etat)}</span>
	{/each}
	<!--  🧾 Une synthèse VALIDÉE l'accompagne (maquette A, 15/10/2026) : la carte
	      repliée le dit, comme un marqueur. Le serveur en décide (`synthese_validee`). -->
	{#if affaire.synthese_validee}
		<span class="badge badge-gray" title={$t('Une synthèse validée accompagne ce dossier')}>
			🧾 {$t('Synthèse')}
		</span>
	{/if}
	<svelte:fragment slot="fin">
		<AuteurCarte nom={auteur} />
		<MarqueIA assiste={affaire.assiste_ia} />
	</svelte:fragment>
</PiedCarte>

<style>
	/*  Une liste de noms peut dépasser la ligne : elle se replie dans son badge
	    (`EnteteCarte` la laisse rétrécir), elle ne sort pas de la carte. */
	.badge-prestataires {
		min-width: 0;
		overflow-wrap: anywhere;
	}
</style>
