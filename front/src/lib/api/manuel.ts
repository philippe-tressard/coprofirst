//  Rangé hors de `index.ts` le 11/12/2026 (#3339) : il passait au-dessus du plafond de
//  modularité en gagnant la langue.

import { BASE } from './client';
import type { Langue } from '#lib/i18n/index.ts';

//  Le manuel utilisateur, un document par langue (#3339), et son PDF rendu par
//  l'API (`routers/manuel.py`). Ses adresses étaient écrites deux fois — le menu
//  (`LiensGuide`) et la FAQ (#1578) : elles se lisent ici, dans la langue de
//  l'interface. Les chemins sont ceux de `manuel_pdf.CHEMINS_DU_MANUEL`, que le serveur
//  publie aux apps (`constantes-clients.json`, `cheminsDuManuel`, #3355) : cette copie
//  est tenue par `api/tests/test_chemins_du_manuel.py`, front et API ne partageant aucun
//  fichier.
const MANUELS: Record<Langue, string> = {
	fr: '/manuel-utilisateur.html',
	en: '/manuel-utilisateur.en.html',
};
export const manuel = {
	adresse: (langue: Langue): string => MANUELS[langue],
	pdfUrl: (langue: Langue): string => `${BASE}/manuel/pdf?langue=${langue}`,
};
