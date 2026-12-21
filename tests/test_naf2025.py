import csv
import json
from pathlib import Path
import unittest

import pandas as pd

import collecte
import naf2025
from statistiques import calculer, resumer

RACINE = Path(__file__).resolve().parent.parent


def periode(code, nomenclature, debut="2020-01-01", fin=None, etat="A"):
    return {"dateDebut": debut, "dateFin": fin, "etatAdministratifEtablissement": etat,
            "activitePrincipaleEtablissement": code, "nomenclatureActivitePrincipaleEtablissement": nomenclature}


def etab(*periodes, siret="11111111100011", cj="5499"):
    return {"siret": siret, "siren": siret[:9], "dateCreationEtablissement": "2020-01-01",
            "uniteLegale": {"categorieJuridiqueUniteLegale": cj, "denominationUniteLegale": "ESSAI"},
            "adresseEtablissement": {"codeCommuneEtablissement": "14117", "libelleCommuneEtablissement": "CABOURG"},
            "periodesEtablissement": list(periodes)}


class TableTests(unittest.TestCase):
    def test_table_complete_et_codes_rev2_connus(self):
        with open(RACINE / "data" / "naf_libelles.csv", encoding="utf-8") as f:
            connus = {r["code"] for r in csv.DictReader(f)}
        self.assertGreaterEqual(len(naf2025.TABLE), 740)
        self.assertEqual({r for codes in naf2025.TABLE.values() for r in codes} - connus, set())


class ReconversionTests(unittest.TestCase):
    def code(self, *periodes, connu=""):
        return naf2025.activite(periodes[0], periodes, connu)

    def test_code_rev2_inchange(self):
        self.assertEqual(self.code(periode("56.10A", "NAFRev2")), ("56.10A", "NAFRev2"))

    def test_code_2025_reconverti(self):
        self.assertEqual(self.code(periode("56.11G", "NAF25")), ("56.10A", "NAFRev2"))

    def test_code_de_la_veille_prioritaire(self):
        # 94.99Y : associations (94.99Z) ou copropriétés (81.10Z)
        self.assertEqual(self.code(periode("94.99Y", "NAF25"), connu="81.10Z"), ("81.10Z", "NAFRev2"))

    def test_changement_reel_d_activite(self):
        # le code de la veille ne correspond plus au nouveau code : il est abandonné
        self.assertEqual(self.code(periode("56.11G", "NAF25"), connu="47.11B"), ("56.10A", "NAFRev2"))

    def test_periode_anterieure_utilisee(self):
        self.assertEqual(self.code(periode("94.99Y", "NAF25", "2027-01-01"),
                                   periode("81.10Z", "NAFRev2", "2010-01-01", "2026-12-31")), ("81.10Z", "NAFRev2"))

    def test_code_2025_inconnu_laisse_tel_quel(self):
        self.assertEqual(self.code(periode("00.00Q", "NAF25")), ("00.00Q", "NAF25"))

    def test_reperer_les_actifs_codes_en_naf_2025(self):
        self.assertTrue(naf2025.reconverti(etab(periode("56.11G", "NAF25"))))
        self.assertFalse(naf2025.reconverti(etab(periode("56.10A", "NAFRev2"))))
        self.assertFalse(naf2025.reconverti(etab(periode("56.11G", "NAF25", etat="F"))))

    def test_ancienne_nomenclature_et_code_absent(self):
        self.assertEqual(self.code(periode("55.3A", "NAFRev1")), ("55.3A", "NAFRev1"))
        self.assertEqual(self.code(periode(None, None)), ("", ""))


class CollecteTests(unittest.TestCase):
    def test_annuaire_apres_la_bascule(self):
        t = collecte.transformer(etab(periode("56.11G", "NAF25")), {"56.10A": "Restauration traditionnelle"})
        self.assertEqual((t["naf"], t["section"], t["division"], t["naf_libelle"], t["nomenclature_naf"]),
                         ("56.10A", "I", "56", "Restauration traditionnelle", "NAFRev2"))

    def test_annuaire_garde_le_code_de_la_veille(self):
        t = collecte.transformer(etab(periode("94.99Y", "NAF25")), {}, connus={"11111111100011": "81.10Z"})
        self.assertEqual((t["naf"], t["section"]), ("81.10Z", "N"))

    def test_statistiques_apres_la_bascule(self):
        r = resumer(etab(periode("56.11G", "NAF25"), cj="1000"))
        s = calculer([r], [("14117", "Cabourg", None)], "2027-01-06")
        self.assertEqual(s["stock"][0][1], "I")
        self.assertEqual(s["activites"], [["14117", "56.10A", 0, 1]])
        self.assertEqual(s["proximite_comptes"], [["14117", "restaurant", 1, 1]])

    def test_statistiques_gardent_le_code_de_la_veille(self):
        r = resumer(etab(periode("94.99Y", "NAF25")), {"11111111100011": "81.10Z"})
        self.assertEqual((r["naf"], r["section"]), ("81.10Z", "N"))

    def test_etablissement_ferme_garde_sa_derniere_activite(self):
        r = resumer(etab(periode(None, None, "2027-02-01", etat="F"), periode("56.11G", "NAF25", fin="2027-01-31")))
        self.assertEqual((r["naf"], r["section"], r["actif"]), ("56.10A", "I", False))


class ControleTests(unittest.TestCase):
    def annuaire(self, n, z):
        return pd.DataFrame({"section": ["Z"] * z + ["I"] * (n - z)})

    def resumes(self, n, z):
        return [{"section": "Z" if i < z else "I", "actif": True} for i in range(n)]

    def test_situation_normale(self):
        self.assertEqual(collecte.controler_activites(self.annuaire(5000, 0), self.resumes(9700, 3)), "")

    def test_annuaire_non_classe_bloque(self):
        self.assertIn("annuaire", collecte.controler_activites(self.annuaire(5000, 400), self.resumes(9700, 3)))

    def test_statistiques_non_classees_bloquent(self):
        self.assertIn("statistiques", collecte.controler_activites(self.annuaire(5000, 0), self.resumes(9700, 900)))

    def test_fermes_anciens_ignores(self):
        fermes = [{"section": "Z", "actif": False}] * 5000
        self.assertEqual(collecte.controler_activites(self.annuaire(5000, 0), self.resumes(9700, 0) + fermes), "")


if __name__ == "__main__":
    unittest.main()
