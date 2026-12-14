/* Guide de visite : fenêtre d'accueil présentant les volets du site.
   Affiché à chaque arrivée, sauf si la case « Ne plus afficher » a été cochée (choix gardé dans le navigateur).
   Le bouton boussole de l'en-tête le rouvre à tout moment. */
const CLE = "guide-masque";
const dlg = document.getElementById("guide");
const btn = document.getElementById("btn-guide");
const caseMasquer = document.getElementById("gd-masquer");

const masque = () => { try { return localStorage.getItem(CLE) === "1"; } catch(e){ return false; } };

function ouvrir(){
  if (!dlg || dlg.open) return;
  caseMasquer.checked = masque();
  dlg.showModal();
}

if (dlg){
  // Un lien vers une page ferme le guide ; la navigation se fait par l'adresse (#/…)
  dlg.addEventListener("click", ev => {
    if (ev.target === dlg || ev.target.closest("a[href^='#/'], [data-gd-fermer]")) dlg.close();
  });
  // Le choix est enregistré dès que la case change (même si l'onglet est fermé avec le guide ouvert)
  caseMasquer.addEventListener("change", () => {
    try { caseMasquer.checked ? localStorage.setItem(CLE, "1") : localStorage.removeItem(CLE); } catch(e){}
  });
  dlg.addEventListener("close", () => btn?.focus({preventScroll:true}));
  btn?.addEventListener("click", ouvrir);
  if (!masque()) ouvrir();
}
