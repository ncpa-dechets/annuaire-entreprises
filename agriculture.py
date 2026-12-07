# -*- coding: utf-8 -*-
"""
Agriculture du territoire (data/agriculture.json)
=================================================
Trois sources publiques, sans clé, réunies dans un seul fichier :

  ra2020 : recensement agricole 2020 d'Agreste, par commune (siège de l'exploitation).
           • Cartostat (Géoclip du ministère) : exploitations, SAU, PBS, spécialisation (OTEX), emploi,
             âge des chefs d'exploitation, cheptels, part des cultures. Valeurs de la France en référence.
           • Tableau RA2020_1013 (« SAU par commune ») : SAU et grandes familles de surfaces, pour la
             référence départementale, que Cartostat ne sert pas.
           Le recensement est décennal : téléchargé une fois, puis tous les 180 jours.
  bio    : Agence Bio, exploitations et surfaces certifiées bio ou en conversion par commune et par
           année depuis 2008 (commune du site), et producteurs par production principale.
  rpg    : registre parcellaire graphique (déclarations PAC de l'année, IGN), parcelles de l'EPCI
           rattachées à une commune par leur centre et regroupées en familles de cultures.

Secret statistique : les valeurs masquées (-99999 dans Cartostat, « NC » à l'Agence Bio) deviennent null.
Chaque source est mise à jour séparément : si l'une échoue, son bloc précédent est conservé.

À la main :  python agriculture.py
"""
import csv
import datetime
import io
import json
import re
import ssl
import tempfile
import time
import zipfile
from pathlib import Path

import certifi
import requests

from referentiels import OTEX12, RPG_FAMILLES

FICHIER = "agriculture.json"
UA = {"User-Agent": "Mozilla/5.0 (compatible; annuaire-entreprises-ncpa)"}
DELAIS = {"ra2020": 180, "bio": 30, "rpg": 30}

CARTOSTAT = "https://stats.agriculture.gouv.fr/cartostat/GC_infosel.php"
# Le serveur de Cartostat n'envoie pas son certificat intermédiaire : on le prend à l'adresse indiquée dans son
# certificat (« CA Issuers ») et on l'ajoute aux autorités de certifi. La chaîne reste vérifiée jusqu'à la racine.
INTERMEDIAIRE = "http://crt.harica.gr/HARICA-GEANT-TLS-R1.cer"
# Jeu Cartostat -> un indicateur du jeu (la requête renvoie tous les indicateurs du jeu avec allindics=1)
JEUX = {"stru_2020_1": "nbexpl20", "otex_2020_1": "otefda20", "empl_2020_1": "etp20", "empl_2020_2": "cexcoex20",
        "elev_2020_1": "ugbtot20", "elev_2020_2": "vaclait20", "elev_2020_3": "nbpoulespond20",
        "cult_2020_1": "partprairie20_", "cult_2020_2": "partprairieperm20_"}
# Codes de Cartostat : -99999 secret statistique, -9999 sans objet, -999999 non calculable (aucune exploitation)
SECRETS = {-999999, -99999, -9999, "-999999", "-99999", "-9999"}
RA1013 = "https://agreste.agriculture.gouv.fr/agreste-web/download/publication/publie/RA2020_1013/RA2020_1013_SAU_Communes.zip"

AGENCE_BIO = "https://www.data.gouv.fr/api/1/datasets/surfaces-cheptels-et-nombre-doperateurs-bio-a-la-commune/"

WFS = "https://data.geopf.fr/wfs/ows"
RPG_COUCHE = "RPG.LATEST:parcelles_graphiques"
RPG_PAGE = 1000


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
def valeur(v):
    """Valeur Cartostat ou Agence Bio : nombre, code (chaîne) ou None si secret ou absent."""
    if v is None or v in SECRETS or v == "NC" or v == "":
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        x = float(str(v).replace(",", "."))
        return int(x) if x.is_integer() else x
    except ValueError:
        return str(v)


def _age(bloc):
    try:
        return (datetime.date.today() - datetime.date.fromisoformat(bloc["date_telechargement"])).days
    except (KeyError, TypeError, ValueError):
        return 10 ** 6


def _get(url, params=None, timeout=120, **kw):
    for tentative in range(3):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout, **kw)
            if r.status_code in (429, 502, 503, 504) and tentative < 2:
                time.sleep(3 * (tentative + 1))
                continue
            r.raise_for_status()
            return r
        except requests.ConnectionError:
            if tentative == 2:
                raise
            time.sleep(3 * (tentative + 1))
    raise RuntimeError(f"échec de {url}")


# ---------------------------------------------------------------------------
# Recensement agricole 2020 (Agreste)
# ---------------------------------------------------------------------------
_BUNDLE = None


def _autorites_cartostat():
    """Fichier d'autorités : celles de certifi plus l'intermédiaire de Cartostat (téléchargé une fois)."""
    global _BUNDLE
    if _BUNDLE is None:
        brut = _get(INTERMEDIAIRE, timeout=60).content
        pem = brut.decode("ascii") if brut.lstrip().startswith(b"-----BEGIN") else ssl.DER_cert_to_PEM_cert(brut)
        f = Path(tempfile.gettempdir()) / "cartostat_autorites.pem"
        f.write_text(Path(certifi.where()).read_text(encoding="utf-8") + "\n" + pem, encoding="utf-8")
        _BUNDLE = str(f)
    return _BUNDLE


def _cartostat(code, jeu, indic):
    """{indicateur: valeur} de la commune et de la France pour un jeu Cartostat."""
    r = _get(CARTOSTAT, {"lang": "fr", "allindics": 1, "obs": "main", "nivgeo": "com2020", "view": "map11",
                         "codgeo": code, "dataset": jeu, "indic": indic}, timeout=60, verify=_autorites_cartostat())
    lignes = r.json()["content"]["data"].get(jeu, [])
    out = {}
    for ligne in lignes:
        zone = "france" if ligne.get("territory", "").startswith("fra@") else "commune"
        # Les codes OTEX restent des chaînes (« 0000 » = sans exploitation)
        out[zone] = {k.rstrip("_"): (None if v in SECRETS or v is None else str(v)) if k.startswith("otef") else valeur(v)
                     for k, v in ligne.items() if k != "territory"}
    return out


def _cellules(ligne):
    out = []
    for m in re.finditer(r"<table:table-cell([^>]*?)(/>|>(.*?)</table:table-cell>)", ligne, re.S):
        rep = re.search(r'number-columns-repeated="(\d+)"', m.group(1))
        texte = re.sub(r"<[^>]+>", "", m.group(3) or "")
        out += [texte] * min(int(rep.group(1)) if rep else 1, 20)
    return out


def lire_ra1013(contenu_zip, codes, departement):
    """Tableau RA2020_1013 (ODS dans un zip) : {communes: {code: [sau, céréales-oléoprotéagineux, prairies, cultures
    permanentes]}, departement: [mêmes sommes]}."""
    z = zipfile.ZipFile(io.BytesIO(contenu_zip))
    ods = zipfile.ZipFile(io.BytesIO(z.read(next(n for n in z.namelist() if n.lower().endswith(".ods")))))
    xml = ods.read("content.xml").decode("utf-8")
    m = re.search(r'<table:table table:name="RA2020_1013_SAU_Communes".*?</table:table>', xml, re.S)
    if not m:
        raise RuntimeError("feuille RA2020_1013_SAU_Communes introuvable")
    communes, dep = {}, [0.0, 0.0, 0.0, 0.0]
    for ligne in re.findall(r"<table:table-row[^>]*>.*?</table:table-row>", m.group(0), re.S):
        c = _cellules(ligne)
        if len(c) < 10 or not re.fullmatch(r"\d[\dAB]\d{3}", c[0]):
            continue
        vals = [valeur(x) for x in c[6:10]]
        if c[2] == departement:
            dep = [d + (v or 0) for d, v in zip(dep, vals)]
        if c[0] in codes:
            communes[c[0]] = vals
    return {"communes": communes, "departement": [round(x) for x in dep]}


def ajouter_surfaces(bloc, codes, departement, journal=print, essais=3):
    """Ajoute au bloc ra2020 la SAU du département (tableau RA2020_1013). Le serveur d'Agreste répond parfois
    « 400 » par intermittence : on réessaie, et un échec ne bloque pas le reste (la référence est accessoire)."""
    for essai in range(essais):
        try:
            surf = lire_ra1013(_get(RA1013, timeout=180).content, set(codes), departement)
            bloc["surfaces"] = {"source": "Agreste – RA2020, tableau RA2020_1013", "dep_code": departement,
                                "champs": ["sau", "cereales_oleoprot", "prairies", "cultures_perm"], **surf}
            return True
        except Exception as e:
            if essai == essais - 1:
                journal(f"   ⚠ tableau RA2020_1013 indisponible ({type(e).__name__} : {e})")
            else:
                time.sleep(5 * (essai + 1))
    return False


def collecter_ra2020(codes, departement, journal=print, pause=0.2):
    champs, communes, france = [], {}, {}
    for code in codes:
        ligne = {}
        for jeu, indic in JEUX.items():
            res = _cartostat(code, jeu, indic)
            ligne.update(res.get("commune", {}))
            if code == codes[0]:
                france.update(res.get("france", {}))
            time.sleep(pause)
        for k in ligne:
            if k not in champs:
                champs.append(k)
        communes[code] = ligne
    if not any(v.get("nbexpl20") for v in communes.values()):
        raise RuntimeError("Cartostat n'a renvoyé aucune exploitation")
    bloc = {"date_telechargement": datetime.date.today().isoformat(),
            "source": "Agreste – Recensement agricole 2020 (Cartostat)", "champs": champs,
            "communes": {c: [v.get(k) for k in champs] for c, v in communes.items()},
            "france": [france.get(k) for k in champs], "otex12": OTEX12}
    ajouter_surfaces(bloc, codes, departement, journal)
    journal(f"   recensement agricole 2020 : {sum((v.get('nbexpl20') or 0) for v in communes.values())} exploitations, "
            f"{len(champs)} indicateurs pour {len(communes)} communes")
    return bloc


# ---------------------------------------------------------------------------
# Agence Bio
# ---------------------------------------------------------------------------
def _ressource(fin):
    info = _get(AGENCE_BIO, timeout=60).json()
    for r in info.get("resources", []):
        if r.get("url", "").endswith(fin):
            return r["url"]
    raise RuntimeError(f"ressource Agence Bio « …{fin} » introuvable")


def _lignes_csv(url):
    with requests.get(url, headers=UA, stream=True, timeout=600) as r:
        r.raise_for_status()
        r.encoding = "utf-8-sig"
        yield from csv.DictReader(l.lstrip("﻿") for l in r.iter_lines(decode_unicode=True))


def agreger_bio(lignes_sau, codes, departement):
    """Lignes du CSV des surfaces -> {annees, communes: {code: [[nb_exp, surfab, surfc123, surfbio] par année]},
    departement: [[nb_exp, surfbio connue, communes au secret] par année]}."""
    par_com, par_dep = {}, {}
    for r in lignes_sau:
        try:
            an = int(r["annee"])
        except (KeyError, ValueError):
            continue
        com = r.get("codeinseecommune", "")
        nb_exp, bio = valeur(r.get("nb_exp")) or 0, valeur(r.get("surfbio"))
        if r.get("codedepartement") == departement:
            d = par_dep.setdefault(an, [0, 0.0, 0])
            d[0] += nb_exp
            if bio is None:
                d[2] += 1
            else:
                d[1] += bio
        if com in codes:
            par_com.setdefault(com, {})[an] = [nb_exp, valeur(r.get("surfab")), valeur(r.get("surfc123")), bio]
    annees = sorted(par_dep) or sorted({a for v in par_com.values() for a in v})
    return {"annees": annees,
            "communes": {c: [v.get(a, [0, 0, 0, 0]) for a in annees] for c, v in sorted(par_com.items())},
            "departement": [[par_dep[a][0], round(par_dep[a][1], 1), par_dep[a][2]] if a in par_dep else None for a in annees]}


def agreger_operateurs(lignes, codes):
    """Producteurs bio de la dernière année, par production principale : {annee, productions: {libellé: nombre}}."""
    par_an = {}
    for r in lignes:
        if r.get("codeinseecommune") not in codes or not str(r.get("activites", "")).startswith("Production"):
            continue
        try:
            an = int(r["annee"])
        except (KeyError, ValueError):
            continue
        lib = (r.get("productionprincipale") or "Non renseigné").strip()
        lib = "Non renseigné" if lib.lower().startswith("groupe non") else lib
        d = par_an.setdefault(an, {})
        d[lib] = d.get(lib, 0) + (valeur(r.get("nboperateur")) or 0)
    if not par_an:
        return {}
    an = max(par_an)
    return {"annee": an, "productions": dict(sorted(par_an[an].items(), key=lambda x: -x[1]))}


def collecter_bio(codes, departement, journal=print):
    codes = set(codes)
    bloc = agreger_bio(_lignes_csv(_ressource("-sau.csv")), codes, departement)
    if not bloc["communes"]:
        raise RuntimeError("aucune commune du territoire dans le fichier de l'Agence Bio")
    try:
        bloc["producteurs"] = agreger_operateurs(_lignes_csv(_ressource("-operateurs.csv")), codes)
    except Exception as e:
        journal(f"   ⚠ opérateurs bio indisponibles ({type(e).__name__} : {e})")
    bloc.update({"date_telechargement": datetime.date.today().isoformat(), "source": "Agence Bio",
                 "departement_code": departement})
    der = bloc["annees"][-1]
    journal(f"   Agence Bio : {sum(v[-1][0] for v in bloc['communes'].values())} exploitations bio en {der}")
    return bloc


# ---------------------------------------------------------------------------
# Registre parcellaire graphique (IGN)
# ---------------------------------------------------------------------------
def _anneaux(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def _dans_anneau(x, y, anneau):
    dedans = False
    for i in range(len(anneau)):
        x0, y0 = anneau[i - 1][:2]
        x1, y1 = anneau[i][:2]
        if (y1 > y) != (y0 > y) and x < (x0 - x1) * (y - y1) / (y0 - y1) + x1:
            dedans = not dedans
    return dedans


def dans_polygone(x, y, geom):
    """Point dans un Polygon ou MultiPolygon GeoJSON (trous compris)."""
    return any(_dans_anneau(x, y, poly[0]) and not any(_dans_anneau(x, y, t) for t in poly[1:]) for poly in _anneaux(geom))


def centre(geom):
    """Centre (moyenne des sommets) du plus grand anneau extérieur : il suffit pour rattacher une parcelle."""
    anneaux = [p[0] for p in _anneaux(geom)]
    if not anneaux:
        return None
    a = max(anneaux, key=len)
    return sum(p[0] for p in a) / len(a), sum(p[1] for p in a) / len(a)


class Communes:
    """Recherche de la commune qui contient un point, avec un premier tri par emprise."""
    def __init__(self, gj):
        self.liste = []
        for f in gj["features"]:
            pts = [p for poly in _anneaux(f["geometry"]) for p in poly[0]]
            self.liste.append((f["properties"]["code"], f["geometry"], min(p[0] for p in pts), min(p[1] for p in pts),
                               max(p[0] for p in pts), max(p[1] for p in pts)))
        self.emprise = (min(c[2] for c in self.liste), min(c[3] for c in self.liste),
                        max(c[4] for c in self.liste), max(c[5] for c in self.liste))

    def de(self, x, y):
        for code, geom, x0, y0, x1, y1 in self.liste:
            if x0 <= x <= x1 and y0 <= y <= y1 and dans_polygone(x, y, geom):
                return code
        return None


def famille_rpg(groupe):
    try:
        g = int(groupe)
    except (TypeError, ValueError):
        return len(RPG_FAMILLES) - 1
    return next((i for i, (_, groupes) in enumerate(RPG_FAMILLES) if g in groupes), len(RPG_FAMILLES) - 1)


def agreger_rpg(parcelles, communes):
    """Parcelles GeoJSON -> {code: {surf: [ha par famille], bio: ha, total: ha, n: parcelles}}."""
    out, vus = {}, set()
    for f in parcelles:
        if f.get("id") in vus:
            continue
        vus.add(f.get("id"))
        p, c = f.get("properties") or {}, centre(f.get("geometry") or {"type": ""})
        code = communes.de(*c) if c else None
        if not code:
            continue
        ha = float(p.get("surf_parc") or 0)
        d = out.setdefault(code, {"surf": [0.0] * len(RPG_FAMILLES), "bio": 0.0, "total": 0.0, "n": 0})
        d["surf"][famille_rpg(p.get("code_group"))] += ha
        d["total"] += ha
        d["n"] += 1
        if p.get("bio") is True:
            d["bio"] += ha
    for d in out.values():
        d["surf"] = [round(x, 1) for x in d["surf"]]
        d["bio"], d["total"] = round(d["bio"], 1), round(d["total"], 1)
    return dict(sorted(out.items()))


def _millesime():
    cap = _get(WFS, {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetCapabilities"}, timeout=120).text
    i = cap.find(f"<Name>{RPG_COUCHE}</Name>")
    # Titre de la couche : « Registre parcellaire graphique (RPG) 2025 : Parcelles graphiques »
    m = re.search(r"<Title>[^<]*?((?:19|20)\d{2})", cap[i:i + 600]) if i >= 0 else None
    return int(m.group(1)) if m else None


def collecter_rpg(gj, journal=print):
    communes = Communes(gj)
    x0, y0, x1, y1 = communes.emprise
    parcelles, debut = [], 0
    while True:
        r = _get(WFS, {"SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": RPG_COUCHE,
                       "OUTPUTFORMAT": "application/json", "COUNT": RPG_PAGE, "STARTINDEX": debut,
                       "BBOX": f"{y0},{x0},{y1},{x1},urn:ogc:def:crs:EPSG::4326"}, timeout=180).json()
        page = r.get("features", [])
        parcelles += page
        debut += len(page)
        if len(page) < RPG_PAGE or debut >= (r.get("numberMatched") or 10 ** 9):
            break
    if not parcelles:
        raise RuntimeError("aucune parcelle RPG sur l'emprise du territoire")
    agr = agreger_rpg(parcelles, communes)
    bloc = {"date_telechargement": datetime.date.today().isoformat(), "millesime": _millesime(),
            "source": "IGN – Registre parcellaire graphique (déclarations PAC)",
            "familles": [f[0] for f in RPG_FAMILLES], "communes": agr}
    journal(f"   RPG {bloc['millesime'] or ''} : {sum(d['n'] for d in agr.values())} parcelles, "
            f"{round(sum(d['total'] for d in agr.values()))} ha déclarés")
    return bloc


# ---------------------------------------------------------------------------
# Assemblage
# ---------------------------------------------------------------------------
def collecter_agriculture(gj, dossier, journal=print, sources=None):
    """Écrit data/agriculture.json (bloc par bloc) et renvoie un court résumé pour meta.json."""
    fichier = Path(dossier) / FICHIER
    ancien = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    codes = sorted(f["properties"]["code"] for f in gj["features"])
    departement = codes[0][:2]
    reel = sources is None                   # sources injectées par les tests : aucun appel réseau
    sources = sources or {"ra2020": lambda: collecter_ra2020(codes, departement, journal),
                          "bio": lambda: collecter_bio(codes, departement, journal),
                          "rpg": lambda: collecter_rpg(gj, journal)}
    donnees = {"date": datetime.date.today().isoformat(), "communes": codes}
    for cle, action in sources.items():
        bloc = ancien.get(cle)
        memes = bloc and (cle != "ra2020" or set(bloc.get("communes", {})) == set(codes))
        if memes and _age(bloc) < DELAIS[cle]:
            journal(f"   {cle} : bloc de {_age(bloc)} jour(s), conservé")
            if reel and cle == "ra2020" and "surfaces" not in bloc:
                ajouter_surfaces(bloc, codes, departement, journal)
        else:
            try:
                bloc = action()
            except Exception as e:
                journal(f"   ⚠ {cle} non mis à jour ({type(e).__name__} : {e}), bloc précédent conservé")
        if bloc:
            donnees[cle] = bloc
    if not any(k in donnees for k in sources):
        raise RuntimeError("aucune donnée agricole disponible")
    with open(fichier, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, separators=(",", ":"))
    return resume(donnees)


def resume(d):
    r = {}
    ra = d.get("ra2020")
    if ra:
        i = ra["champs"].index("nbexpl20")
        r["exploitations_2020"] = sum(v[i] or 0 for v in ra["communes"].values())
    if d.get("bio"):
        r["bio_annee"] = d["bio"]["annees"][-1]
        r["exploitations_bio"] = sum(v[-1][0] for v in d["bio"]["communes"].values())
    if d.get("rpg"):
        r["rpg_millesime"] = d["rpg"].get("millesime")
    return r


if __name__ == "__main__":
    data = Path(__file__).resolve().parent / "data"
    gj = json.loads((data / "communes.geojson").read_text(encoding="utf-8"))
    print(collecter_agriculture(gj, data))
