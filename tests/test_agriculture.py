import datetime
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import agriculture as ag

CARRE = {"type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]], [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]}
GJ = {"features": [
    {"properties": {"code": "14001"}, "geometry": CARRE},
    {"properties": {"code": "14002"}, "geometry": {"type": "MultiPolygon", "coordinates": [[[[10, 0], [20, 0], [20, 10], [10, 10], [10, 0]]]]}},
]}


def parcelle(id_, x, y, ha, groupe, bio=False):
    return {"id": id_, "properties": {"surf_parc": ha, "code_group": groupe, "bio": bio},
            "geometry": {"type": "Polygon", "coordinates": [[[x - .1, y - .1], [x + .1, y - .1], [x + .1, y + .1], [x - .1, y + .1]]]}}


def ods_zip(lignes):
    """Zip contenant un petit ODS avec la feuille RA2020_1013_SAU_Communes."""
    cell = lambda v: f'<table:table-cell><text:p>{v}</text:p></table:table-cell>'
    rows = "".join(f"<table:table-row>{''.join(cell(v) for v in l)}</table:table-row>" for l in lignes)
    xml = ('<office:document-content><table:table table:name="Définitions"></table:table>'
           f'<table:table table:name="RA2020_1013_SAU_Communes">{rows}</table:table></office:document-content>')
    ods = io.BytesIO()
    with zipfile.ZipFile(ods, "w") as z:
        z.writestr("content.xml", xml)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("RA2020_1013_SAU_Communes.ods", ods.getvalue())
    return out.getvalue()


class ValeursTests(unittest.TestCase):
    def test_secrets_et_types(self):
        for v in (-99999, -9999, -999999, "-99999", "NC", "", None):
            self.assertIsNone(ag.valeur(v), v)
        self.assertEqual(ag.valeur("178.44"), 178.44)
        self.assertEqual(ag.valeur("3"), 3)
        self.assertEqual(ag.valeur(0), 0)

    def test_cartostat_garde_les_codes_otex_en_chaine(self):
        corps = {"content": {"data": {"otex_2020_1": [
            {"territory": "com2020@14001", "otefda20": "0000", "otefdd20": "1600"},
            {"territory": "fra@99", "otefda20": "-9999", "otefdd20": "-9999"}]}}}
        with patch.object(ag, "_get", return_value=Mock(json=Mock(return_value=corps))), patch.object(ag, "_autorites_cartostat", return_value=True):
            res = ag._cartostat("14001", "otex_2020_1", "otefda20")
        self.assertEqual(res["commune"], {"otefda20": "0000", "otefdd20": "1600"})
        self.assertEqual(res["france"], {"otefda20": None, "otefdd20": None})

    def test_cartostat_retire_le_souligne_et_masque_le_secret(self):
        corps = {"content": {"data": {"empl_2020_2": [{"territory": "com2020@14001", "cexcoex20": 5, "cexcoexp55an20_": -99999}]}}}
        with patch.object(ag, "_get", return_value=Mock(json=Mock(return_value=corps))), patch.object(ag, "_autorites_cartostat", return_value=True):
            self.assertEqual(ag._cartostat("14001", "empl_2020_2", "cexcoex20")["commune"], {"cexcoex20": 5, "cexcoexp55an20": None})


class Ra1013Tests(unittest.TestCase):
    def test_lecture_ods(self):
        contenu = ods_zip([["CODE_COM", "LIB_COM", "CODE_DEP", "LIB_DEP", "CODE_REG", "LIB_REG", "SAU", "C", "P", "CP"],
                           ["14001", "14001 - Ablon", "14", "14 - Calvados", "28", "Normandie", "502.89", "188.33", "210.95", "14.46"],
                           ["14002", "14002 - Autre", "14", "14 - Calvados", "28", "Normandie", "100", "0", "100", "0"],
                           ["27001", "27001 - Eure", "27", "27 - Eure", "28", "Normandie", "999", "1", "1", "1"]])
        r = ag.lire_ra1013(contenu, {"14001"}, "14")
        self.assertEqual(r["communes"], {"14001": [502.89, 188.33, 210.95, 14.46]})
        self.assertEqual(r["departement"], [603, 188, 311, 14])


class BioTests(unittest.TestCase):
    def test_agregation_communes_et_departement(self):
        lignes = [
            {"annee": "2024", "codedepartement": "14", "codeinseecommune": "14001", "nb_exp": "3", "surfab": "10", "surfc123": "2", "surfbio": "12"},
            {"annee": "2025", "codedepartement": "14", "codeinseecommune": "14001", "nb_exp": "2", "surfab": "NC", "surfc123": "NC", "surfbio": "NC"},
            {"annee": "2025", "codedepartement": "14", "codeinseecommune": "14999", "nb_exp": "5", "surfab": "40", "surfc123": "0", "surfbio": "40"},
            {"annee": "2025", "codedepartement": "27", "codeinseecommune": "27001", "nb_exp": "9", "surfab": "1", "surfc123": "0", "surfbio": "1"}]
        r = ag.agreger_bio(lignes, {"14001"}, "14")
        self.assertEqual(r["annees"], [2024, 2025])
        self.assertEqual(r["communes"]["14001"], [[3, 10, 2, 12], [2, None, None, None]])
        self.assertEqual(r["departement"], [[3, 12.0, 0], [7, 40.0, 1]])

    def test_producteurs_derniere_annee(self):
        lignes = [
            {"annee": "2024", "codeinseecommune": "14001", "activites": "Production", "productionprincipale": "Fruits", "nboperateur": "9"},
            {"annee": "2025", "codeinseecommune": "14001", "activites": "Production", "productionprincipale": "Bovins viande", "nboperateur": "2"},
            {"annee": "2025", "codeinseecommune": "14001", "activites": "Production", "productionprincipale": "Groupe non renseigné", "nboperateur": "1"},
            {"annee": "2025", "codeinseecommune": "14001", "activites": "Distribution", "productionprincipale": "Fruits", "nboperateur": "5"},
            {"annee": "2025", "codeinseecommune": "27001", "activites": "Production", "productionprincipale": "Fruits", "nboperateur": "5"}]
        self.assertEqual(ag.agreger_operateurs(lignes, {"14001"}), {"annee": 2025, "productions": {"Bovins viande": 2, "Non renseigné": 1}})


class RpgTests(unittest.TestCase):
    def test_point_dans_polygone_avec_trou(self):
        self.assertTrue(ag.dans_polygone(1, 1, CARRE))
        self.assertFalse(ag.dans_polygone(5, 5, CARRE))      # dans le trou
        self.assertFalse(ag.dans_polygone(11, 1, CARRE))

    def test_familles(self):
        noms = [f[0] for f in ag.RPG_FAMILLES]
        self.assertEqual(noms[ag.famille_rpg("1")], "Blé tendre")
        self.assertEqual(noms[ag.famille_rpg(18)], "Prairies permanentes")
        self.assertEqual(ag.famille_rpg("ZZ"), len(noms) - 1)
        self.assertEqual(ag.famille_rpg(99), len(noms) - 1)

    def test_rattachement_et_doublons(self):
        coms = ag.Communes(GJ)
        self.assertEqual(coms.emprise, (0, 0, 20, 10))
        parcelles = [parcelle("a", 1, 1, 2.5, "1"), parcelle("a", 1, 1, 2.5, "1"), parcelle("b", 15, 5, 4, "18", bio=True),
                     parcelle("c", 5, 5, 9, "1"), parcelle("d", 30, 5, 9, "1")]
        r = ag.agreger_rpg(parcelles, coms)
        self.assertEqual(set(r), {"14001", "14002"})
        self.assertEqual(r["14001"]["total"], 2.5)
        self.assertEqual(r["14001"]["n"], 1)
        self.assertEqual(r["14002"]["bio"], 4)
        self.assertEqual(r["14002"]["surf"][ag.famille_rpg(18)], 4)


class AssemblageTests(unittest.TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())

    def test_source_en_echec_garde_le_bloc_precedent(self):
        vieux = (datetime.date.today() - datetime.timedelta(days=400)).isoformat()
        ancien = {"bio": {"date_telechargement": vieux, "annees": [2024], "communes": {"14001": [[1, 1, 0, 1]]}}}
        (self.dossier / ag.FICHIER).write_text(json.dumps(ancien), encoding="utf-8")
        ra = {"date_telechargement": datetime.date.today().isoformat(), "champs": ["nbexpl20"], "communes": {"14001": [4], "14002": [0]}, "france": [1]}

        def panne():
            raise RuntimeError("panne")
        res = ag.collecter_agriculture(GJ, self.dossier, journal=lambda m: None,
                                       sources={"ra2020": lambda: ra, "bio": panne, "rpg": panne})
        d = json.loads((self.dossier / ag.FICHIER).read_text(encoding="utf-8"))
        self.assertEqual(d["bio"], ancien["bio"])
        self.assertNotIn("rpg", d)
        self.assertEqual(d["communes"], ["14001", "14002"])
        self.assertEqual(res, {"exploitations_2020": 4, "bio_annee": 2024, "exploitations_bio": 1})

    def test_bloc_recent_conserve_sans_appel(self):
        recent = {"date_telechargement": datetime.date.today().isoformat(), "champs": ["nbexpl20"], "communes": {"14001": [4], "14002": [0]}, "france": [1]}
        (self.dossier / ag.FICHIER).write_text(json.dumps({"ra2020": recent}), encoding="utf-8")
        appel = Mock()
        ag.collecter_agriculture(GJ, self.dossier, journal=lambda m: None, sources={"ra2020": appel})
        appel.assert_not_called()

    def test_aucune_source(self):
        def panne():
            raise RuntimeError("panne")
        with self.assertRaises(RuntimeError):
            ag.collecter_agriculture(GJ, self.dossier, journal=lambda m: None, sources={"ra2020": panne})


if __name__ == "__main__":
    unittest.main()
