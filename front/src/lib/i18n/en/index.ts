/**
 * Le catalogue anglais, réuni : un domaine par fichier, une constante chacun (#3299).
 * C'est la table que `tables-clients.json` publie aux apps (`catalogueAnglais`).
 * Contrôle : `npm run lint:catalogue` (le catalogue est exactement la réunion des domaines).
 */
import { AUTH } from './auth.ts';
import { HABILLAGE } from './habillage.ts';
import { REGLAGES } from './reglages.ts';

export const CATALOGUE_EN: Record<string, string> = { ...HABILLAGE, ...AUTH, ...REGLAGES };
