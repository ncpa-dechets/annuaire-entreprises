/* Chiffres agricoles, lus dans data/agriculture.json (écrit par agriculture.py).
   Une valeur null est masquée par le secret statistique (ou absente) : les totaux du territoire
   sont alors des minimums, et le nombre de communes concernées est renvoyé dans « secrets ». */
import {agriculture} from "./commun.js";

// Spécialisation communale (OTEX en 12 postes) : couleurs de la carte Cartostat d'Agreste
export const OTEX_COULEURS = {"1516":"#d4f732", "2829":"#507f70", "3500":"#88475b", "3900":"#15ab52", "4500":"#81420c",
  "4600":"#b40000", "4700":"#442b25", "4800":"#c48884", "5074":"#ff523b", "6184":"#b26739", "9000":"#d7c7ad", "0000":"#ffffff"};
// Familles du RPG, dans l'ordre de agriculture.py (referentiels.RPG_FAMILLES)
export const RPG_COULEURS = ["#e9c46a", "#d4a017", "#f4a261", "#c9a227", "#f2e205", "#b08d57", "#8ab17d",
  "#7aa6c2", "#74c69d", "#2b9348", "#9b2226", "#bc6c25", "#adb5bd"];
// Champs additifs : le total du territoire est la somme des communes
const ADDITIFS = ["nbexpl20", "pbs20", "sau20", "sauevabs20", "etp20", "cexcoex20", "ugbher20", "ugbtot20", "explirrigab20",
  "vaclait20", "vacnourrices20", "brebis20", "chevres20", "nbporcsengr20", "nbtruiesreprod20", "nbequins20",
  "nbcanards20", "nbpoulespond20", "nbpouletschair20", "explvaclait20", "explvacnourrices20", "explbrebis20",
  "explchevres20", "explporcsengr20", "expltruiesreprod20", "explequins20", "explcanards20", "explpoulespond20", "explpouletschair20"];
// Parts en % : moyenne des communes pondérée par la SAU (ou par le nombre de chefs d'exploitation)
const PARTS_SAU = ["partcereoleopro20", "partcultperm20", "partprairie20", "partprairieperm20", "partvigne20", "partirrig20", "partirrigab20"];
const PARTS_CHEFS = ["cexcoexm40an20", "cexcoexp55an20"];

export const aAgri = () => !!(agriculture && (agriculture.ra2020 || agriculture.bio || agriculture.rpg));
export const aRA = () => !!agriculture?.ra2020?.communes;
export const aBio = () => !!agriculture?.bio?.annees?.length;
export const aRPG = () => !!agriculture?.rpg?.communes;
export const codesAgri = () => agriculture?.communes || Object.keys(agriculture?.ra2020?.communes || {});

// Les codes de secret de Cartostat (-9999, -99999, -999999) valent « inconnu », par sécurité, s'il en reste dans le fichier
const propre = v => typeof v === "number" && v <= -9999 ? null : v ?? null;
const objet = (champs, ligne) => Object.fromEntries(champs.map((k, i) => [k, propre(ligne?.[i])]));

/* Nombre d'exploitations en 2010, déduit de la SAU 2010 et de la SAU moyenne 2010 (Cartostat donne la SAU
   et la SAU moyenne de 2020 et leurs variations depuis 2010) ; null si l'une manque. */
export function exploitations2010(o){
  if (o.sau20 == null || o.sauevabs20 == null || o.saumoy20 == null || o.saumoydiff20 == null) return null;
  const sau10 = o.sau20 - o.sauevabs20, moy10 = o.saumoy20 - o.saumoydiff20;
  if (sau10 <= 0) return 0;
  return moy10 > 0 ? Math.round(sau10 / moy10) : null;
}

/* Recensement agricole 2020 d'une commune, ou du territoire (code vide), avec la France en référence. */
export function ra(code = ""){
  const R = agriculture?.ra2020;
  if (!R) return null;
  const champs = R.champs;
  if (code){
    const o = objet(champs, R.communes[code]);
    if (!R.communes[code]) return null;
    return {...o, nbexpl10:exploitations2010(o), otex:o.otefda20, secrets:{}};
  }
  const lignes = Object.values(R.communes).map(l => objet(champs, l));
  const t = {secrets:{}};
  ADDITIFS.forEach(k => { let s = 0, sec = 0;
    lignes.forEach(o => { if (o[k] == null) sec++; else s += o[k]; });
    t[k] = s; if (sec) t.secrets[k] = sec; });
  const pondere = (k, poids) => { let s = 0, p = 0, sec = 0;
    lignes.forEach(o => { if (o[k] == null || o[poids] == null) sec++; else { s += o[k] * o[poids]; p += o[poids]; } });
    if (sec) t.secrets[k] = sec;
    return p ? Math.round(10 * s / p) / 10 : null; };
  PARTS_SAU.forEach(k => t[k] = pondere(k, "sau20"));
  PARTS_CHEFS.forEach(k => t[k] = pondere(k, "cexcoex20"));
  t.saumoy20 = t.nbexpl20 ? Math.round(10 * t.sau20 / t.nbexpl20) / 10 : null;
  t.pbsmoy20 = t.nbexpl20 ? Math.round(10 * t.pbs20 / t.nbexpl20) / 10 : null;
  t.ugbtotexpl20 = t.nbexpl20 ? Math.round(10 * t.ugbtot20 / t.nbexpl20) / 10 : null;
  // Commune sans exploitation en 2020 : sa SAU moyenne de 2010 n'est pas calculable, elle est laissée de côté
  const e10 = lignes.map(exploitations2010), inconnus = e10.filter(v => v == null).length;
  t.nbexpl10 = inconnus === e10.length ? null : e10.reduce((a, b) => a + (b || 0), 0);
  if (inconnus) t.secrets.nbexpl10 = inconnus;
  return t;
}
export const raFrance = () => agriculture?.ra2020 ? objet(agriculture.ra2020.champs, agriculture.ra2020.france) : null;
export const otexLib = c => agriculture?.ra2020?.otex12?.[c] || (c ? `Code ${c}` : "Non connue");

/* SAU et surfaces du département (tableau RA2020_1013) : {sau, cereales_oleoprot, prairies, cultures_perm} */
export function surfacesDepartement(){
  const S = agriculture?.ra2020?.surfaces;
  return S?.departement ? {code:S.dep_code, ...objet(S.champs, S.departement)} : null;
}

/* Agence Bio : séries d'une commune ou du territoire.
   {annees, nb, ab, conv, surf, secrets} ; surf = bio + conversion, null pour une commune au secret. */
export function bio(code = ""){
  const B = agriculture?.bio;
  if (!B) return null;
  const codes = code ? [code] : Object.keys(B.communes);
  const n = B.annees.length, r = {annees:B.annees, nb:Array(n).fill(0), ab:Array(n).fill(0), conv:Array(n).fill(0), surf:Array(n).fill(0), secrets:Array(n).fill(0)};
  codes.forEach(c => (B.communes[c] || []).forEach(([nbExp, ab, conv, surf], i) => {
    r.nb[i] += nbExp || 0;
    if (surf == null){ if (nbExp) r.secrets[i]++; } else { r.surf[i] += surf; r.ab[i] += ab || 0; r.conv[i] += conv || 0; }
  }));
  if (code && B.communes[code]) r.surf = r.surf.map((v, i) => r.secrets[i] ? null : v);
  r.surf = r.surf.map(v => v == null ? null : Math.round(v * 10) / 10);
  return r;
}
export const bioDepartement = () => agriculture?.bio?.departement || null;
export const producteursBio = () => agriculture?.bio?.producteurs || null;

/* Part de la SAU en bio : surfaces bio et en conversion de la dernière année ÷ SAU du recensement 2020. */
export function partBio(code = ""){
  const b = bio(code), r = ra(code);
  if (!b || !r || !r.sau20) return null;
  const s = b.surf.at(-1);
  return s == null ? null : s / r.sau20;
}

/* RPG : {surf:[ha par famille], bio, total, n} d'une commune ou du territoire. */
export function rpg(code = ""){
  const P = agriculture?.rpg;
  if (!P) return null;
  const codes = code ? [code] : Object.keys(P.communes);
  const r = {surf:P.familles.map(() => 0), bio:0, total:0, n:0};
  codes.forEach(c => { const d = P.communes[c]; if (!d) return;
    d.surf.forEach((v, i) => r.surf[i] += v); r.bio += d.bio; r.total += d.total; r.n += d.n; });
  r.surf = r.surf.map(v => Math.round(v * 10) / 10);
  return r;
}
export const rpgFamilles = () => agriculture?.rpg?.familles || [];
