# -*- coding: utf-8 -*-
"""
Annonces du BODACC sur le territoire
====================================
Créations, immatriculations, radiations, procédures collectives et ventes de fonds publiées
au Bulletin officiel des annonces civiles et commerciales (API Opendatasoft de la DILA, sans clé).

Chaque nuit, on redemande les 10 derniers jours (24 mois au premier passage), on fusionne avec
data/bodacc.csv et on garde 2 ans d'historique. Un avis rectificatif remplace l'annonce qu'il
corrige ; un avis d'annulation la supprime.

Une annonce est gardée si sa ville est une commune de l'EPCI, ou si son SIREN est dans l'annuaire
(les codes postaux du territoire couvrent aussi des communes voisines).
"""
import datetime
import json
import time

import pandas as pd
import requests

import re

from localisation import API_ANNUAIRE, CADENCE_ANNUAIRE, _get, ecrire_cache, executer, lire_cache, mots
from referentiels import TRANCHES, type_structure

API_BODACC = ("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/"
              "annonces-commerciales/exports/json")
API_COMMUNES_DELEGUEES = "https://geo.api.gouv.fr/communes_associees_deleguees"
FAMILLES = ("creation", "immatriculation", "radiation", "collective", "vente")
RECOUVREMENT = 10            # jours redemandés à chaque passage (annonces publiées en retard, rectificatifs)
PREMIER_PASSAGE = 730        # jours collectés la première fois
COLONNES = ["id", "date", "famille", "evenement", "detail", "nom", "siren", "forme_juridique", "personne_physique",
            "activite", "commune", "code_commune", "code_postal", "type_avis", "url"]
# Colonnes recalculées à chaque passage (l'annuaire et les effectifs évoluent)
ENRICHIES = ["sci", "effectif", "effectif_min", "effectif_max", "annee_effectif", "source_effectif"]
VALIDITE_ENTREPRISES = 90    # jours avant de redemander l'effectif d'une entreprise hors annuaire
SRC_TERRITOIRE, SRC_ENTREPRISE = "Établissements du territoire", "Entreprise (dernier effectif connu)"

CREATION, IMMAT, RADIATION, VENTE = "Création", "Immatriculation", "Radiation", "Vente de fonds"
OUVERTURE, LIQUIDATION, PLAN = "Ouverture de sauvegarde ou de redressement", "Liquidation judiciaire", "Plan de redressement ou de sauvegarde"
CLOTURE, SUIVI = "Clôture de procédure", "Suivi de procédure"


def log(m):
    print(m, flush=True)


# ---------------------------------------------------------------------------
# Lecture d'une annonce
# ---------------------------------------------------------------------------
def _json(v):
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v) if v else {}
    except (TypeError, ValueError):
        return {}


def _liste(v):
    return v if isinstance(v, list) else ([v] if v else [])


def _texte(v):
    """Texte lisible d'un champ qui peut être une chaîne, un dict ou une liste."""
    if isinstance(v, dict):
        return " ; ".join(filter(None, (_texte(x) for x in v.values())))
    if isinstance(v, list):
        return " ; ".join(filter(None, (_texte(x) for x in v)))
    return str(v or "").strip()


def _court(t, n=300):
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


# Décision énoncée au début du complément d'un « Autre jugement… ». Seul le début compte : la suite cite
# souvent d'autres décisions (« Dépôt de l'état des créances - Prononce la liquidation… »).
_JUGEMENT = r"^(?:jugement\s+)?"
DECISIONS = [
    (re.compile(_JUGEMENT + r"(?:prononçant la cl[ôo]ture|cl[ôo]tur(?:e|ant)\b)", re.I), CLOTURE),
    (re.compile(_JUGEMENT + r"prononçant la résolution du plan et prononçant la liquidation", re.I), LIQUIDATION),
    (re.compile(_JUGEMENT + r"(?:ouvre|ouvrant|prononce|prononçant)\s+(?:l'ouverture de\s+)?(?:les opérations de\s+)?"
                r"(?:la |une )?(?:procédure de )?liquidation", re.I), LIQUIDATION),
    (re.compile(_JUGEMENT + r"(?:ouvre|ouvrant|prononce|prononçant)\s+(?:l'ouverture de\s+)?(?:la |une |le )?"
                r"(?:procédure de )?(?:redressement|sauvegarde)", re.I), OUVERTURE),
    (re.compile(_JUGEMENT + r"(?:arrête|arrêtant|adopte|adoptant)\s+(?:le|un) plan de (?:redressement|sauvegarde)", re.I), PLAN),
]


def evenement_procedure(nature, complement=""):
    """Catégorie d'un jugement de procédure collective, d'après sa nature ; quand celle-ci ne dit rien
    (« Autre jugement et ordonnance », « Autre jugement prononçant »), d'après le début du complément."""
    n = nature.lower()
    if "créance" in n or "creance" in n or "état des" in n:
        return SUIVI                         # « Liste des créances nées après le jugement d'ouverture… »
    if "clôture" in n or "cloture" in n:
        return CLOTURE
    if "liquidation" in n:
        return LIQUIDATION                   # ouverture, conversion, résolution du plan et liquidation
    if ("ouverture" in n or "conversion" in n) and ("redressement" in n or "sauvegarde" in n):
        return OUVERTURE
    if "plan" in n:
        return PLAN
    if n.startswith("autre jugement"):
        debut = " ".join(complement.replace("’", "'").split())
        return next((evt for motif, evt in DECISIONS if motif.match(debut)), SUIVI)
    return SUIVI


_DETAIL_AUTRE = re.compile(r"^(Autre jugement[^.]*?)(?: du \d{2}/\d{2}/\d{4})?\. (.*)$", re.S)


def reclasser(t):
    """Reprend le classement des « Autre jugement… » déjà enregistrés en simple suivi, d'après leur détail
    (les annonces de plus de RECOUVREMENT jours ne sont pas redemandées au BODACC)."""
    def evenement(famille, evt, detail):
        m = _DETAIL_AUTRE.match(detail) if famille == "collective" and evt == SUIVI else None
        return evenement_procedure(m[1], m[2]) if m else evt
    return t.assign(evenement=[evenement(*x) for x in zip(t["famille"], t["evenement"], t["detail"])])


def id_precedent(r):
    """Identifiant de l'annonce visée par un rectificatif ou une annulation (ex. « B202602061701 »)."""
    p = _json(r.get("parutionavisprecedent"))
    pub, num, ann = str(p.get("nomPublication", "")), p.get("numeroParution"), p.get("numeroAnnonce")
    if not (pub and num and ann):
        return ""
    return f"{pub.strip()[-1:]}{num}{ann}"


def lire_annonce(r):
    fam = r.get("familleavis", "")
    personnes = _liste(_json(r.get("listepersonnes")).get("personne"))
    p = personnes[0] if personnes else {}
    etabs = _liste(_json(r.get("listeetablissements")).get("etablissement"))
    e = etabs[0] if etabs else {}
    acte = _json(r.get("acte"))
    pp = p.get("typePersonne") == "pp"
    registre = [x for x in _liste(r.get("registre")) if str(x).isdigit() and len(str(x)) == 9]

    if fam == "creation":
        evt = CREATION
        detail = _texte((acte.get("creation") or {}).get("categorieCreation")) or _texte(acte.get("descriptif"))
    elif fam == "immatriculation":
        evt = IMMAT
        detail = _texte((acte.get("immatriculation") or {}).get("categorieImmatriculation")) or _texte(acte.get("descriptif"))
    elif fam == "radiation":
        evt, detail = RADIATION, _texte(_json(r.get("radiationaurcs")))
    elif fam == "vente":
        evt = VENTE
        prec = _liste(_json(r.get("listeprecedentproprietaire")).get("personne"))
        ancien = (prec[0].get("denomination") or " ".join(filter(None, [prec[0].get("prenom"), prec[0].get("nom")]))) if prec else ""
        detail = "; ".join(filter(None, [_texte(e.get("origineFonds")), f"précédent propriétaire : {ancien}" if ancien else ""]))
    else:
        j = _json(r.get("jugement"))
        nature = _texte(j.get("nature"))
        complement = _texte(j.get("complementJugement"))
        evt = evenement_procedure(nature, complement)
        date_j = str(j.get("date") or "")[:10]
        detail = nature + (f" du {'/'.join(reversed(date_j.split('-')))}" if date_j else "")
        if complement:
            detail += ". " + complement

    return {
        "id": r.get("id", ""), "date": str(r.get("dateparution", ""))[:10], "famille": fam, "evenement": evt,
        "detail": _court(detail), "nom": _court(r.get("commercant"), 150), "siren": ";".join(dict.fromkeys(registre)),
        "forme_juridique": "Personne physique" if pp else _texte(p.get("formeJuridique")),
        "personne_physique": "Oui" if pp else "Non",
        "activite": _court(_texte(e.get("activite")) or _texte(p.get("activite")), 200),
        "_ville": str(r.get("ville") or ""), "code_postal": str(r.get("cp") or ""),
        "type_avis": {"annonce": "Avis initial", "rectificatif": "Rectificatif"}.get(r.get("typeavis"), r.get("typeavis_lib", "")),
        "url": r.get("url_complete", ""), "_precedent": id_precedent(r) if r.get("typeavis") != "annonce" else "",
    }


# ---------------------------------------------------------------------------
# SCI et effectifs
# ---------------------------------------------------------------------------
SCI_NOM = re.compile(r"^\s*S\.?\s?C\.?\s?I\b", re.I)
SCI = "Société civile immobilière (SCI)"


def fiche_entreprise(s, siren):
    """Tranche d'effectif et nature juridique d'une entreprise, même fermée (API Recherche d'entreprises)."""
    d = _get(s, API_ANNUAIRE, {"q": siren, "minimal": "true", "per_page": 1}, CADENCE_ANNUAIRE)
    if d is None:
        return None
    for r in d.get("results") or []:
        if r.get("siren") == siren:
            return (str(r.get("tranche_effectif_salarie") or "NN"), str(r.get("annee_tranche_effectif_salarie") or ""),
                    str(r.get("nature_juridique") or ""))
    return "", "", ""


def enrichir(tout, etablissements, data):
    """Ajoute SCI et effectif à chaque annonce.
    Entreprise de l'annuaire : effectif de ses établissements du territoire.
    Sinon (souvent fermée, liquidée, radiée) : dernier effectif connu de l'entreprise entière."""
    et = etablissements
    locaux = {s: g for s, g in et.groupby("siren")}
    premiers = [next((x for x in s.split(";") if x in locaux), s.split(";")[0]) for s in tout["siren"]]

    fichier = data / "entreprises_cache.csv"
    cache = lire_cache(fichier, ["tranche", "annee", "nature_juridique", "date"])
    aujourd_hui = datetime.date.today()
    taches = {s: (s,) for s in set(premiers) if s and s not in locaux and (
        s not in cache or (aujourd_hui - datetime.date.fromisoformat(cache[s][3])).days > VALIDITE_ENTREPRISES)}
    if taches:
        log(f"   effectifs : {len(taches)} entreprises hors annuaire à interroger")
    res, _ = executer(taches, fiche_entreprise, "effectifs (Recherche d'entreprises)", paralleles=4)
    for k, v in res.items():
        cache[k] = (*v, aujourd_hui.isoformat())
    ecrire_cache(fichier, cache, ["tranche", "annee", "nature_juridique", "date"])

    def entier(x):
        try:
            return int(float(x))
        except (TypeError, ValueError):
            return None

    lignes = []
    for siren, forme, nom in zip(premiers, tout["forme_juridique"], tout["nom"]):
        sci = "civile immobili" in forme.lower() or bool(SCI_NOM.match(nom))
        eff, emin, emax, annee, src = "Non renseigné", "", "", "", ""
        if siren in locaux:
            g = locaux[siren]
            sci = sci or (g["categorie_juridique"].map(type_structure) == SCI).any()
            mins = [m for m in map(entier, g["effectif_min"]) if m is not None]
            maxs = [m for m in map(entier, g["effectif_max"]) if m is not None]
            src = SRC_TERRITOIRE
            if mins:
                emin, emax = sum(mins), sum(maxs)
                annee = max((a for a in g["annee_effectif"] if a), default="")
                eff = g["tranche_libelle"].iloc[0] if len(g) == 1 else \
                    (f"{emin} à {emax} salariés" if emin != emax else f"{emin} salarié{'s' if emin > 1 else ''}") + \
                    f" ({len(g)} établissements)"
        elif siren in cache and cache[siren][0]:
            tranche, annee, nj, _ = cache[siren]
            sci = sci or type_structure(nj) == SCI
            lib, emin, emax = TRANCHES.get(tranche, TRANCHES["NN"])
            emin, emax = ("" if emin is None else emin), ("" if emax is None else emax)
            eff, src = lib, SRC_ENTREPRISE
        lignes.append(("Oui" if sci else "Non", eff, emin, emax, annee, src if emin != "" else ""))
    return pd.concat([tout.reset_index(drop=True), pd.DataFrame(lignes, columns=ENRICHIES)], axis=1)


# ---------------------------------------------------------------------------
# Collecte
# ---------------------------------------------------------------------------
def _cle_commune(nom):
    return " ".join("saint" if m == "st" else "sainte" if m == "ste" else m for m in mots(nom))


def _exporter(where):
    for essai in range(3):
        try:
            r = requests.get(API_BODACC, params={"where": where}, timeout=180)
            if r.status_code == 200:
                return r.json()
            log(f"   BODACC : erreur {r.status_code} {r.text[:150]}")
        except (requests.RequestException, ValueError) as e:
            log(f"   BODACC : {e}")
        time.sleep(10 * (essai + 1))
    raise RuntimeError("API BODACC indisponible")


def collecter_bodacc(gj, etablissements, data, jours_historique=730):
    """Met à jour data/bodacc.csv. `etablissements` : le tableau de l'annuaire (siren, siret, siege, commune…)."""
    fichier = data / "bodacc.csv"
    ancien = pd.read_csv(fichier, dtype=str, keep_default_na=False).reindex(columns=COLONNES, fill_value="") \
        if fichier.exists() else pd.DataFrame(columns=COLONNES)
    ancien = reclasser(ancien)
    aujourd_hui = datetime.date.today()
    depuis = (datetime.date.fromisoformat(ancien["date"].max()) - datetime.timedelta(days=RECOUVREMENT)) \
        if len(ancien) else aujourd_hui - datetime.timedelta(days=PREMIER_PASSAGE)

    communes = {_cle_commune(f["properties"]["nom"]): (f["properties"]["nom"], f["properties"]["code"]) for f in gj["features"]}
    deps = sorted({f["properties"]["code"][:3 if f["properties"]["code"].startswith("97") else 2] for f in gj["features"]})
    # Anciennes communes associées ou déléguées (« Saint-Aubin-Lébizay ») rattachées à une commune de l'EPCI
    par_code = {code: (nom, code) for nom, code in communes.values()}
    try:
        for dep in deps:
            r = requests.get(API_COMMUNES_DELEGUEES, params={"codeDepartement": dep, "fields": "nom,chefLieu"}, timeout=60)
            r.raise_for_status()
            for c in r.json():
                if c.get("chefLieu") in par_code:
                    communes.setdefault(_cle_commune(c["nom"]), par_code[c["chefLieu"]])
    except (requests.RequestException, ValueError) as e:
        log(f"   ⚠ communes déléguées non lues ({e}) : seules les communes actuelles sont reconnues")
    cps = sorted({c for f in gj["features"] for c in f["properties"].get("codesPostaux", [])})
    liste = lambda xs: ", ".join(f"'{x}'" for x in xs)
    base = f"numerodepartement in ({liste(deps)}) and dateparution >= date'{depuis.isoformat()}' and familleavis in ({liste(FAMILLES)})"

    brut = _exporter(f"{base} and cp in ({liste(cps)})")
    annulations = _exporter(f"{base} and typeavis = 'annulation'")   # sans ville ni code postal
    log(f"   BODACC depuis le {depuis:%d/%m/%Y} : {len(brut)} annonces sur les codes postaux, {len(annulations)} annulations")

    # Rattachement au territoire : ville de l'EPCI, sinon SIREN connu de l'annuaire (siège de préférence)
    et = etablissements.sort_values("siege", ascending=False).drop_duplicates("siren")
    par_siren = dict(zip(et["siren"], zip(et["commune"], et["code_commune"])))
    nouvelles = []
    for r in brut:
        a = lire_annonce(r)
        lieu = next((communes[k] for k in (_cle_commune(v) for v in a["_ville"].split(",")) if k in communes), None)
        if lieu is None:
            lieu = next((par_siren[s] for s in a["siren"].split(";") if s in par_siren), None)
        if lieu is None:
            continue
        a["commune"], a["code_commune"] = lieu
        nouvelles.append(a)

    df = pd.DataFrame(nouvelles, columns=COLONNES + ["_precedent"])
    remplaces = set(df.loc[df["_precedent"] != "", "_precedent"]) | {id_precedent(r) for r in annulations}
    tout = pd.concat([ancien[COLONNES], df[COLONNES]], ignore_index=True).drop_duplicates("id", keep="last")
    avant = len(tout)
    tout = tout[~tout["id"].isin(remplaces - {""})]
    limite = (aujourd_hui - datetime.timedelta(days=jours_historique)).isoformat()
    tout = tout[tout["date"] >= limite].sort_values(["date", "id"], ascending=False)
    tout = enrichir(tout, etablissements, data)
    tout.to_csv(fichier, index=False, lineterminator="\n")
    log(f"   BODACC : {len(df)} annonces du territoire lues, {avant - len(tout)} retirées "
        f"(rectifiées, annulées ou trop anciennes), {len(tout)} conservées")
    log(f"   BODACC : {int((tout['sci'] == 'Oui').sum())} annonces de SCI, "
        f"{int((tout['source_effectif'] != '').sum())} avec un effectif connu")
    return {"date_max": tout["date"].max() if len(tout) else "", "nb_annonces": int(len(tout)),
            "par_evenement": {k: int(v) for k, v in tout["evenement"].value_counts().items()}}
