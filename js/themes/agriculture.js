/* Thème Agriculture : recensement agricole 2020 (Agreste), agriculture biologique (Agence Bio),
   cultures déclarées à la PAC (RPG de l'IGN) et établissements agricoles du répertoire SIRENE. */
import {$, esc, nb, E, agriculture, communesGJ, stats, feuille, jour, dateLongue} from "../commun.js";
import {listeCommunes, chiffres, compter, aActivites} from "../stats.js";
import {barres, courbes, legende, C_STRUCT, C_EI} from "../graphes.js";
import {pied} from "../blocs.js";
import {aAgri, aRA, aBio, aRPG, ra, raFrance, otexLib, bio, bioDepartement, producteursBio, partBio, rpg, rpgFamilles,
  surfacesDepartement, OTEX_COULEURS, RPG_COULEURS} from "../agri.js";

const V_SAU = "#5f8f2f", V_BIO = "#2b9348", V_CONV = "#95d5b2", V_PBS = "#bc6c25";
const ha = v => v == null ? "–" : `${nb(Math.round(v))} ha`;
const d1 = v => v == null ? "–" : v.toLocaleString("fr-FR", {maximumFractionDigits:1});
const pc = (v, dec = 0) => v == null ? "–" : `${v.toLocaleString("fr-FR", {maximumFractionDigits:dec})} %`;
const evol = (a, b) => a == null || !b ? "" : `${a >= b ? "+" : ""}${(100 * (a - b) / b).toLocaleString("fr-FR", {maximumFractionDigits:0})} %`;
const auMoins = (t, k) => t.secrets?.[k] ? "au moins " : "";
const nomCommune = code => stats?.communes[code]?.nom || code;
const k = (v, lib) => `<div><b>${v}</b><span>${lib}</span></div>`;

/* Activités agricoles du répertoire SIRENE (NAF rév. 2) */
const NAF_AGRI = [
  ["Grandes cultures, légumes, fruits", ["01.11Z", "01.12Z", "01.13Z", "01.14Z", "01.15Z", "01.16Z", "01.19Z", "01.21Z", "01.22Z", "01.23Z",
    "01.24Z", "01.25Z", "01.26Z", "01.27Z", "01.28Z", "01.29Z", "01.30Z"]],
  ["Vaches laitières", ["01.41Z"]], ["Autres bovins", ["01.42Z"]], ["Chevaux et autres équidés", ["01.43Z"]],
  ["Ovins, caprins", ["01.45Z"]], ["Porcins, volailles", ["01.46Z", "01.47Z"]], ["Autres élevages", ["01.44Z", "01.49Z"]],
  ["Culture et élevage associés", ["01.50Z"]], ["Services à l'agriculture", ["01.61Z", "01.62Z", "01.63Z", "01.64Z", "01.70Z"]],
  ["Sylviculture, exploitation forestière", ["02.10Z", "02.20Z", "02.30Z", "02.40Z"]], ["Pêche, aquaculture", ["03.11Z", "03.12Z", "03.21Z", "03.22Z"]]];
const CHEPTELS = [["vaclait20", "explvaclait20", "Vaches laitières"], ["vacnourrices20", "explvacnourrices20", "Vaches nourrices"],
  ["nbequins20", "explequins20", "Équidés"], ["brebis20", "explbrebis20", "Brebis"], ["chevres20", "explchevres20", "Chèvres"],
  ["nbporcsengr20", "explporcsengr20", "Porcs à l'engraissement"], ["nbtruiesreprod20", "expltruiesreprod20", "Truies reproductrices"],
  ["nbpoulespond20", "explpoulespond20", "Poules pondeuses"], ["nbpouletschair20", "explpouletschair20", "Poulets de chair"],
  ["nbcanards20", "explcanards20", "Canards"]];

/* Une ligne par commune : recensement, bio, RPG, établissements SIRENE. */
function lignesCommunes(){
  const B = aBio() ? bio("") : null;
  return listeCommunes().map(c => {
    const r = ra(c.code), b = aBio() ? bio(c.code) : null, p = aRPG() ? rpg(c.code) : null;
    return {...c, r, nb:r?.nbexpl20, nb10:r?.nbexpl10, sau:r?.sau20, saumoy:r?.saumoy20, pbsmoy:r?.pbsmoy20, otex:r?.otex, otexLib:r?.otex ? otexLib(r.otex) : "",
      ugb:r?.ugbtot20, etp:r?.etp20, bioNb:b?.nb.at(-1) ?? null, bioSurf:b?.surf.at(-1) ?? null, partBio:partBio(c.code),
      rpgTotal:p?.total ?? null, rpgBio:p?.bio ?? null, sirene:aActivites() ? chiffres(c.code).sections.A?.n || 0 : null, anBio:B?.annees.at(-1)};
  });
}

/* Établissements agricoles SIRENE par taille : sans salarié, tranches des employeurs de l'annuaire,
   employeurs individuels (leur tranche n'est pas publiée). */
function taillesSirene(code = ""){
  const s = chiffres(code).sections.A;
  if (!s) return null;
  const emp = E.filter(e => e.sec === "A" && (!code || e.cc === code) && e.emin !== null && e.emin >= 1);
  const t = {"Sans salarié":s.n - s.emp, "1 à 9 salariés":0, "10 à 49 salariés":0, "50 salariés ou plus":0};
  emp.forEach(e => { t[e.emin >= 50 ? "50 salariés ou plus" : e.emin >= 10 ? "10 à 49 salariés" : "1 à 9 salariés"]++; });
  const ind = Math.max(0, s.emp - emp.length);
  if (ind) t["Employeurs, tranche non publiée"] = ind;
  return {n:s.n, ei:s.ei, emp:s.emp, t};
}

export function agricultureVue(h){
  if (!aAgri()){ h.innerHTML = `<h2>Agriculture</h2><p class="note">Ce module sera disponible après la prochaine collecte nocturne.</p>`; return; }
  const T = ra(""), F = raFrance(), D = surfacesDepartement(), coms = lignesCommunes();
  const B = aBio() ? bio("") : null, BD = bioDepartement(), anB = B?.annees.at(-1), pB = partBio("");
  const P = aRPG() ? rpg("") : null, fam = rpgFamilles(), mil = agriculture.rpg?.millesime;
  const avecExpl = coms.filter(c => c.nb), S = aActivites() ? taillesSirene("") : null;
  const otexs = aRA() ? [...new Set(coms.map(c => c.otex).filter(Boolean))].sort((a, b) =>
    coms.filter(c => c.otex === b).reduce((s, c) => s + (c.sau || 0), 0) - coms.filter(c => c.otex === a).reduce((s, c) => s + (c.sau || 0), 0)) : [];
  const prairies = T && T.partprairie20 != null ? T.partprairie20 : null;

  h.innerHTML = `
    <div class="tete-page"><div><h2>Agriculture</h2>
      <p class="note">Exploitations agricoles du recensement agricole 2020 (Agreste), agriculture biologique (Agence Bio),
        cultures déclarées à la PAC (registre parcellaire graphique de l'IGN) et établissements agricoles du répertoire SIRENE.
        Le recensement rattache toute l'exploitation à la commune de son siège : une exploitation peut cultiver sur plusieurs communes.</p></div>
      <div class="no-print"><button class="btn" id="ag-xlsx">Télécharger (Excel)</button> <button class="btn" data-imprimer>Imprimer ou enregistrer en PDF</button></div></div>
    <div class="gros">
      ${T ? k(nb(T.nbexpl20), `exploitations agricoles en 2020${T.nbexpl10 ? `<br>${evol(T.nbexpl20, T.nbexpl10)} depuis 2010 (${T.secrets.nbexpl10 ? "au moins " : "environ "}${nb(T.nbexpl10)})` : ""}`) : ""}
      ${T ? k(ha(T.sau20), `de surface agricole utilisée${prairies != null ? `<br>dont ${pc(prairies)} de prairies` : ""}`) : ""}
      ${T ? k(`${d1(T.saumoy20)} ha`, `par exploitation en moyenne${F?.saumoy20 ? `<br>contre ${d1(F.saumoy20)} ha en France` : ""}`) : ""}
      ${T ? k(`${nb(Math.round(T.pbsmoy20))} k€`, `de production brute standard<br>par exploitation${F?.pbsmoy20 ? ` (France : ${nb(Math.round(F.pbsmoy20))} k€)` : ""}`) : ""}
      ${T && T.cexcoexp55an20 != null ? k(pc(T.cexcoexp55an20), `des chefs d'exploitation ont 55 ans<br>ou plus${T.secrets.cexcoexp55an20 ? `, dans ${listeCommunes().length - T.secrets.cexcoexp55an20} communes hors secret` : ""}${F?.cexcoexp55an20 ? ` (France : ${pc(F.cexcoexp55an20)})` : ""}`) : ""}
      ${B ? k(nb(B.nb.at(-1)), `exploitations bio en ${anB}<br>${nb(B.nb[0])} en ${B.annees[0]}`) : ""}
      ${pB != null ? k(pc(100 * pB, 1), `de la SAU en bio ou conversion<br>${B.secrets.at(-1) ? "au moins, " : ""}en ${anB}`) : ""}
      ${T ? k(nb(T.ugbtot20), `unités de gros bétail (UGB)<br>${nb(T.etp20)} emplois en équivalent temps plein`) : ""}
    </div>

    ${T ? `<h3 class="partie">Taille des exploitations</h3>
    <div class="deux">
      <div class="bloc"><h3>Surface moyenne par exploitation</h3>
        ${barres(avecExpl.filter(c => c.saumoy != null).sort((a, b) => b.saumoy - a.saumoy).map(c => ({lib:c.nom, segments:[{v:c.saumoy, c:V_SAU}],
          valeur:`${d1(c.saumoy)} <small>ha</small>`, repere:F?.saumoy20,
          bulle:`<b>${esc(c.nom)}</b><div class="l">Exploitations en 2020<b>${nb(c.nb)}</b></div><div class="l">SAU<b>${ha(c.sau)}</b></div>
            <div class="l">SAU moyenne<b>${d1(c.saumoy)} ha</b></div><div class="l">Évolution de la SAU moyenne depuis 2010<b>${c.r.saumoydiff20 == null ? "–" : `${c.r.saumoydiff20 > 0 ? "+" : ""}${d1(c.r.saumoydiff20)} ha`}</b></div>`})))}
        <p class="note petit">Superficie agricole utilisée (SAU) moyenne des exploitations dont le siège est dans la commune ;
          le trait noir marque la moyenne française (${d1(F?.saumoy20)} ha). Territoire : ${d1(T.saumoy20)} ha.</p></div>
      <div class="bloc"><h3>Production brute standard moyenne</h3>
        ${barres(avecExpl.filter(c => c.pbsmoy != null).sort((a, b) => b.pbsmoy - a.pbsmoy).map(c => ({lib:c.nom, segments:[{v:c.pbsmoy, c:V_PBS}],
          valeur:`${nb(Math.round(c.pbsmoy))} <small>k€</small>`, repere:F?.pbsmoy20,
          bulle:`<b>${esc(c.nom)}</b><div class="l">PBS moyenne<b>${nb(Math.round(c.pbsmoy))} k€</b></div><div class="l">Évolution depuis 2010<b>${c.r.pbsmoyev20 == null ? "–" : pc(c.r.pbsmoyev20)}</b></div>`})))}
        <p class="note petit">La production brute standard (PBS) mesure le potentiel de production d'une exploitation, en milliers d'euros,
          à partir de ses surfaces et de ses cheptels. Elle définit la taille économique : moins de 25 k€ pour une micro-exploitation,
          25 à 100 k€ pour une petite, 100 à 250 k€ pour une moyenne, plus de 250 k€ pour une grande. Agreste ne publie pas
          cette répartition par commune (secret statistique).</p></div>
    </div>` : ""}
    ${S ? `<div class="deux">
      <div class="bloc"><h3>Établissements agricoles par taille (SIRENE)</h3>
        ${barres(Object.entries(S.t).filter(([, v]) => v).map(([lib, v]) => ({lib, segments:[{v, c:lib === "Sans salarié" ? C_EI : C_STRUCT}], valeur:nb(v)})))}
        <p class="note petit">${nb(S.n)} établissements actifs de la section A (agriculture, sylviculture, pêche), dont ${nb(S.ei)} entrepreneurs individuels.
          Un établissement SIRENE n'est pas une exploitation au sens du recensement : une exploitation peut compter plusieurs établissements,
          et les sociétés civiles ou les prestataires de travaux agricoles y figurent aussi.</p></div>
      <div class="bloc"><h3>Activités déclarées (SIRENE)</h3>
        ${barres(NAF_AGRI.map(([lib, codes]) => ({lib, c:compter("", codes)})).filter(x => x.c.n).sort((a, b) => b.c.n - a.c.n).map(x => ({lib:x.lib,
          segments:[{v:x.c.n - x.c.ei, c:C_STRUCT}, {v:x.c.ei, c:C_EI}], valeur:nb(x.c.n),
          bulle:`<b>${esc(x.lib)}</b><div class="l">Établissements actifs<b>${nb(x.c.n)}</b></div><div class="l">dont entrepreneurs individuels<b>${nb(x.c.ei)}</b></div>`})))}
        ${legende([["Sociétés et autres structures", C_STRUCT], ["Entrepreneurs individuels", C_EI]])}
        <p class="note petit no-print"><a class="lien" data-annuaire-secteur="A">Voir les établissements agricoles dans l'annuaire →</a></p></div>
    </div>` : ""}

    ${T ? `<h3 class="partie">Spécialisations</h3>
    <div class="deux">
      <div class="bloc"><h3>Spécialisation agricole des communes en 2020</h3>
        <div id="ag-carte" class="carte-com" role="img" aria-label="Carte des spécialisations agricoles des communes"></div>
        ${legende(otexs.map(c => [otexLib(c), OTEX_COULEURS[c] || "#999", "carre"]))}
        <p class="note petit">Orientation technico-économique (OTEX) de la commune : la production qui fournit au moins les deux tiers
          de la production brute standard de ses exploitations ; « polyculture, polyélevage » sinon.</p></div>
      <div class="bloc"><h3>Communes par spécialisation</h3>
        <div class="cadre libre"><table><thead><tr><th>Spécialisation</th><th class="d">Communes</th><th class="d">Exploitations</th><th class="d">SAU</th></tr></thead><tbody>
          ${otexs.map(o => { const l = coms.filter(c => c.otex === o);
            return `<tr style="cursor:default"><td><span class="pastille" style="background:${OTEX_COULEURS[o] || "#999"}"></span> ${esc(otexLib(o))}</td><td class="num d">${l.length}</td>
              <td class="num d">${nb(l.reduce((s, c) => s + (c.nb || 0), 0))}</td><td class="num d">${ha(l.reduce((s, c) => s + (c.sau || 0), 0))}</td></tr>`; }).join("")}</tbody></table></div>
        <h3>Cheptels en 2020</h3>
        ${barres(CHEPTELS.filter(([v]) => T[v]).map(([v, ex, lib]) => ({lib, segments:[{v:T[v], c:V_PBS}], valeur:`${auMoins(T, v)}${nb(T[v])}`,
          bulle:`<b>${esc(lib)}</b><div class="l">Animaux<b>${auMoins(T, v)}${nb(T[v])}</b></div><div class="l">Exploitations qui en ont<b>${auMoins(T, ex)}${nb(T[ex])}</b></div>
            ${T.secrets[v] ? `<div class="l">Communes au secret<b>${T.secrets[v]}</b></div>` : ""}`})))}
        <p class="note petit">Nombres d'animaux sur les exploitations dont le siège est sur le territoire ; les communes soumises au secret statistique
          ne sont pas comptées (« au moins »). L'échelle est commune à tous les animaux : comparez plutôt chaque espèce dans le temps ou avec d'autres territoires.</p></div>
    </div>` : ""}

    ${B ? `<h3 class="partie">Agriculture biologique</h3>
    <div class="deux">
      <div class="bloc"><h3>Exploitations bio depuis ${B.annees[0]}</h3>
        ${courbes(B.annees.map(String), [{nom:"Exploitations bio", c:V_BIO, v:B.nb}], {titre:"Exploitations certifiées bio ou en conversion par année"})}
        <h3>Surfaces bio et en conversion</h3>
        ${courbes(B.annees.map(String), [{nom:"Surfaces certifiées bio", c:V_BIO, v:B.ab}, {nom:"En conversion", c:V_CONV, v:B.conv}],
          {titre:"Surfaces bio et en conversion par année", fmt:v => `${nb(Math.round(v))} ha`})}
        ${legende([["Certifiées bio", V_BIO], ["En conversion", V_CONV]])}
        <p class="note petit">${B.secrets.at(-1) ? `Surfaces de ${B.secrets.at(-1)} commune${B.secrets.at(-1) > 1 ? "s" : ""} masquées en ${anB} (secret statistique) : les surfaces sont des minimums. ` : ""}
          ${BD?.at(-1) ? `Calvados en ${anB} : ${nb(BD.at(-1)[0])} exploitations bio, au moins ${ha(BD.at(-1)[1])}${D?.sau ? `, soit au moins ${pc(100 * BD.at(-1)[1] / D.sau, 1)} de la SAU du département` : ""}.` : ""}</p></div>
      <div class="bloc"><h3>Part de la SAU en bio par commune, en ${anB}</h3>
        ${barres(coms.filter(c => c.partBio != null && c.bioSurf).sort((a, b) => b.partBio - a.partBio).map(c => ({lib:c.nom, segments:[{v:Math.min(100, 100 * c.partBio), c:V_BIO}],
          valeur:pc(100 * c.partBio), bulle:`<b>${esc(c.nom)}</b><div class="l">Exploitations bio<b>${nb(c.bioNb)}</b></div><div class="l">Surfaces bio et conversion<b>${ha(c.bioSurf)}</b></div><div class="l">SAU 2020<b>${ha(c.sau)}</b></div>`})), 100)}
        <p class="note petit">Surfaces bio de l'Agence Bio (commune du site de production) rapportées à la SAU du recensement 2020 (commune du siège) :
          la part peut dépasser la réalité quand les parcelles bio d'une exploitation sont déclarées dans une autre commune que son siège.
          ${coms.filter(c => c.bioNb && c.bioSurf == null).length ? `Communes au secret : ${coms.filter(c => c.bioNb && c.bioSurf == null).map(c => esc(c.nom)).join(", ")}.` : ""}</p>
        ${producteursBio()?.productions ? `<h3>Producteurs bio par production principale, en ${producteursBio().annee}</h3>
          ${barres(Object.entries(producteursBio().productions).map(([lib, v]) => ({lib, segments:[{v, c:V_BIO}], valeur:nb(v)})))}` : ""}</div>
    </div>` : ""}

    ${P ? `<h3 class="partie">Cultures déclarées à la PAC${mil ? ` en ${mil}` : ""}</h3>
    <div class="deux">
      <div class="bloc"><h3>Assolement du territoire</h3>
        ${barres(fam.map((lib, i) => ({lib, pastille:RPG_COULEURS[i], v:P.surf[i]})).filter(x => x.v).sort((a, b) => b.v - a.v).map(x => ({lib:x.lib, pastille:x.pastille,
          segments:[{v:x.v, c:x.pastille}], valeur:`${ha(x.v)} <small>${pc(100 * x.v / P.total)}</small>`})))}
        <p class="note petit">${nb(P.n)} parcelles, ${ha(P.total)} déclarées par les exploitants qui demandent les aides de la PAC, rattachées à la commune
          où se trouvent les parcelles${P.bio ? ` ; ${ha(P.bio)} conduites en bio (${pc(100 * P.bio / P.total, 1)})` : ""}.
          Les surfaces des exploitations qui ne demandent pas d'aides n'y figurent pas.</p></div>
      <div class="bloc"><h3>Assolement par commune</h3>
        ${barres(coms.filter(c => c.rpgTotal).sort((a, b) => b.rpgTotal - a.rpgTotal).map(c => { const p = rpg(c.code);
          return {lib:c.nom, segments:p.surf.map((v, i) => ({v, c:RPG_COULEURS[i]})), valeur:`${ha(c.rpgTotal)}`,
            bulle:`<b>${esc(c.nom)}</b>${p.surf.map((v, i) => [v, i]).filter(([v]) => v).sort((a, b) => b[0] - a[0]).slice(0, 6).map(([v, i]) =>
              `<div class="l"><span class="pastille" style="background:${RPG_COULEURS[i]}"></span>${esc(fam[i])}<b>${ha(v)}</b></div>`).join("")}`}; }))}
        ${legende(fam.map((lib, i) => [lib, RPG_COULEURS[i]]).filter((x, i) => P.surf[i]))}</div>
    </div>` : ""}

    <div class="bloc"><h3>L'agriculture commune par commune</h3>
      <div class="cadre libre"><table class="compar"><thead><tr><th>Commune</th><th class="d">Exploitations 2020</th><th class="d">Évolution depuis 2010</th>
        <th class="d">SAU</th><th class="d">SAU moyenne</th><th class="d">PBS moyenne</th><th>Spécialisation</th><th class="d">UGB</th>
        ${B ? `<th class="d">Exploitations bio ${anB}</th><th class="d">Part bio de la SAU</th>` : ""}${P ? `<th class="d">Surface PAC ${mil || ""}</th>` : ""}${S ? '<th class="d">Établissements SIRENE</th>' : ""}</tr></thead>
        <tbody>${coms.map(c => `<tr data-code="${c.code}"><td><a class="lien" href="#/communes/${c.code}">${esc(c.nom)}</a></td>
          <td class="num d">${c.nb == null ? "s" : nb(c.nb)}</td><td class="num d">${c.nb10 == null || !c.nb10 ? "–" : evol(c.nb, c.nb10)}</td>
          <td class="num d">${ha(c.sau)}</td><td class="num d">${c.saumoy == null ? "–" : `${d1(c.saumoy)} ha`}</td><td class="num d">${c.pbsmoy == null ? "–" : `${nb(Math.round(c.pbsmoy))} k€`}</td>
          <td>${c.otex ? `<span class="pastille" style="background:${OTEX_COULEURS[c.otex] || "#999"}"></span> ${esc(c.otexLib)}` : "–"}</td><td class="num d">${c.ugb == null ? "s" : nb(c.ugb)}</td>
          ${B ? `<td class="num d">${nb(c.bioNb || 0)}</td><td class="num d">${c.partBio == null ? (c.bioNb ? "s" : "–") : pc(100 * c.partBio)}</td>` : ""}
          ${P ? `<td class="num d">${ha(c.rpgTotal)}</td>` : ""}${S ? `<td class="num d">${nb(c.sirene)}</td>` : ""}</tr>`).join("")}</tbody>
        ${T ? `<tfoot><tr><td><b>Territoire</b></td><td class="num d"><b>${nb(T.nbexpl20)}</b></td><td class="num d">${T.nbexpl10 ? evol(T.nbexpl20, T.nbexpl10) : "–"}</td>
          <td class="num d"><b>${ha(T.sau20)}</b></td><td class="num d">${d1(T.saumoy20)} ha</td><td class="num d">${nb(Math.round(T.pbsmoy20))} k€</td><td></td><td class="num d">${auMoins(T, "ugbtot20")}${nb(T.ugbtot20)}</td>
          ${B ? `<td class="num d">${nb(B.nb.at(-1))}</td><td class="num d">${pB == null ? "–" : pc(100 * pB, 1)}</td>` : ""}${P ? `<td class="num d">${ha(P.total)}</td>` : ""}${S ? `<td class="num d">${nb(S.n)}</td>` : ""}</tr></tfoot>` : ""}</table></div>
      <p class="note petit">« s » : valeur couverte par le secret statistique. L'évolution du nombre d'exploitations depuis 2010 est déduite de la SAU et de la SAU moyenne de 2010.</p>
      <p class="note petit">Sources : ${aRA() ? `Agreste, recensement agricole 2020 (Cartostat, téléchargé le ${dateLongue(agriculture.ra2020.date_telechargement)})` : ""}${B ? ` ; Agence Bio, données communales ${B.annees[0]}-${anB}` : ""}${P ? ` ; IGN, registre parcellaire graphique ${mil || ""}` : ""}${aActivites() ? " ; Insee, répertoire SIRENE" : ""}.</p></div>
    ${pied()}`;

  if (T) carteOtex(coms);
  $("ag-xlsx").onclick = () => exporter(coms, B, P, fam);
}

/* Carte des communes colorées selon leur spécialisation (valeur catégorielle : aplats de couleurs distinctes). */
function carteOtex(coms){
  const par = Object.fromEntries(coms.map(c => [c.code, c]));
  const carte = L.map("ag-carte", {zoomControl:false, attributionControl:false, dragging:false, scrollWheelZoom:false, doubleClickZoom:false,
    boxZoom:false, keyboard:false, touchZoom:false, zoomSnap:0});
  const couche = L.geoJSON(communesGJ, {style:f => ({color:"#fff", weight:1.2, fillOpacity:1, fillColor:OTEX_COULEURS[par[f.properties.code]?.otex] || "#eee"}),
    onEachFeature:(f, l) => { const c = par[f.properties.code];
      l.bindTooltip(`<b>${esc(f.properties.nom)}</b><br>${esc(c?.otexLib || "Spécialisation inconnue")}${c?.nb ? `<br>${nb(c.nb)} exploitation${c.nb > 1 ? "s" : ""}, ${ha(c.sau)}` : ""}`, {sticky:true});
      l.on("click", () => { location.hash = `#/communes/${f.properties.code}`; });
      l.on("mouseover", () => l.setStyle({color:"#1e1e1e", weight:2}).bringToFront());
      l.on("mouseout", () => l.setStyle({color:"#fff", weight:1.2})); }}).addTo(carte);
  carte.fitBounds(couche.getBounds(), {padding:[4, 4]});
}

function exporter(coms, B, P, fam){
  const wb = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(wb, feuille(coms.map(c => ({...c, partBio:c.partBio == null ? "" : Math.round(1000 * c.partBio) / 10,
    p55:c.r?.cexcoexp55an20 ?? "", prairies:c.r?.partprairie20 ?? ""})), [["code", "Code commune"], ["nom", "Commune"], ["nb", "Exploitations 2020"],
    ["nb10", "Exploitations 2010 (estimation)"], ["sau", "SAU 2020 (ha)"], ["saumoy", "SAU moyenne (ha)"], ["pbsmoy", "PBS moyenne (k€)"],
    ["otexLib", "Spécialisation (OTEX)"], ["ugb", "UGB"], ["etp", "Emploi (ETP)"], ["p55", "Chefs de 55 ans ou plus (%)"], ["prairies", "Part des prairies dans la SAU (%)"],
    ["bioNb", "Exploitations bio"], ["bioSurf", "Surfaces bio et conversion (ha)"], ["partBio", "Part bio de la SAU (%)"],
    ["rpgTotal", "Surface déclarée PAC (ha)"], ["rpgBio", "dont bio (ha)"], ["sirene", "Établissements SIRENE (section A)"]]), "Communes");
  if (B) XLSX.utils.book_append_sheet(wb, feuille(B.annees.map((a, i) => ({a, nb:B.nb[i], ab:Math.round(B.ab[i]), conv:Math.round(B.conv[i]), secrets:B.secrets[i]})),
    [["a", "Année"], ["nb", "Exploitations bio"], ["ab", "Surfaces certifiées bio (ha)"], ["conv", "Surfaces en conversion (ha)"], ["secrets", "Communes au secret"]]), "Bio");
  if (P) XLSX.utils.book_append_sheet(wb, feuille(coms.filter(c => c.rpgTotal).map(c => ({nom:c.nom, ...Object.fromEntries(rpg(c.code).surf.map((v, i) => [`f${i}`, v])), total:c.rpgTotal})),
    [["nom", "Commune"], ...fam.map((f, i) => [`f${i}`, `${f} (ha)`]), ["total", "Total (ha)"]]), "Cultures PAC");
  XLSX.writeFile(wb, `agriculture_ncpa_${jour()}.xlsx`);
}

/* Encart de la fiche commune (repris dans la fiche PDF). */
export function encartAgriculture(code){
  if (!aAgri()) return "";
  const r = ra(code), b = aBio() ? bio(code) : null, p = aRPG() ? rpg(code) : null, pB = partBio(code), fam = rpgFamilles();
  if (!r?.nbexpl20 && !b?.nb.at(-1) && !p?.total) return "";
  const prem = p?.total ? p.surf.map((v, i) => [v, i]).sort((a, c) => c[0] - a[0]).filter(([v]) => v).slice(0, 3) : [];
  return `<div class="bloc"><h3>Agriculture</h3><div class="gros">
    ${r ? k(r.nbexpl20 == null ? "s" : nb(r.nbexpl20), `exploitations en 2020${r.nbexpl10 && r.nbexpl20 != null ? `<br>${evol(r.nbexpl20, r.nbexpl10)} depuis 2010` : ""}`) : ""}
    ${r?.sau20 != null ? k(ha(r.sau20), `de SAU${r.saumoy20 != null ? `<br>${d1(r.saumoy20)} ha par exploitation` : ""}`) : ""}
    ${r?.otex ? k(`<span class="pastille" style="background:${OTEX_COULEURS[r.otex] || "#999"}"></span> ${esc(otexLib(r.otex))}`, "spécialisation de la commune") : ""}
    ${b ? k(nb(b.nb.at(-1)), `exploitations bio en ${b.annees.at(-1)}${pB != null ? `<br>${pc(100 * pB)} de la SAU` : ""}`) : ""}
    ${p?.total ? k(ha(p.total), `déclarés à la PAC${agriculture.rpg.millesime ? ` en ${agriculture.rpg.millesime}` : ""}`) : ""}</div>
    ${prem.length ? `<p class="note">Principales cultures déclarées : ${prem.map(([v, i]) => `${esc(fam[i].toLowerCase())} (${pc(100 * v / p.total)})`).join(", ")}.</p>` : ""}
    <p class="note petit">Recensement agricole 2020 (Agreste, commune du siège), Agence Bio, registre parcellaire graphique (IGN). « s » : secret statistique.
      <a class="lien no-print" href="#/themes/agriculture">Voir l'agriculture sur tout le territoire →</a></p></div>`;
}
