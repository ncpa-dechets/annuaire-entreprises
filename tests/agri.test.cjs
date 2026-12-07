const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

// Le module est chargé sans ses imports ; « agriculture » est fourni par le contexte.
const source = fs.readFileSync(path.join(__dirname, '../js/agri.js'), 'utf8')
  .replace(/^import .*;\r?\n/m, '').replace(/^export /gm, '');

const CHAMPS = ['nbexpl20', 'sau20', 'sauevabs20', 'saumoy20', 'saumoydiff20', 'pbs20', 'otefda20', 'cexcoex20', 'cexcoexp55an20', 'partprairie20', 'ugbtot20'];
const donnees = {
  communes: ['14001', '14002', '14003'],
  ra2020: {champs: CHAMPS, otex12: {'4700': 'Bovin mixte', '0000': 'Sans exploitation'},
    communes: {
      '14001': [5, 647, 270, 129.5, 35.2, 776, '4700', 5, null, 24.4, 204],
      '14002': [3, 300, 0, 100, 0, 300, '4700', 4, 50, 80, null],
      '14003': [0, 0, -103, -999999, -999999, 0, '0000', 0, null, null, 0]},
    france: [416436, 26880582, -207211, 64.5, 11.9, 65224552, null, 523501, 44, 41.4, 24667512]},
  bio: {annees: [2024, 2025], communes: {
    '14001': [[1, 10, 2, 12], [2, null, null, null]],
    '14002': [[1, 30, 0, 30], [1, 40, 5, 45]]}},
  rpg: {familles: ['Blé tendre', 'Prairies permanentes'], communes: {
    '14001': {surf: [10, 5], bio: 1, total: 15, n: 3}, '14002': {surf: [0, 20.25], bio: 0, total: 20.25, n: 1}}}
};

function charger(agriculture = donnees){
  const ctx = vm.createContext({agriculture});
  vm.runInContext(source + '\nthis.api = {aAgri, ra, raFrance, otexLib, bio, partBio, rpg, exploitations2010};', ctx);
  return ctx.api;
}

test('commune : champs nommés, secret null, exploitations de 2010 déduites', () => {
  const {ra} = charger();
  const r = ra('14001');
  assert.equal(r.nbexpl20, 5);
  assert.equal(r.cexcoexp55an20, null);
  assert.equal(r.otex, '4700');
  assert.equal(r.nbexpl10, 4);                 // (647 - 270) / (129,5 - 35,2) = 4,0
  assert.equal(ra('14009'), null);
});

test('code « non calculable » de Cartostat traité comme inconnu', () => {
  const {ra} = charger();
  const r = ra('14003');
  assert.equal(r.saumoy20, null);
  assert.equal(r.nbexpl10, null);
});

test('territoire : sommes, moyennes recalculées, secrets comptés', () => {
  const {ra} = charger();
  const t = ra('');
  assert.equal(t.nbexpl20, 8);
  assert.equal(t.sau20, 947);
  assert.equal(t.saumoy20, 118.4);             // 947 / 8
  assert.equal(t.pbsmoy20, 134.5);             // 1 076 / 8
  assert.equal(t.ugbtot20, 204);
  assert.equal(t.secrets.ugbtot20, 1);
  assert.equal(t.cexcoexp55an20, 50);          // seule commune connue
  assert.equal(t.secrets.cexcoexp55an20, 2);
  assert.equal(t.partprairie20, 42);           // (24,4 × 647 + 80 × 300) / 947 = 42,01
  assert.equal(t.nbexpl10, 7);                 // 4 + 3, la commune sans exploitation laissée de côté
  assert.equal(t.secrets.nbexpl10, 1);
});

test('France, libellés OTEX', () => {
  const {raFrance, otexLib} = charger();
  assert.equal(raFrance().saumoy20, 64.5);
  assert.equal(raFrance().otefda20, null);
  assert.equal(otexLib('4700'), 'Bovin mixte');
  assert.equal(otexLib('9999'), 'Code 9999');
});

test('bio : séries, secret de surface, part de la SAU', () => {
  const {bio, partBio} = charger();
  const c = bio('14001');
  assert.deepEqual([...c.nb], [1, 2]);
  assert.deepEqual([...c.surf], [12, null]);
  assert.equal(partBio('14001'), null);
  const t = bio('');
  assert.deepEqual([...t.nb], [2, 3]);
  assert.deepEqual([...t.surf], [42, 45]);     // minimum : 14001 au secret en 2025
  assert.deepEqual([...t.secrets], [0, 1]);
  assert.equal(partBio('14002'), 45 / 300);
  assert.equal(partBio(''), 45 / 947);
});

test('RPG : commune et territoire', () => {
  const {rpg} = charger();
  assert.deepEqual([...rpg('14002').surf], [0, 20.3]);
  const t = rpg('');
  assert.deepEqual([...t.surf], [10, 25.3]);
  assert.equal(t.total, 35.25);
  assert.equal(t.n, 4);
});

test('fichier absent : rien à afficher, aucune erreur', () => {
  const api = charger(null);
  assert.equal(api.aAgri(), false);
  assert.equal(api.ra(''), null);
  assert.equal(api.bio(''), null);
  assert.equal(api.partBio(''), null);
});
